import hashlib
import json
import os
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core.brain import JarvisBrain


class UpdaterIntegrityTests(unittest.TestCase):
    def test_git_blob_sha_matches_git_hash_object(self):
        from core.updater import _git_blob_sha

        self.assertEqual(_git_blob_sha(b"hello\n"), "ce013625030ba8dba906f756967f9e9ca394464a")

    def test_verify_model_sha256(self):
        from core.model_manager import verify_model_sha256

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            model = root / "model.gguf"
            model.write_bytes(b"test-model-data")
            digest = hashlib.sha256(b"test-model-data").hexdigest()
            (root / "SHA256SUMS.txt").write_text(f"{digest}  model.gguf\n", encoding="utf-8")
            res = verify_model_sha256(str(model))
            self.assertEqual(res["status"], "ok")
            self.assertIn("подтверждён", res["message"])

            model.write_bytes(b"corrupted")
            res2 = verify_model_sha256(str(model))
            self.assertEqual(res2["status"], "mismatch")

            res3 = verify_model_sha256(str(root / "missing.gguf"))
            self.assertEqual(res3["status"], "missing")

    def test_verify_model_creates_checksum_when_missing(self):
        from core.model_manager import verify_model_sha256

        with tempfile.TemporaryDirectory() as d:
            home = Path(d) / "home"
            home.mkdir()
            model = Path(d) / "somewhere" / "my-model.gguf"
            model.parent.mkdir()
            model.write_bytes(b"local-model-bytes")
            old_home = os.environ.get("JARVIS_HOME")
            os.environ["JARVIS_HOME"] = str(home)
            try:
                res = verify_model_sha256(str(model))
            finally:
                if old_home is None:
                    os.environ.pop("JARVIS_HOME", None)
                else:
                    os.environ["JARVIS_HOME"] = old_home
            self.assertEqual(res["status"], "ok")
            self.assertIn("рассчитан и сохранён", res["message"])
            sums = home / "models" / "llm" / "SHA256SUMS.txt"
            self.assertTrue(sums.is_file())
            self.assertIn("my-model.gguf", sums.read_text(encoding="utf-8"))


class WeatherNewsFallbackTests(unittest.TestCase):
    def _brain_no_keys(self):
        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.config = Mock()
        b.config.get_env.return_value = ""
        return b

    def test_weather_uses_open_meteo_without_key(self):
        from modules.weather import WeatherModule

        class Resp:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        def fake_get(url, params=None, timeout=None):
            if "geocoding" in url:
                return Resp({"results": [{"name": "Москва", "latitude": 55.75, "longitude": 37.62}]})
            return Resp({"current": {
                "temperature_2m": 3.4, "apparent_temperature": 1.2,
                "relative_humidity_2m": 80, "surface_pressure": 1010,
                "wind_speed_10m": 4.5, "weather_code": 3,
            }})

        with patch("modules.weather.requests.get", side_effect=fake_get):
            wm = WeatherModule(self._brain_no_keys())
            res = wm.get_weather("Москва")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["source"], "open-meteo")
        self.assertEqual(res["temperature"], 3)
        self.assertEqual(res["description"], "пасмурно")

    def test_weather_falls_back_to_wttr_when_open_meteo_times_out(self):
        from modules.weather import WeatherModule

        class Resp:
            def __init__(self, payload=None, text=""):
                self.payload = payload
                self.text = text

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        def fake_get(url, params=None, timeout=None, headers=None):
            if "geocoding" in url:
                return Resp({"results": [{"name": "Москва", "latitude": 55.75, "longitude": 37.62}]})
            if "api.open-meteo.com" in url:
                raise TimeoutError("read timed out")
            if "wttr.in" in url:
                return Resp(text="Москва|Слабый снег|-2°C|-7°C|93%|↖16km/h|1013hPa")
            raise AssertionError(url)

        with patch("modules.weather.requests.get", side_effect=fake_get):
            wm = WeatherModule(self._brain_no_keys())
            res = wm.get_weather("Москва")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["source"], "wttr.in")
        self.assertEqual(res["temperature"], -2)
        self.assertAlmostEqual(res["wind_speed"], 4.4, places=1)
        self.assertEqual(res["pressure"], 1013)

    def test_news_uses_rss_without_key(self):
        from modules.news import NewsModule

        rss = """<?xml version="1.0"?><rss><channel>
        <item><title>Новость 1</title><description>Описание 1</description><link>https://example.com/1</link><pubDate>today</pubDate></item>
        <item><title>Новость 2</title><description>Описание 2</description><link>https://example.com/2</link><pubDate>today</pubDate></item>
        </channel></rss>""".encode("utf-8")

        class FakeUrlopen:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return rss

        with patch("modules.news.urllib.request.urlopen", return_value=FakeUrlopen()):
            nm = NewsModule(self._brain_no_keys())
            res = nm.get_top_headlines(page_size=2)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["source"], "rss")
        self.assertEqual(len(res["articles"]), 2)
        self.assertEqual(res["articles"][0]["title"], "Новость 1")


class ControlCommandTests(unittest.TestCase):
    def _brain(self):
        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.running = True
        b.voice_recognizer = Mock()
        b._ui_status_callbacks = []
        b._quit_handler = Mock()
        b._notify_ui_status = Mock()
        return b

    def test_quit_and_microphone_commands_handled_locally(self):
        b = self._brain()
        with patch("threading.Timer") as timer:
            timer.return_value = Mock()
            res = b._handle_control_commands("закрыйся")
        self.assertEqual(res["status"], "ok")
        timer.assert_called_once()
        timer.return_value.start.assert_called_once()

        res2 = b._handle_control_commands("выключи микрофон")
        self.assertEqual(res2["status"], "ok")
        b.voice_recognizer.stop_listening.assert_called_once()

        res3 = b._handle_control_commands("включи микрофон")
        self.assertEqual(res3["status"], "ok")
        b.voice_recognizer.start_listening.assert_called_once()


class DiagnosticsTests(unittest.TestCase):
    def test_diagnostics_zip_redacts_secrets(self):
        from core.diagnostics import create_diagnostics_zip

        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            (home / "logs").mkdir()
            (home / "logs" / "jarvis.log").write_text("line1\nline2\n", encoding="utf-8")
            cfg_file = home / "config.json"
            cfg_data = {"ai": {"api_key": "SECRET_API_KEY_VALUE"}, "app_name": "JARVIS"}
            cfg_file.write_text(json.dumps(cfg_data), encoding="utf-8")
            cfg = SimpleNamespace(config_file=cfg_file, config=cfg_data)
            brain = SimpleNamespace(config=cfg)
            old_home = os.environ.get("JARVIS_HOME")
            os.environ["JARVIS_HOME"] = str(home)
            try:
                res = create_diagnostics_zip(brain)
            finally:
                if old_home is None:
                    os.environ.pop("JARVIS_HOME", None)
                else:
                    os.environ["JARVIS_HOME"] = old_home
            self.assertEqual(res["status"], "ok")
            zp = Path(res["path"])
            self.assertTrue(zp.is_file())
            with zipfile.ZipFile(zp) as zf:
                names = zf.namelist()
                self.assertIn("logs/jarvis.log", names)
                data = b"".join(zf.read(n) for n in names)
                self.assertNotIn(b"SECRET_API_KEY_VALUE", data)
                self.assertIn(b"***", data)


class NamedTunnelConfigTests(unittest.TestCase):
    def test_named_config_requires_token_and_hosts(self):
        from core.tunnel import TunnelManager

        with patch.dict(os.environ, {
            "CLOUDFLARE_TUNNEL_TOKEN": "tok",
            "CLOUDFLARE_TUNNEL_WS_HOSTNAME": "https://jarvis-ws.example.com/",
            "CLOUDFLARE_TUNNEL_API_HOSTNAME": "jarvis-api.example.com",
        }, clear=False):
            cfg = TunnelManager._named_config()
        self.assertEqual(cfg, ("tok", "jarvis-ws.example.com", "jarvis-api.example.com"))
        with patch.dict(os.environ, {"CLOUDFLARE_TUNNEL_TOKEN": ""}, clear=False):
            self.assertIsNone(TunnelManager._named_config())


class DesktopScanCommandTests(unittest.TestCase):
    def test_desktop_phrase_does_not_trigger_minimize_all(self):
        from voice.command_processor import CommandProcessor

        brain = SimpleNamespace(
            logger=Mock(),
            config=Mock(),
            ml_engine=None,
            execute_action=Mock(return_value={"status": "ok", "message": "minimized"}),
        )
        cp = CommandProcessor(brain)
        res = cp.process("просканируй рабочий стол запомни все приложения")
        self.assertEqual(res["status"], "unknown")
        brain.execute_action.assert_not_called()

        res2 = cp.process("покажи рабочий стол")
        self.assertIn(res2["status"], ("ok", "error"))
        brain.execute_action.assert_called_with("desktop.minimize_all")

    def test_scan_desktop_saves_shortcuts_and_apps(self):
        from core.brain import JarvisBrain
        from modules.app_launcher import AppLauncher

        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                desktop = Path(d) / "Desktop"
                desktop.mkdir()
                (desktop / "My App.lnk").write_text("lnk", encoding="utf-8")
                (desktop / "Игра.url").write_text("url", encoding="utf-8")
                (desktop / "tool.exe").write_text("exe", encoding="utf-8")
                (desktop / "readme.txt").write_text("txt", encoding="utf-8")
                b = JarvisBrain.__new__(JarvisBrain)
                b.logger = Mock()
                launcher = AppLauncher(b)
                with patch.object(launcher, "_desktop_dirs", return_value=[desktop]):
                    res = launcher.scan_desktop_apps()
                self.assertEqual(res["status"], "ok")
                self.assertEqual(res["count"], 3)
                for name in ("my app", "игра", "tool"):
                    self.assertIn(name, launcher.apps)
                self.assertTrue((Path(d) / "data" / "apps.json").is_file())
            finally:
                os.chdir(old)

    def test_brain_routes_scan_desktop_before_command_processor(self):
        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.app_launcher = Mock()
        b.app_launcher.scan_desktop_apps.return_value = {"status": "ok", "message": "Готово"}
        res = b._handle_app_commands(
            "просканируй рабочий стол запомни все приложения",
            "просканируй рабочий стол запомни все приложения",
        )
        self.assertEqual(res["status"], "ok")
        b.app_launcher.scan_desktop_apps.assert_called_once()


class SoftwareAutonomyTests(unittest.TestCase):
    def test_parse_winget_search_id(self):
        from core.software_manager import SoftwareManager

        out = """
Name        Id                        Version Source
-----------------------------------------------
7-Zip       7zip.7zip                 24.09   winget
Steam       Valve.Steam               1.0     winget
"""
        self.assertEqual(SoftwareManager._parse_search_id(out, "steam"), "Valve.Steam")

    def test_software_commands_purchase_install_download(self):
        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.app_launcher = Mock()
        b.software_manager = Mock()
        b.software_manager.install_async.return_value = {"status": "ok", "message": "installing"}
        b.software_manager.download_url_async.return_value = {"status": "ok", "message": "downloading"}

        res_buy = b._handle_software_commands("запусти Steam купи игру портал 2",
                                              "запусти steam купи игру портал 2")
        self.assertEqual(res_buy["status"], "ok")
        self.assertIn("Не могу самостоятельно оплачивать", res_buy["message"])
        b.app_launcher.launch.assert_called_with("steam")
        self.assertTrue(any("store.steampowered.com/search" in str(c) for c in b.app_launcher.open_path.call_args_list))

        res_inst = b._handle_software_commands("установи 7zip", "установи 7zip")
        self.assertEqual(res_inst["status"], "ok")
        b.software_manager.install_async.assert_called_once_with("7zip")

        res_dl = b._handle_software_commands("скачай https://example.com/app.exe",
                                             "скачай https://example.com/app.exe")
        self.assertEqual(res_dl["status"], "ok")
        b.software_manager.download_url_async.assert_called_once_with("https://example.com/app.exe")

        res_search = b._handle_software_commands("найди в интернете погода Москва",
                                                 "найди в интернете погода москва")
        self.assertEqual(res_search["status"], "ok")
        self.assertTrue(any("google.com/search" in str(c) for c in b.app_launcher.open_path.call_args_list))


class ModelSwitchAndPCControlTests(unittest.TestCase):
    def test_model_switch_local_and_gemini(self):
        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.config = Mock()
        b.config.get.side_effect = lambda k, d=None: "gpt-4" if k == "ai.model" else d
        b.config.get_env.return_value = ""
        b.llm_router = Mock()
        models = [{
            "key": "qwen2.5-7b", "title": "Qwen2.5 7B",
            "file": "qwen2.5-7b-instruct-q4_k_m.gguf", "path": "/tmp/m.gguf",
        }]
        with patch.object(b, "_find_local_models", return_value=models), \
                patch.object(b, "_switch_provider") as sw:
            res = b._handle_model_switch_command("переключись на модель 7b", "переключись на модель 7b")
            self.assertEqual(res["status"], "ok")
            b.config.set.assert_any_call("ai.llama_cpp.model_path", "models/llm/qwen2.5-7b-instruct-q4_k_m.gguf")
            sw.assert_called_with("local")
            sw.reset_mock()
            res2 = b._handle_model_switch_command("переключись на gemini", "переключись на gemini")
            self.assertEqual(res2["status"], "ok")
            b.config.set.assert_any_call("ai.model", "gemini-helium")
            sw.assert_called_with("openai")

    def test_pc_control_commands(self):
        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.desktop_control = Mock()
        b.desktop_control.type_text.return_value = {"status": "ok", "message": "typed"}
        b.desktop_control.press_key.return_value = {"status": "ok", "message": "pressed"}
        b.desktop_control.shortcut.return_value = {"status": "ok", "message": "shortcut"}
        b.app_launcher = Mock()
        b.app_launcher.open_path.return_value = {"status": "ok", "message": "opened"}
        r1 = b._handle_pc_control_commands("напечатай привет", "напечатай привет")
        self.assertEqual(r1["status"], "ok")
        b.desktop_control.type_text.assert_called_with("привет")
        r2 = b._handle_pc_control_commands("нажми энтер", "нажми энтер")
        self.assertEqual(r2["status"], "ok")
        b.desktop_control.press_key.assert_called_with("enter")
        r3 = b._handle_pc_control_commands("переключи окно", "переключи окно")
        self.assertEqual(r3["status"], "ok")
        b.desktop_control.shortcut.assert_called_with("alt_tab")
        r4 = b._handle_pc_control_commands("открой папку C:\\Temp", "открой папку c:\\temp")
        self.assertEqual(r4["status"], "ok")
        b.app_launcher.open_path.assert_called_with("C:\\Temp")


class ServerModeTests(unittest.TestCase):
    def test_server_manager_respects_config_and_disable_env(self):
        from core.server_manager import ServerManager

        brain = SimpleNamespace(logger=Mock())
        brain.config = Mock()
        brain.config.get.side_effect = lambda k, d=None: {
            "mobile.server_mode": True,
            "mobile.auto_tunnel": True,
            "mobile.ws_port": 8765,
        }.get(k, d)
        brain.config.mobile_api_port = 8080
        brain.config.websocket_port = 8765
        sm = ServerManager(brain)
        self.assertTrue(sm.is_enabled())
        self.assertTrue(sm.auto_tunnel_enabled())
        with patch.dict(os.environ, {"JARVIS_DISABLE_TUNNEL": "1"}, clear=False):
            self.assertFalse(sm.auto_tunnel_enabled())

    def test_candidate_ips_prefers_default_route(self):
        from core.qr_connection import QRConnectionManager

        class FakeSock:
            def connect(self, addr):
                return None

            def getsockname(self):
                return ("192.168.2.50", 12345)

            def close(self):
                return None

        mgr = QRConnectionManager.__new__(QRConnectionManager)
        with patch("socket.socket", return_value=FakeSock()), \
                patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("192.168.1.20", 0))]), \
                patch("shutil.which", return_value=None):
            ips = mgr.candidate_ips()
        self.assertEqual(ips[0], "192.168.2.50")
        self.assertIn("192.168.1.20", ips)


class AppDiscoveryTests(unittest.TestCase):
    def test_can_launch_and_direct_installed_search(self):
        from core.brain import JarvisBrain
        from modules.app_launcher import AppLauncher

        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                b = JarvisBrain.__new__(JarvisBrain)
                b.logger = Mock()
                launcher = AppLauncher(b)
                self.assertTrue(launcher.can_launch("браузер"))
                self.assertTrue(launcher.can_launch("блокнот"))
            finally:
                os.chdir(old)


if __name__ == "__main__":
    unittest.main()


class TtsChunkingTests(unittest.TestCase):
    def test_split_text_preserves_words_and_limits_size(self):
        from voice.tts_utils import split_text_for_tts

        text = (
            "Сэр, обновление с GitHub загружено и готово к установке. "
            "Я перезапущу JARVIS автоматически через пару секунд, чтобы применить изменения. "
            "После перезапуска все новые файлы и модули будут доступны без ручной настройки."
        )
        chunks = split_text_for_tts(text, max_chars=90)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c) <= 90 for c in chunks))
        joined = " ".join(chunks)
        for word in ("обновление", "перезапущу", "изменения", "настройки"):
            self.assertIn(word, joined)
        self.assertEqual(joined.split(), text.split())

    def test_split_text_hard_splits_long_sentence_without_cutting_words(self):
        from voice.tts_utils import split_text_for_tts

        long = " ".join(["слово"] * 80) + "."
        chunks = split_text_for_tts(long, max_chars=70)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(c == "слово" or c == "слово." or "слово" in c for c in chunks))
        self.assertTrue(all(len(c) <= 70 for c in chunks))
        self.assertEqual(" ".join(chunks).split(), long.split())

    def test_concat_wav_inserts_gap(self):
        import wave as _wave
        from voice.tts_utils import concat_wav_files

        with tempfile.TemporaryDirectory() as d:
            p1 = Path(d) / "a.wav"
            p2 = Path(d) / "b.wav"
            out = Path(d) / "out.wav"
            for p, data in ((p1, b"\x01\x00" * 100), (p2, b"\x02\x00" * 100)):
                with _wave.open(str(p), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(1000)
                    w.writeframes(data)
            concat_wav_files([str(p1), str(p2)], str(out), gap_ms=100)
            with _wave.open(str(out), "rb") as w:
                self.assertEqual(w.getnframes(), 300)
                self.assertEqual(w.getnframes(), 300)

    def test_silero_synthesizes_chunks_and_waits_playback(self):
        import numpy as np
        from voice.silero_tts import SileroTTS

        b = Mock()
        b.logger = Mock()
        b.config.get.return_value = {"silero": {"enabled": True, "speaker": "aidar", "sample_rate": 8000}, "piper": {}}
        tts = SileroTTS.__new__(SileroTTS)
        tts.brain = b
        tts.logger = b.logger
        tts.enabled = True
        tts.speaker = "aidar"
        tts.sample_rate = 8000
        tts.model_path = "dummy.pt"
        tts._available = True
        tts._model = Mock()
        tts._model.apply_tts.side_effect = lambda text, **kw: np.ones(80, dtype=np.float32) * 0.1
        tts._torch = None
        tts._load_error = None
        calls = []
        tts._model.apply_tts.side_effect = lambda text, **kw: (calls.append(text) or np.ones(80, dtype=np.float32) * 0.1)
        tts._ensure_model = lambda: True
        tts._play_wav = Mock()
        text = "Первое предложение для проверки. " * 12
        res = tts.speak(text)
        self.assertEqual(res["status"], "ok")
        self.assertGreater(len(calls), 1)
        self.assertTrue(all(" ".join(calls).split()))
        tts._play_wav.assert_called_once()
        self.assertFalse(Path(res["wav_file"]).exists())
