import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from core.brain import JarvisBrain


class ConfirmationOrderingTests(unittest.TestCase):
    def setUp(self):
        self.brain = JarvisBrain.__new__(JarvisBrain)
        self.brain.logger = Mock()
        self.brain.hud = None
        self.brain.pending_destructive_action = None
        self.brain._write_audit_log = Mock()
        # CommandProcessor тоже умеет вызывать system.shutdown — подтверждение
        # должно срабатывать раньше него.
        self.brain.command_processor = Mock()
        self.brain.command_processor.process.return_value = {
            "status": "ok",
            "command": "shutdown",
            "action": "system.shutdown",
            "result": {"status": "ok"},
        }

    def test_destructive_command_is_blocked_before_command_processor(self):
        result = self.brain.process_command("выключи компьютер")
        self.assertEqual(result["status"], "confirmation_required")
        self.brain.command_processor.process.assert_not_called()

    def test_mute_command_is_not_a_shutdown(self):
        self.brain.command_processor = None
        self.brain.system_control = Mock()
        self.brain.system_control.mute.return_value = {"status": "ok", "message": "muted"}
        result = self.brain.process_command("выключи звук")
        self.assertNotEqual(result["status"], "confirmation_required")


class FileOrganizerTargetTests(unittest.TestCase):
    def test_empty_target_folder_does_not_organize_cwd(self):
        from modules.file_organizer import FileOrganizer

        brain = Mock()
        brain.logger = Mock()
        brain.config.get.side_effect = lambda key, default=None: (
            {"enabled": True, "target_folder": ""} if key == "file_organizer" else default
        )
        organizer = FileOrganizer(brain)
        self.assertEqual(organizer.custom_folder, Path.home() / "Downloads")
        result = organizer.organize_folder(str(Path.cwd()))
        self.assertEqual(result["status"], "error")
        self.assertTrue(Path("main.py").exists())


class ConfigFallbackTests(unittest.TestCase):
    def test_config_is_found_from_project_root(self):
        from core.config import Config

        with tempfile.TemporaryDirectory() as temp_dir:
            old_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                config = Config()
                self.assertTrue(config.config_file.is_file())
                self.assertEqual(config.get("app_name"), "JARVIS Ultimate")
            finally:
                os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
