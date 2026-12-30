import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core.brain import JarvisBrain


class EnvLoadingTests(unittest.TestCase):
    def test_env_loaded_from_app_home(self):
        from core.config import Config

        key = "JARVIS_TEST_ENV_KEY_APP_HOME"
        old_home = os.environ.get("JARVIS_HOME")
        old_val = os.environ.pop(key, None)
        with tempfile.TemporaryDirectory() as d:
            home = Path(d) / "home"
            home.mkdir()
            (home / ".env").write_text(f"{key}=from_app_home\n", encoding="utf-8")
            work = Path(d) / "work"
            work.mkdir()
            old_cwd = os.getcwd()
            try:
                os.environ["JARVIS_HOME"] = str(home)
                os.chdir(work)
                Config()
                self.assertEqual(os.getenv(key), "from_app_home")
            finally:
                os.chdir(old_cwd)
                if old_home is None:
                    os.environ.pop("JARVIS_HOME", None)
                else:
                    os.environ["JARVIS_HOME"] = old_home
                if old_val is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = old_val


class PromptWiringTests(unittest.TestCase):
    def test_llama_uses_configured_prompt_and_skips_default_few_shot(self):
        from ai.llama_cpp_integration import LlamaCppIntegration
        from ai.jarvis_persona import build_configured_system_prompt

        llama = LlamaCppIntegration.__new__(LlamaCppIntegration)
        llama.system_prompt = build_configured_system_prompt(
            {"system_prompt": "Ты — тестовый ассистент."}, "Говори шёпотом."
        )
        llama._custom_prompt = True
        llama.conversation_history = []

        messages = llama._messages("привет")
        self.assertEqual(len(messages), 2)
        self.assertIn("Ты — тестовый ассистент.", messages[0]["content"])
        self.assertIn("Голосовой стиль и подача: Говори шёпотом.", messages[0]["content"])

        prompt = llama._build_prompt("привет")
        self.assertIn("Ты — тестовый ассистент.", prompt)
        self.assertIn("Говори шёпотом.", prompt)
        self.assertNotIn("Характер:", prompt)

    def test_llama_apply_settings_updates_prompt_and_unloads_on_ctx_change(self):
        from ai.llama_cpp_integration import LlamaCppIntegration
        from ai.jarvis_persona import build_configured_system_prompt

        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        new_ai = {
            "system_prompt": "Новый системный промпт",
            "llama_cpp": {
                "model_path": "new-model.gguf",
                "n_ctx": 2048,
                "cpu_only": True,
                "lazy_load": True,
                "temperature": 0.5,
                "max_tokens": 128,
                "n_threads": 4,
                "n_gpu_layers": 0,
            },
        }

        def cfg_get(key, default=None):
            if key == "ai":
                return new_ai
            if key == "voice.prompt":
                return "Тихая подача"
            return default

        b.config = Mock()
        b.config.get.side_effect = cfg_get

        llama = LlamaCppIntegration.__new__(LlamaCppIntegration)
        llama.brain = b
        llama.logger = Mock()
        llama.system_prompt = "старый"
        llama._custom_prompt = False
        llama.model_path = "old-model.gguf"
        llama.model_dir = Path("models/llm")
        llama.cpu_only = False
        llama.lazy_load = True
        llama.n_ctx = 4096
        llama._n_threads_cfg = "auto"
        llama._n_gpu_layers_cfg = "auto"
        llama.n_threads = "auto"
        llama.n_gpu_layers = 0
        llama.temperature = 0.7
        llama.max_tokens = 512
        llama.model = object()
        llama.is_available = True
        llama.model_name = "old-model.gguf"
        llama.conversation_history = []
        llama.max_history = 20

        res = llama.apply_settings()
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["reloaded"])
        self.assertIsNone(llama.model)
        self.assertEqual(llama.n_ctx, 2048)
        self.assertEqual(llama.n_threads, 4)
        self.assertTrue(llama.cpu_only)
        expected = build_configured_system_prompt(new_ai, "Тихая подача")
        self.assertEqual(llama.system_prompt, expected)
        self.assertIn("Новый системный промпт", llama.system_prompt)
        self.assertIn("Тихая подача", llama.system_prompt)

    def test_ollama_prompt_uses_configured_prompt(self):
        from ai.ollama_integration import OllamaIntegration

        brain = Mock()
        brain.logger = Mock()

        def cfg_get(key, default=None):
            if key == "ai":
                return {"system_prompt": "Промпт Олламы"}
            if key == "voice.prompt":
                return "Сдержанно"
            return default

        brain.config = Mock()
        brain.config.get.side_effect = cfg_get
        ollama = OllamaIntegration.__new__(OllamaIntegration)
        ollama.brain = brain
        ollama.logger = brain.logger
        ollama.conversation_history = []

        prompt = ollama._build_prompt("привет")
        self.assertIn("Промпт Олламы", prompt)
        self.assertIn("Голосовой стиль и подача: Сдержанно", prompt)

    def test_chatgpt_uses_openai_v1_and_configured_prompt_live(self):
        from ai.chatgpt_integration import ChatGPTIntegration

        state = {
            "ai": {"system_prompt": "Мой промпт", "model": "gpt-4o-mini"},
            "voice.prompt": "Британский стиль",
        }
        calls = []

        class FakeResponse:
            def __init__(self):
                self.choices = [types.SimpleNamespace(
                    message=types.SimpleNamespace(content="Ответ модели")
                )]
                self.usage = types.SimpleNamespace(total_tokens=7)

        class FakeCompletions:
            def create(self, **kwargs):
                calls.append(kwargs)
                return FakeResponse()

        class FakeClient:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.chat = types.SimpleNamespace(
                    completions=types.SimpleNamespace(create=FakeCompletions().create)
                )

        fake_module = types.ModuleType("openai")
        fake_module.OpenAI = FakeClient

        brain = JarvisBrain.__new__(JarvisBrain)
        brain.logger = Mock()

        def cfg_get(key, default=None):
            if key in state:
                return state[key]
            return default

        brain.config = Mock()
        brain.config.get.side_effect = cfg_get
        brain.config.get_env.side_effect = lambda k, d=None: "sk-test" if k == "OPENAI_API_KEY" else d
        brain.config.openai_max_tokens = 500
        brain.config.openai_temperature = 0.7
        brain.config.openai_model = "gpt-4o-mini"

        with patch.dict(sys.modules, {"openai": fake_module}):
            integration = ChatGPTIntegration(brain)
            self.assertIn("Мой промпт", integration.system_prompt)
            self.assertIn("Британский стиль", integration.system_prompt)

            res = integration.chat("привет")
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["message"], "Ответ модели")
            self.assertEqual(res["model"], "gpt-4o-mini")
            self.assertEqual(calls[-1]["model"], "gpt-4o-mini")
            self.assertIn("Мой промпт", calls[-1]["messages"][0]["content"])

            # Меняем настройки на лету — следующий запрос должен использовать новый промпт/модель
            state["ai"] = {"system_prompt": "Новый промпт", "model": "gpt-4o"}
            state["voice.prompt"] = "Кратко"
            res2 = integration.chat("ещё раз")
            self.assertEqual(res2["status"], "ok")
            self.assertEqual(calls[-1]["model"], "gpt-4o")
            self.assertIn("Новый промпт", calls[-1]["messages"][0]["content"])
            self.assertIn("Кратко", calls[-1]["messages"][0]["content"])


class RouterWiringTests(unittest.TestCase):
    def _router(self):
        from ai.llm_router import LLMRouter

        router = LLMRouter.__new__(LLMRouter)
        router.logger = Mock()
        router.mode = "local"
        router.current_provider = None
        router._network_cached = False
        router._network_cache_time = 0
        router._network_cache_ttl = 30
        router.openai = Mock()
        router.openai.chat.return_value = {"status": "ok", "message": "cloud"}
        router.ollama = Mock()
        router.ollama.is_available = False
        router.llama_cpp = Mock()
        router.llama_cpp.is_ready.return_value = False
        router.brain = Mock()
        router.brain.config.get.return_value = ""
        return router

    def test_local_mode_never_uses_openai(self):
        router = self._router()
        router._check_openai_key = Mock(return_value=True)
        result = router.chat("привет")
        self.assertEqual(result["status"], "error")
        router.openai.chat.assert_not_called()

    def test_local_mode_falls_back_to_ollama_when_llama_fails(self):
        router = self._router()
        router.llama_cpp.is_ready.return_value = True
        router.llama_cpp.chat.return_value = {"status": "error", "message": "fail"}
        router.ollama.is_available = True
        router.ollama.chat.return_value = {"status": "ok", "message": "ollama", "source": "local"}
        result = router.chat("привет")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(router.current_provider, "ollama")
        router.openai.chat.assert_not_called()

    def test_init_applies_provider_config(self):
        from ai.llm_router import LLMRouter

        router = LLMRouter.__new__(LLMRouter)
        router.brain = Mock()
        router.brain.config.get.return_value = "ollama"
        router.openai = Mock()
        router.ollama = Mock()
        router.llama_cpp = Mock()
        router.mode = "auto"
        router._apply_config_mode()
        self.assertEqual(router.mode, "ollama")
        router.ollama.refresh_config.assert_called_once()

    def test_extract_ip_strips_port(self):
        from core.websocket_server import JarvisWebSocketServer

        self.assertEqual(JarvisWebSocketServer._extract_ip(("192.168.1.5", 54321)), "192.168.1.5")
        self.assertEqual(JarvisWebSocketServer._extract_ip("('10.0.0.7', 4444)"), "10.0.0.7")


class SettingsHooksTests(unittest.TestCase):
    def test_apply_runtime_settings_syncs_all_modules(self):
        from core.settings_hooks import apply_runtime_settings

        brain = SimpleNamespace()
        brain.config = Mock()
        brain.config.get.return_value = ""
        brain.llm_router = Mock()
        brain.vision = SimpleNamespace(api_key="old", model="gpt-4o-mini")
        brain.streaming_tts = SimpleNamespace(api_key="old")
        brain.weather_module = SimpleNamespace(api_key="old")
        brain.news_module = SimpleNamespace(api_key="old")
        brain.smart_home = Mock()

        with patch.dict(os.environ, {
            "OPENAI_API_KEY": "sk-new",
            "OPENWEATHER_API_KEY": "weather-key",
            "NEWS_API_KEY": "news-key",
            "HOME_ASSISTANT_URL": "http://ha.local:8123",
            "HOME_ASSISTANT_TOKEN": "ha-token",
        }, clear=False):
            res = apply_runtime_settings(brain)

        self.assertEqual(res["status"], "ok")
        brain.llm_router.refresh_config.assert_called_once()
        self.assertEqual(brain.vision.api_key, "sk-new")
        self.assertEqual(brain.streaming_tts.api_key, "sk-new")
        self.assertEqual(brain.weather_module.api_key, "weather-key")
        self.assertEqual(brain.news_module.api_key, "news-key")
        brain.smart_home.reload_config.assert_called_once()

    def test_weather_news_api_key_is_dynamic(self):
        from modules.news import NewsModule
        from modules.weather import WeatherModule

        env = {}

        def get_env(key, default=None):
            return env.get(key, default)

        brain = SimpleNamespace(logger=Mock(), config=Mock())
        brain.config.get_env.side_effect = get_env
        weather = WeatherModule(brain)
        news = NewsModule(brain)

        self.assertEqual(weather.api_key, "")
        env["OPENWEATHER_API_KEY"] = "w1"
        self.assertEqual(weather.api_key, "w1")
        env["OPENWEATHER_API_KEY"] = ""
        self.assertEqual(weather.api_key, "")

        env["NEWS_API_KEY"] = "n1"
        self.assertEqual(news.api_key, "n1")
        env["NEWS_API_KEY"] = ""
        self.assertEqual(news.api_key, "")

    def test_smart_home_reads_env_credentials_and_reloads(self):
        from modules.smart_home import SmartHome

        env = {
            "HOME_ASSISTANT_URL": "http://ha.local:8123/",
            "HOME_ASSISTANT_TOKEN": "ha-token",
        }
        brain = SimpleNamespace(logger=Mock(), config=Mock())
        brain.config.get.return_value = {"enabled": False, "provider": "home_assistant"}
        brain.config.get_env.side_effect = lambda k, d=None: env.get(k, d)

        with patch("modules.smart_home.REQUESTS_AVAILABLE", False):
            sh = SmartHome(brain)
            self.assertTrue(sh.enabled)
            self.assertEqual(sh.ha_url, "http://ha.local:8123")
            self.assertEqual(sh.ha_token, "ha-token")

            env["HOME_ASSISTANT_URL"] = "http://new-ha:8123/"
            env["HOME_ASSISTANT_TOKEN"] = "new-token"
            res = sh.reload_config()
            self.assertEqual(res["url"], "http://new-ha:8123")
            self.assertEqual(sh.ha_token, "new-token")


class VoiceSpeakerSwitchTests(unittest.TestCase):
    def test_set_voice_same_silero_updates_primary_without_reload(self):
        from voice.speaker import VoiceSpeaker

        sp = VoiceSpeaker.__new__(VoiceSpeaker)
        sp.brain = Mock()
        sp.logger = Mock()
        sp.engine = SimpleNamespace(speaker="aidar")
        sp.engine_name = "silero"
        sp.primary_engine = "piper"
        sp._init_error = "old"

        res = sp.set_voice("silero:aidar")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(sp.primary_engine, "silero")
        self.assertIsNone(sp._init_error)
        sp.brain.config.save.assert_called()


class FakeWebSocket:
    def __init__(self, address=("10.0.0.5", 1234)):
        self.messages = []
        self.remote_address = address
        self.closed = False

    async def send(self, message):
        self.messages.append(message)

    async def close(self, code=1000, reason=""):
        self.closed = True


class WebSocketAuthFixTests(unittest.IsolatedAsyncioTestCase):
    def _server(self, qr_connection=None):
        from core.websocket_server import JarvisWebSocketServer

        brain = Mock()
        brain.logger = Mock()
        brain.config = Mock()
        brain.config.get.return_value = False  # require_approval=False для теста
        brain.qr_connection = qr_connection
        srv = JarvisWebSocketServer.__new__(JarvisWebSocketServer)
        srv.brain = brain
        srv.logger = brain.logger
        srv.connected_clients = set()
        srv.client_info = {}
        srv.command_log = []
        srv._loop = None
        srv._auth_failures = {}
        srv.devices = {}
        srv.devices_file = Path(tempfile.mkdtemp()) / "mobile_devices.json"
        return srv

    def _register_ws(self, srv, ws, ip="10.0.0.5", port=1234):
        srv.client_info[ws] = {
            "device_name": "Unknown",
            "address": f"('{ip}', {port})",
            "ip": ip,
            "authenticated": False,
        }

    async def test_trusted_token_reconnect_does_not_create_duplicate_token(self):
        srv = self._server()
        token = srv.issue_device_token("Phone")
        ws = FakeWebSocket()
        self._register_ws(srv, ws)
        await srv.process_message(ws, json.dumps({"type": "auth", "token": token}))
        messages = [json.loads(m) for m in ws.messages]
        ok = [m for m in messages if m.get("type") == "auth_success"]
        self.assertEqual(len(ok), 1)
        self.assertEqual(ok[0]["device_token"], token)
        self.assertEqual(len(srv.devices), 1)
        self.assertTrue(srv.client_info[ws]["authenticated"])

    async def test_rate_limit_is_keyed_by_ip_not_port(self):
        qr = Mock()
        qr.validate_token.return_value = {"status": "error", "message": "Недействительный токен"}
        srv = self._server(qr_connection=qr)
        ws1 = FakeWebSocket(("10.0.0.9", 1111))
        ws2 = FakeWebSocket(("10.0.0.9", 2222))
        self._register_ws(srv, ws1, ip="10.0.0.9", port=1111)
        self._register_ws(srv, ws2, ip="10.0.0.9", port=2222)

        for i in range(8):
            ws = ws1 if i % 2 == 0 else ws2
            await srv.process_message(ws, json.dumps({"type": "auth", "token": f"bad{i}"}))
            self.assertFalse(srv.client_info[ws]["authenticated"])

        ws3 = FakeWebSocket(("10.0.0.9", 3333))
        self._register_ws(srv, ws3, ip="10.0.0.9", port=3333)
        await srv.process_message(ws3, json.dumps({"type": "auth", "token": "bad9"}))
        last = json.loads(ws3.messages[-1])
        self.assertIn("Слишком много попыток", last["message"])
        self.assertTrue(ws3.closed)


class MobileServerSecurityTests(unittest.IsolatedAsyncioTestCase):
    def _server(self, device_token=None):
        from mobile.server import MobileServer

        brain = Mock()
        brain.logger = Mock()
        brain.ws_server = Mock()
        brain.ws_server.validate_device_token.side_effect = (
            lambda t: {"device_name": "Phone"} if device_token and t == device_token else None
        )
        brain.qr_connection = Mock()
        brain.qr_connection.validate_token.return_value = {"status": "ok", "device_name": "QR"}
        srv = MobileServer.__new__(MobileServer)
        srv.brain = brain
        srv.tokens = {"legacy-token": {"username": "old"}}
        return srv

    async def test_legacy_and_qr_tokens_are_rejected(self):
        srv = self._server(device_token="trusted-token")
        req = SimpleNamespace(headers={"Authorization": "Bearer legacy-token"}, query={})
        self.assertIsNone(srv._verify_token(req))
        req2 = SimpleNamespace(headers={}, query={"token": "qr-token"})
        self.assertIsNone(srv._verify_token(req2))
        req3 = SimpleNamespace(headers={"Authorization": "Bearer trusted-token"}, query={})
        self.assertEqual(srv._verify_token(req3), "Phone")

    async def test_auth_login_and_register_are_disabled(self):
        srv = self._server()
        resp = await srv.handle_auth_disabled(SimpleNamespace())
        self.assertEqual(resp.status, 403)
        body = json.loads(resp.text)
        self.assertIn("QR", body["error"])

    async def test_smart_home_object_devices_are_normalized(self):
        from mobile.server import MobileServer

        srv = MobileServer.__new__(MobileServer)
        srv.brain = SimpleNamespace(smart_home=SimpleNamespace(get_devices=lambda: {
            "status": "ok",
            "devices": {"light.kitchen": {"state": "on"}, "sensor.temp": {"state": "22"}},
        }))
        devices = srv._normalize_devices(srv._smart_home_devices())
        ids = {d["entity_id"] for d in devices}
        self.assertEqual(ids, {"light.kitchen", "sensor.temp"})


if __name__ == "__main__":
    unittest.main()
