import unittest
from unittest.mock import Mock, patch

from core.brain import JarvisBrain


class GameAgentTests(unittest.TestCase):
    def setUp(self):
        self.brain = JarvisBrain.__new__(JarvisBrain)
        self.brain.logger = Mock()
        self.brain.command_processor = None
        self.brain.pending_destructive_action = None
        self.brain.game_agent = None
        self.brain.learning_manager = None

    def _make_agent(self, **cfg):
        from ai.game_agent import GameAgent

        config = Mock()
        config.get.return_value = {"enabled": True, "require_confirmation": True, **cfg}
        config.get_env.return_value = None
        self.brain.config = config
        return GameAgent(self.brain)

    def test_requires_confirmation_before_acting(self):
        agent = self._make_agent()
        result = agent.run_task("нажми на кнопку старта")
        self.assertEqual(result["status"], "confirmation_required")
        self.assertFalse(agent.running)
        self.assertIsNotNone(agent._pending_task)

        cancelled = agent.cancel_pending()
        self.assertEqual(cancelled["status"], "ok")
        self.assertIsNone(agent._pending_task)

    def test_sanitize_blocks_unknown_actions(self):
        agent = self._make_agent()
        decision = agent._sanitize({"action": "eval_python", "code": "print(1)"})
        self.assertEqual(decision["action"], "wait")

        ok = agent._sanitize({"action": "click", "x": 10, "y": 20, "evil": 1})
        self.assertEqual(ok["action"], "click")
        self.assertEqual(ok["x"], 10)
        self.assertNotIn("evil", ok)

    def test_key_whitelist(self):
        agent = self._make_agent(allowed_keys=["enter"])
        with patch("ai.game_agent.PYAUTOGUI_AVAILABLE", True), patch("ai.game_agent.pyautogui") as pag:
            agent.execute({"action": "key", "key": "enter"})
            pag.press.assert_called_with("enter")
            pag.reset_mock()
            agent.execute({"action": "key", "key": "format_disk"})
            pag.press.assert_not_called()

    def test_loop_executes_decision(self):
        agent = self._make_agent(max_steps=1, step_delay=0)
        agent.capture = Mock()
        agent.decide = Mock(return_value={"action": "click", "x": 5, "y": 6})
        with patch("ai.game_agent.PYAUTOGUI_AVAILABLE", True), patch("ai.game_agent.pyautogui") as pag:
            agent.execute = agent.execute
            # Run loop synchronously
            agent.running = True
            agent._loop("кликни кнопку")
            pag.click.assert_called_once_with(5, 6)
        self.assertEqual(len(agent.history), 1)


class OfflineRouterTests(unittest.TestCase):
    def _make_router(self, llama_ready=True, openai_key=False):
        from ai.llm_router import LLMRouter

        router = LLMRouter.__new__(LLMRouter)
        router.logger = Mock()
        router.mode = "auto"
        router.current_provider = None
        router._network_cached = False
        router._network_cache_time = 0
        router._network_cache_ttl = 30
        router.openai = Mock() if openai_key else None
        router.ollama = None
        router.llama_cpp = Mock()
        router.llama_cpp.is_ready.return_value = llama_ready
        router.llama_cpp.chat.return_value = {"status": "ok", "message": "local answer", "source": "local"}
        return router

    def test_local_llama_preferred_without_any_key(self):
        router = self._make_router(llama_ready=True, openai_key=False)
        result = router.chat("привет")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(router.current_provider, "llama_cpp")
        router.llama_cpp.chat.assert_called_once()

    def test_local_works_without_network(self):
        router = self._make_router(llama_ready=True)
        router._check_network = Mock(return_value=False)
        result = router.chat("привет")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["source"], "local")

    def test_no_model_returns_helpful_message(self):
        router = self._make_router(llama_ready=False, openai_key=False)
        result = router.chat("привет")
        self.assertEqual(result["status"], "error")
        self.assertIn("setup_models", result["message"])


class GameAgentOfflineTests(unittest.TestCase):
    def setUp(self):
        self.brain = JarvisBrain.__new__(JarvisBrain)
        self.brain.logger = Mock()
        self.brain.llm_router = None
        self.brain.llama_cpp = None
        cfg = Mock()
        cfg.get.return_value = {"enabled": True, "allowed_keys": ["enter", "esc"]}
        cfg.get_env.return_value = None
        self.brain.config = cfg
        from ai.game_agent import GameAgent

        self.agent = GameAgent(self.brain)

    def test_heuristic_coordinates_without_ai(self):
        decision = self.agent._heuristic_decide("нажми 500 300", None)
        self.assertEqual(decision["action"], "click")
        self.assertEqual((decision["x"], decision["y"]), (500, 300))

    def test_heuristic_key_without_ai(self):
        decision = self.agent._heuristic_decide("нажми enter", None)
        self.assertEqual(decision["action"], "key")
        self.assertEqual(decision["key"], "enter")

    def test_local_llm_decision_uses_ocr_elements(self):
        import json
        from types import SimpleNamespace
        llm = Mock()
        llm.is_ready.return_value = True
        llm.complete_json.return_value = json.dumps({"action": "click", "element": 1})
        self.brain.llm_router = SimpleNamespace(llama_cpp=llm)
        self.agent._ocr_elements = Mock(return_value=[
            {"text": "Играть", "x": 400, "y": 300, "width": 80, "height": 30, "confidence": 0.9}
        ])
        decision = self.agent.decide("нажми на кнопку Играть", None, 1)
        self.assertEqual(decision["action"], "click")
        self.assertEqual((decision["x"], decision["y"]), (400, 300))


class VisionAndLearningWiringTests(unittest.TestCase):
    def test_vision_without_key_returns_message(self):
        from ai.vision import VisionModule

        vision = VisionModule(api_key="")
        self.assertIn("ключ", vision.analyze_screen("что на экране").lower())

    def test_brain_has_game_agent_and_vision_attributes(self):
        brain = JarvisBrain.__new__(JarvisBrain)
        brain.logger = Mock()
        brain.command_processor = None
        brain.pending_destructive_action = None
        brain.game_agent = None
        brain.learning_manager = None
        # agent command without module -> error, not crash
        res = brain._handle_game_agent_command("играй в шахматы")
        self.assertEqual(res["status"], "error")


class HardwareProfileTests(unittest.TestCase):
    def test_rtx4060_with_20gb_budget_recommends_14b(self):
        from ai import hardware_profile as hp
        old_vram, old_ram = hp.detect_vram_gb, hp.detect_ram_gb
        try:
            hp.detect_vram_gb = lambda: {"gpu_name": "RTX 4060", "vram_gb": 8.0, "vendor": "nvidia"}
            hp.detect_ram_gb = lambda: 64.0
            rec = hp.recommend(ram_budget_gb=20)
            self.assertEqual(rec["recommended_model"], "qwen2.5-14b")
            layers = rec["settings"]["n_gpu_layers"]
            self.assertIsInstance(layers, int)
            self.assertGreater(layers, 0)
            self.assertLess(layers, hp.MODEL_LAYERS["qwen2.5-14b"])

            rec7 = hp.recommend("qwen2.5-7b", ram_budget_gb=20)
            self.assertEqual(rec7["settings"]["n_gpu_layers"], -1)
        finally:
            hp.detect_vram_gb, hp.detect_ram_gb = old_vram, old_ram

    def test_cpu_only_keeps_gpu_free(self):
        from ai import hardware_profile as hp
        old_vram, old_ram = hp.detect_vram_gb, hp.detect_ram_gb
        try:
            hp.detect_vram_gb = lambda: {"gpu_name": "RTX 4060", "vram_gb": 8.0, "vendor": "nvidia"}
            hp.detect_ram_gb = lambda: 64.0
            rec = hp.recommend(ram_budget_gb=20, cpu_only=True)
            self.assertEqual(rec["settings"]["n_gpu_layers"], 0)
            self.assertEqual(rec["recommended_model"], "qwen2.5-14b")
        finally:
            hp.detect_vram_gb, hp.detect_ram_gb = old_vram, old_ram




class QuietModeAndLazyLoadTests(unittest.TestCase):
    def test_llama_unload_and_lazy_ready(self):
        from types import SimpleNamespace
        from ai.llama_cpp_integration import LlamaCppIntegration

        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        cfg = Mock()
        cfg.get.return_value = {"lazy_load": True}
        b.config = cfg
        llama = LlamaCppIntegration.__new__(LlamaCppIntegration)
        llama.brain = b
        llama.logger = Mock()
        import os
        import tempfile
        from pathlib import Path
        llama.model_path = "models/llm/nonexistent.gguf"
        llama.model_dir = Path(tempfile.mkdtemp())
        llama.lazy_load = True
        llama.llama_installed = True
        llama.is_available = False
        llama.model = object()
        llama.model_name = "x.gguf"
        llama.last_tokens_per_sec = None
        llama.last_load_seconds = None
        llama.conversation_history = []
        llama.max_history = 20
        prev_cwd = os.getcwd()
        os.chdir(tempfile.mkdtemp())  # изолированный cwd: в репо может лежать модель
        try:
            self.assertTrue(llama.is_ready() is False)  # файла нет
        finally:
            os.chdir(prev_cwd)
        out = llama.unload()
        self.assertEqual(out["status"], "ok")
        self.assertIsNone(llama.model)

    def _brain_for_quiet(self, cfg):
        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.quiet_mode = False
        b.command_processor = None
        b.pending_destructive_action = None
        cfg_obj = Mock()
        cfg_obj.get.side_effect = lambda key, default=None: cfg if key == "gaming_mode" else default
        b.config = cfg_obj
        b.system_monitor = Mock()
        b.proactive_assistant = Mock()
        b.voice_recognizer = Mock()
        b.holographic_hud = Mock()
        b.game_agent = Mock(running=False)
        llama = Mock()
        llama.n_threads = 16
        llama.n_ctx = 8192
        llama.enter_reduced_mode.return_value = {"status": "ok", "n_threads": 6, "n_ctx": 2048}
        b.llm_router = Mock(llama_cpp=llama)
        return b, llama

    def test_gaming_mode_soft_keeps_jarvis_interactive(self):
        cfg = {"n_threads": 6, "n_ctx": 2048, "unload_llm": False,
               "pause_system_monitor": True, "pause_proactive": True,
               "pause_voice": False, "pause_hud": False}
        b, llama = self._brain_for_quiet(cfg)

        res = b.set_quiet_mode(True)
        self.assertEqual(res["status"], "ok")
        self.assertTrue(b.quiet_mode)
        # тяжёлый фон остановлен
        b.system_monitor.stop.assert_called_once()
        b.proactive_assistant.stop.assert_called_once()
        # взаимодействие сохранено: голос, HUD и LLM не выключены/не выгружены
        b.voice_recognizer.stop_listening.assert_not_called()
        b.holographic_hud.stop.assert_not_called()
        llama.unload.assert_not_called()
        # LLM в экономном профиле (меньше потоки/контекст)
        llama.enter_reduced_mode.assert_called_once()
        self.assertIn("llm", res)

        res = b.set_quiet_mode(False)
        self.assertFalse(b.quiet_mode)
        b.system_monitor.start.assert_called_once()
        b.proactive_assistant.start.assert_called_once()
        llama.exit_reduced_mode.assert_called_once()

    def test_gaming_mode_legacy_full_quiet_flags(self):
        cfg = {"n_threads": 6, "unload_llm": True, "pause_system_monitor": True,
               "pause_proactive": True, "pause_voice": True, "pause_hud": True}
        b, llama = self._brain_for_quiet(cfg)
        res = b.set_quiet_mode(True)
        self.assertTrue(b.quiet_mode)
        b.voice_recognizer.stop_listening.assert_called_once()
        b.holographic_hud.stop.assert_called_once()
        llama.unload.assert_called_once()
        b.set_quiet_mode(False)
        b.voice_recognizer.start_listening.assert_called_once()


if __name__ == "__main__":
    unittest.main()
