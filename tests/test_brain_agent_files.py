import unittest
from unittest.mock import Mock

from core.brain import JarvisBrain


class BrainAgentFileTests(unittest.TestCase):
    def setUp(self):
        self.brain = JarvisBrain.__new__(JarvisBrain)
        self.brain.logger = Mock()
        self.brain.agent_manager = Mock()
        self.brain.toast_notifications = None
        self.brain.file_saver = Mock()
        self.brain.agent_manager.execute_task.return_value = {
            "status": "success",
            "agent": "Programmer",
            "message": "Task completed",
            "files": {"main.py": "print('hello')"}
        }

    def test_saves_agent_files_and_returns_project_directory(self):
        self.brain.file_saver.save_files.return_value = {
            "status": "success",
            "project_dir": "/tmp/jarvis-output",
            "files_saved": 1
        }

        result = self.brain._handle_agent_task("write a Python script")

        self.brain.file_saver.save_files.assert_called_once_with(
            {"main.py": "print('hello')"},
            project_name="write a Python script",
            agent_name="Programmer"
        )
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["project_dir"], "/tmp/jarvis-output")

    def test_reports_file_save_failure(self):
        self.brain.file_saver.save_files.return_value = {
            "status": "error",
            "message": "Disk is full"
        }

        result = self.brain._handle_agent_task("write a Python script")

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["message"], "Disk is full")


if __name__ == "__main__":
    unittest.main()
