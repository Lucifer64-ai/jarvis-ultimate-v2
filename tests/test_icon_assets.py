import struct
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class StaticIconAssetsTests(unittest.TestCase):
    def test_desktop_icons_exist_and_are_valid(self):
        ico_path = ROOT / "assets" / "jarvis.ico"
        png_path = ROOT / "assets" / "jarvis.png"
        self.assertTrue(ico_path.is_file(), "assets/jarvis.ico missing")
        self.assertTrue(png_path.is_file(), "assets/jarvis.png missing")

        ico_data = ico_path.read_bytes()
        reserved, image_type, count = struct.unpack_from("<HHH", ico_data)
        self.assertEqual((reserved, image_type), (0, 1))
        self.assertGreaterEqual(count, 1)

        png_data = png_path.read_bytes()
        self.assertEqual(png_data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack_from(">II", png_data, 16)
        self.assertEqual(width, height)
        self.assertGreaterEqual(width, 256)

    def test_android_icons_exist(self):
        res = ROOT / "mobile-app/android/app/src/main/res"
        for folder, size in {
            "mipmap-mdpi": 48,
            "mipmap-hdpi": 72,
            "mipmap-xhdpi": 96,
            "mipmap-xxhdpi": 144,
            "mipmap-xxxhdpi": 192,
        }.items():
            for name in ("ic_launcher.png", "ic_launcher_round.png"):
                path = res / folder / name
                self.assertTrue(path.is_file(), f"{folder}/{name} missing")
                data = path.read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack_from(">II", data, 16), (size, size))

        adaptive = res / "mipmap-anydpi-v26/ic_launcher.xml"
        self.assertTrue(adaptive.is_file())
        self.assertIn("@mipmap/ic_launcher_foreground", adaptive.read_text(encoding="utf-8"))
        for folder, fg_size in {
            "mipmap-mdpi": 108,
            "mipmap-hdpi": 162,
            "mipmap-xhdpi": 216,
            "mipmap-xxhdpi": 324,
            "mipmap-xxxhdpi": 432,
        }.items():
            fg = res / folder / "ic_launcher_foreground.png"
            self.assertTrue(fg.is_file(), f"{folder}/ic_launcher_foreground.png missing")
            data = fg.read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack_from(">II", data, 16), (fg_size, fg_size))

    def test_icon_generators_are_removed(self):
        self.assertFalse((ROOT / "generate_app_icons.py").exists())
        self.assertFalse((ROOT / "create_icon.py").exists())


if __name__ == "__main__":
    unittest.main()
