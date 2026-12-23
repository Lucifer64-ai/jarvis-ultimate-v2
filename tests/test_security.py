import json
import unittest
from unittest.mock import Mock

from core.brain import JarvisBrain
from core.websocket_server import JarvisWebSocketServer


class FakeWebSocket:
    def __init__(self):
        self.messages = []

    async def send(self, message):
        self.messages.append(message)


class ConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.brain = JarvisBrain.__new__(JarvisBrain)
        self.brain.logger = Mock()
        self.brain.hud = None
        self.brain.command_processor = None
        self.brain.pending_destructive_action = None
        self.brain.system_control = Mock()
        self.brain.system_control.shutdown.return_value = {
            "status": "ok",
            "message": "Выключение запланировано",
        }
        self.brain.system_control.restart.return_value = {
            "status": "ok",
            "message": "Перезагрузка запланирована",
        }
        self.brain._write_audit_log = Mock()

    def test_destructive_action_requires_confirmation(self):
        result = self.brain.process_command("выключи компьютер")
        self.assertEqual(result["status"], "confirmation_required")
        self.assertIsNotNone(self.brain.pending_destructive_action)
        self.brain.system_control.shutdown.assert_not_called()

    def test_confirmed_action_is_executed(self):
        self.brain.process_command("перезагрузи компьютер")
        result = self.brain.process_command("подтвердить")
        self.assertEqual(result["status"], "ok")
        self.brain.system_control.restart.assert_called_once()


class WebSocketAuthTests(unittest.IsolatedAsyncioTestCase):
    async def test_status_requires_authentication(self):
        brain = Mock()
        brain.logger = Mock()
        server = JarvisWebSocketServer(brain)
        websocket = FakeWebSocket()
        server.client_info[websocket] = {
            "device_name": "Unknown",
            "authenticated": False,
        }

        await server.process_message(websocket, '{"type":"get_status"}')

        response = json.loads(websocket.messages[-1])
        self.assertIn("Требуется авторизация", response["message"])


if __name__ == "__main__":
    unittest.main()
