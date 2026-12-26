import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock


class TaskStoreTests(unittest.TestCase):
    def test_persists_and_updates_tasks(self):
        from core.task_store import TaskStore

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "tasks.json"
            store = TaskStore(str(path), max_items=10)
            t = store.add("запусти браузер", source="mobile", status="pending")
            store.update(t["id"], status="ok", message="Запускаю браузер...")
            self.assertTrue(path.exists())

            reloaded = TaskStore(str(path))
            got = reloaded.get(t["id"])
            self.assertEqual(got["status"], "ok")
            self.assertEqual(got["message"], "Запускаю браузер...")
            self.assertEqual(reloaded.stats()["total"], 1)
            self.assertEqual(reloaded.list(limit=5)[0]["request"], "запусти браузер")

    def test_clear(self):
        from core.task_store import TaskStore

        with tempfile.TemporaryDirectory() as d:
            store = TaskStore(str(Path(d) / "tasks.json"))
            store.add("a")
            store.add("b")
            res = store.clear()
            self.assertEqual(res["cleared"], 2)
            self.assertEqual(store.list(), [])


class LaunchReportTests(unittest.TestCase):
    def _brain(self):
        from core.brain import JarvisBrain
        from core.task_store import TaskStore

        b = JarvisBrain.__new__(JarvisBrain)
        b.logger = Mock()
        b.hud = None
        b.quiet_mode = False
        b.pending_destructive_action = None
        b.task_store = TaskStore(str(Path(tempfile.mkdtemp()) / "tasks.json"))
        b.command_processor = None
        b.game_agent = None
        b.learning_manager = None
        b.app_launcher = Mock()
        b.app_launcher.apps = {"браузер": "chrome.exe", "блокнот": "notepad.exe"}
        b.app_launcher._clean_app_name = lambda x: (
            "браузер" if "браузер" in x.lower() else ("блокнот" if "блокнот" in x.lower() else x)
        )
        b.app_launcher.launch = Mock(return_value={"status": "ok", "message": "Запускаю браузер..."})
        b.ws_server = Mock()
        b.ws_server.push_notification = Mock(return_value={"status": "ok"})
        return b

    def test_voice_launch_sends_phone_report_and_saves_task(self):
        b = self._brain()
        res = b.process_command("Джарвис, запусти программу браузер")
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res.get("launch_report", {}).get("launched"))
        b.ws_server.push_notification.assert_called_once()
        args, kwargs = b.ws_server.push_notification.call_args
        self.assertIn("браузер", args[1])
        self.assertEqual(kwargs.get("kind"), "launch")
        tasks = b.task_store.list()
        self.assertEqual(tasks[0]["request"], "Джарвис, запусти программу браузер")
        self.assertEqual(tasks[0]["status"], "ok")

    def test_launch_failure_reports_error(self):
        b = self._brain()
        b.app_launcher.launch = Mock(return_value={"status": "error", "message": "не найдено"})
        res = b.process_command("запусти браузер")
        self.assertEqual(res["status"], "error")
        b.ws_server.push_notification.assert_called_once()
        self.assertEqual(b.ws_server.push_notification.call_args.kwargs.get("kind"), "error")


class AppLauncherParsingTests(unittest.TestCase):
    def test_clean_app_name(self):
        from modules.app_launcher import AppLauncher

        launcher = AppLauncher.__new__(AppLauncher)
        self.assertEqual(launcher._clean_app_name("Джарвис, запусти программу браузер"), "браузер")
        self.assertEqual(launcher._clean_app_name("запусти блокнот"), "блокнот")
        self.assertEqual(launcher._clean_app_name("открой приложение калькулятор"), "калькулятор")


class WebSocketDeviceTokenTests(unittest.TestCase):
    def test_persistent_device_token(self):
        from core.websocket_server import JarvisWebSocketServer

        brain = Mock()
        brain.logger = Mock()
        brain.config = Mock(websocket_tls_enabled=False)
        srv = JarvisWebSocketServer.__new__(JarvisWebSocketServer)
        srv.brain = brain
        srv.logger = brain.logger
        srv.connected_clients = set()
        srv.client_info = {}
        srv.command_log = []
        srv._loop = None
        srv.devices = {}
        srv.devices_file = Path(tempfile.mkdtemp()) / "mobile_devices.json"

        token = srv.issue_device_token("Phone")
        self.assertIsNotNone(srv.validate_device_token(token))
        self.assertIsNone(srv.validate_device_token("wrong"))


if __name__ == "__main__":
    unittest.main()
