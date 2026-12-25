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


if __name__ == "__main__":
    unittest.main()
