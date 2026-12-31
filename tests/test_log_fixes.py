import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


class TunnelUrlParsingTests(unittest.TestCase):
    def test_api_endpoint_is_ignored(self):
        from core.tunnel import extract_tunnel_url

        line = "2026-12-30 INF Requesting new quick Tunnel: POST https://api.trycloudflare.com/tunnel"
        self.assertIsNone(extract_tunnel_url(line))
        self.assertIsNone(extract_tunnel_url("INF |  https://www.trycloudflare.com  |"))

    def test_real_quick_tunnel_url_is_extracted(self):
        from core.tunnel import extract_tunnel_url

        line = "2026-12-30 INF |  https://random-words-123.trycloudflare.com  |"
        self.assertEqual(
            extract_tunnel_url(line),
            "https://random-words-123.trycloudflare.com",
        )
        both = "api https://api.trycloudflare.com/tunnel -> https://cool-tunnel-42.trycloudflare.com"
        self.assertEqual(extract_tunnel_url(both), "https://cool-tunnel-42.trycloudflare.com")


class UpdaterOverlayResetTests(unittest.TestCase):
    def test_stale_overlay_is_reset_when_exe_signature_missing_or_changed(self):
        from core import updater

        with tempfile.TemporaryDirectory() as d:
            old_home = os.environ.get("JARVIS_HOME")
            os.environ["JARVIS_HOME"] = d
            sys_path_before = list(sys.path)
            try:
                ov = Path(d) / "updates" / "overlay"
                (ov / "agents").mkdir(parents=True)
                (ov / "agents" / "rag_system.py").write_text("old broken code", encoding="utf-8")
                (Path(d) / "updates" / "manifest.json").write_text(
                    json.dumps({"commit": "old", "app_version": "2.0.0", "files": {}}),
                    encoding="utf-8",
                )
                self.assertIsNone(updater.install_overlay_path())
                self.assertFalse((Path(d) / "updates").exists())

                # Свежий overlay с актуальной подписью exe подхватывается
                (ov / "agents").mkdir(parents=True)
                (ov / "agents" / "rag_system.py").write_text("new code", encoding="utf-8")
                updater._save_manifest({"commit": "new", "app_version": "2.0.0", "files": {}})
                result = updater.install_overlay_path()
                self.assertIsNotNone(result)
                self.assertIn(str(ov), sys.path)
            finally:
                updater.reset_overlay()
                sys.path[:] = sys_path_before
                if old_home is None:
                    os.environ.pop("JARVIS_HOME", None)
                else:
                    os.environ["JARVIS_HOME"] = old_home


class ConfigModelMigrationTests(unittest.TestCase):
    def test_missing_relative_model_path_is_migrated_to_bundled_gguf(self):
        from core import paths as paths_mod

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            home = root / "home"
            bundle = root / "bundle"
            home.mkdir()
            (bundle / "models" / "llm").mkdir(parents=True)
            (bundle / "models" / "llm" / "qwen2.5-7b-instruct-q4_k_m.gguf").write_bytes(b"x")
            cfg = {
                "ai": {
                    "llama_cpp": {
                        "model_path": "models/llm/qwen2.5-14b-instruct-q4_k_m.gguf"
                    }
                }
            }
            (home / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
            old_cwd = os.getcwd()
            old_home = os.environ.get("JARVIS_HOME")
            try:
                os.environ["JARVIS_HOME"] = str(home)
                with patch.object(paths_mod, "bundle_root", return_value=bundle):
                    paths_mod.prepare_home(verbose=False)
                updated = json.loads((home / "config.json").read_text(encoding="utf-8"))
                self.assertEqual(
                    updated["ai"]["llama_cpp"]["model_path"],
                    "models/llm/qwen2.5-7b-instruct-q4_k_m.gguf",
                )
            finally:
                os.chdir(old_cwd)
                if old_home is None:
                    os.environ.pop("JARVIS_HOME", None)
                else:
                    os.environ["JARVIS_HOME"] = old_home


class RagFallbackTests(unittest.TestCase):
    def test_rag_unavailable_does_not_crash_when_chromadb_broken(self):
        from agents.rag_system import RAGSystem, create_agent_rag

        with tempfile.TemporaryDirectory() as d:
            with patch.dict(sys.modules, {"chromadb": None}):
                rag = RAGSystem({"persist_dir": d})
                self.assertFalse(rag.is_available())
                self.assertIn("chromadb", rag._init_error or "")
                agent_rag = create_agent_rag("Test", {"persist_dir": d})
                self.assertEqual(agent_rag.get_context_for_query("q"), "")


class ToastFallbackTests(unittest.TestCase):
    def test_missing_backends_warn_once(self):
        from modules.toast_notifications import ToastNotifications
        from core.brain import JarvisBrain

        brain = JarvisBrain.__new__(JarvisBrain)
        brain.logger = Mock()
        toast = ToastNotifications(brain)
        with patch.dict(sys.modules, {"win10toast": None, "plyer": None}):
            r1 = toast.show_toast("T", "M")
            r2 = toast.show_toast("T2", "M2")
        self.assertEqual(r1["status"], "error")
        self.assertEqual(r2["status"], "error")
        self.assertEqual(brain.logger.warning.call_count, 1)


class MicrophoneNameTests(unittest.TestCase):
    @staticmethod
    def _mojibake(text: str) -> str:
        return text.encode("utf-8").decode("cp1251")

    def test_mojibake_is_fixed(self):
        from voice.recognizer import _decode_device_name

        raw = self._mojibake("Микрофон (Realtek(R) Audio)")
        self.assertEqual(_decode_device_name(raw), "Микрофон (Realtek(R) Audio)")
        self.assertEqual(_decode_device_name("Уже нормальный текст"), "Уже нормальный текст")
        self.assertEqual(_decode_device_name(b"Headset Microphone"), "Headset Microphone")

    def test_list_microphones_filters_outputs_and_decodes(self):
        from voice.recognizer import VoiceRecognizer
        import types

        names = [
            self._mojibake("Микрофон (Realtek)"),
            "Speakers (Realtek) Output",
            self._mojibake("Стерео микшер"),
        ]

        class FakePA:
            def get_device_count(self):
                return len(names)

            def get_device_info_by_index(self, idx):
                return {
                    "name": names[idx],
                    "maxInputChannels": [2, 0, 1][idx],
                }

            def terminate(self):
                pass

        fake_pyaudio = types.ModuleType("pyaudio")
        fake_pyaudio.PyAudio = lambda: FakePA()
        vr = VoiceRecognizer.__new__(VoiceRecognizer)
        with patch.dict(sys.modules, {"pyaudio": fake_pyaudio}):
            result = vr.list_microphones()
        self.assertEqual(result, [
            (0, "Микрофон (Realtek)"),
            (2, "Стерео микшер"),
        ])


class ModelSearchRootTests(unittest.TestCase):
    def test_finds_bundled_gguf_in_internal_when_config_path_missing(self):
        from ai.llama_cpp_integration import LlamaCppIntegration

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            exe = root / "JARVIS.exe"
            exe.write_text("x", encoding="utf-8")
            internal = root / "_internal"
            gguf = internal / "models" / "llm" / "qwen-test.gguf"
            gguf.parent.mkdir(parents=True)
            gguf.write_bytes(b"x")

            llama = LlamaCppIntegration.__new__(LlamaCppIntegration)
            llama.logger = Mock()
            llama.model_path = "models/llm/missing-14b.gguf"
            llama.model_dir = root / "models" / "llm"
            old_cwd = os.getcwd()
            try:
                os.chdir(root)
                with patch.object(sys, "frozen", True, create=True), \
                        patch.object(sys, "_MEIPASS", str(internal), create=True), \
                        patch.object(sys, "executable", str(exe)):
                    found = llama._resolve_model()
                self.assertIsNotNone(found)
                self.assertTrue(os.path.samefile(str(found), str(gguf)))
            finally:
                os.chdir(old_cwd)


class AppLauncherLaunchTests(unittest.TestCase):
    def setUp(self):
        from core.brain import JarvisBrain
        from modules.app_launcher import AppLauncher

        self.tmp = tempfile.TemporaryDirectory()
        self.old_cwd = os.getcwd()
        os.chdir(self.tmp.name)
        brain = JarvisBrain.__new__(JarvisBrain)
        brain.logger = Mock()
        self.launcher = AppLauncher(brain)

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmp.cleanup()

    def test_existing_exe_launches_without_shell(self):
        import subprocess

        exe = Path(self.tmp.name) / "myapp.exe"
        exe.write_text("x", encoding="utf-8")
        self.launcher.apps["тест"] = str(exe)
        with patch("modules.app_launcher.subprocess.Popen") as popen:
            popen.return_value = Mock()
            res = self.launcher.launch("запусти тест")
        self.assertEqual(res["status"], "ok")
        popen.assert_called_once()
        args, kwargs = popen.call_args
        self.assertEqual(args[0], [str(exe)])
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertIs(kwargs["stdout"], subprocess.DEVNULL)
        self.assertTrue(kwargs["close_fds"])

    def test_missing_app_returns_error_not_false_success(self):
        self.launcher.apps["нет"] = "definitely-not-installed-xyz.exe"
        with patch("modules.app_launcher.shutil.which", return_value=None), \
                patch.object(self.launcher, "_lookup_app_paths_registry", return_value=None), \
                patch.object(self.launcher, "_find_start_menu_shortcut", return_value=None), \
                patch.object(self.launcher, "_known_windows_paths", return_value=[]), \
                patch("modules.app_launcher.subprocess.Popen") as popen:
            res = self.launcher.launch("запусти нет")
        self.assertEqual(res["status"], "error")
        popen.assert_not_called()

    def test_browser_falls_back_to_default_browser_url(self):
        self.launcher.apps["браузер"] = "chrome.exe"
        self.launcher._launch_resolved = Mock()
        with patch("modules.app_launcher.shutil.which", return_value=None), \
                patch.object(self.launcher, "_lookup_app_paths_registry", return_value=None), \
                patch.object(self.launcher, "_find_start_menu_shortcut", return_value=None), \
                patch.object(self.launcher, "_known_windows_paths", return_value=[]):
            res = self.launcher.launch("запусти браузер")
        self.assertEqual(res["status"], "ok")
        self.launcher._launch_resolved.assert_called_once_with("url", "https://www.google.com")


class SmokeHookTests(unittest.TestCase):
    def test_smoke_llm_clamps_and_returns_ok(self):
        import main

        fake_lc = Mock()
        fake_lc.n_ctx = 8192
        fake_lc.max_tokens = 512
        fake_lc.chat.return_value = {"status": "ok", "message": "ок"}
        brain = SimpleNamespace(llm_router=SimpleNamespace(llama_cpp=fake_lc))
        with patch.object(main, "_log_stage") as log:
            ok = main._run_llm_smoke(brain)
        self.assertTrue(ok)
        self.assertLessEqual(fake_lc.n_ctx, 2048)
        self.assertEqual(fake_lc.max_tokens, 8)
        self.assertTrue(any("llm smoke: ok" in str(c.args[0]) for c in log.call_args_list))


if __name__ == "__main__":
    unittest.main()
