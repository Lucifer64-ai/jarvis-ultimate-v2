import json
import tempfile
import unittest
from pathlib import Path

from core.config import Config


class ConfigTests(unittest.TestCase):
    def test_get_resolves_nested_keys_and_defaults(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text(
                json.dumps({"ui": {"hud_enabled": False}, "top_level": "value"}),
                encoding="utf-8"
            )
            config = Config(str(config_path))

        self.assertFalse(config.get("ui.hud_enabled", True))
        self.assertEqual(config.get("top_level"), "value")
        self.assertEqual(config.get("ui.missing", "fallback"), "fallback")

    def test_set_creates_nested_keys_and_save_persists_them(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text("{}", encoding="utf-8")
            config = Config(str(config_path))
            config.set("remote.websocket_port", 8765)
            config.set("mobile.enabled", True)
            config.save()

            reloaded = Config(str(config_path))
            self.assertEqual(reloaded.get("remote.websocket_port"), 8765)
            self.assertTrue(reloaded.get("mobile.enabled"))

    def test_backup_and_restore_configuration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            config_path = temp_path / "config.json"
            config_path.write_text(json.dumps({"ui": {"theme": "dark"}}), encoding="utf-8")
            config = Config(str(config_path))

            backup = config.backup(str(temp_path / "backups"))
            config.set("ui.theme", "light")
            config.save()
            restore = config.restore(backup["path"])

            self.assertEqual(restore["status"], "ok")
            self.assertEqual(config.get("ui.theme"), "dark")


if __name__ == "__main__":
    unittest.main()
