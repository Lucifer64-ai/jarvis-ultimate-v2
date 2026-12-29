import unittest
from unittest.mock import Mock

from core.brain import JarvisBrain


class JarvisPersonaTests(unittest.TestCase):
    def test_system_prompt_has_character_and_few_shot(self):
        from ai.jarvis_persona import build_system_prompt

        prompt = build_system_prompt()
        self.assertIn("J.A.R.V.I.S.", prompt)
        self.assertIn("Сэр", prompt)
        self.assertIn("Примеры стиля", prompt)
        self.assertIn("Джарвис", prompt)

    def test_phrases_and_greeting(self):
        from ai.jarvis_persona import phrase, greeting_by_hour

        self.assertIn("Сэр", phrase("thanks"))
        self.assertIn("95%", phrase("high_load", cpu=95))
        self.assertIn("Доброе утро", greeting_by_hour(9))
        self.assertIn("Добрый вечер", greeting_by_hour(20))
        self.assertIn("ночи", greeting_by_hour(2))

    def test_brain_character_responses(self):
        brain = JarvisBrain.__new__(JarvisBrain)
        brain.logger = Mock()
        brain.command_processor = None
        brain.pending_destructive_action = None
        brain.hud = None
        brain.quiet_mode = False
        brain.game_agent = None
        brain.learning_manager = None
        brain.system_control = None
        brain.mouse_control = None
        brain.screen_analyzer = None
        brain.vision = None
        brain.llm_router = None
        # достаточные для обработки «спасибо»/«пока»
        thanks = brain.process_command("спасибо")
        self.assertIn("услугам", thanks["message"])
        bye = brain.process_command("пока")
        self.assertIn("ожидания", bye["message"])


if __name__ == "__main__":
    unittest.main()
