import tempfile
import unittest
import struct
from pathlib import Path

from generate_app_icons import generate_icons


class IconGenerationTests(unittest.TestCase):
    def test_generates_desktop_and_android_icons(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            generate_icons(root)

            icon_data = (root / "assets" / "jarvis.ico").read_bytes()
            reserved, image_type, count = struct.unpack_from("<HHH", icon_data)
            self.assertEqual((reserved, image_type), (0, 1))
            self.assertGreaterEqual(count, 1)

            png_path = (
                root
                / "mobile-app/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png"
            )
            png_data = png_path.read_bytes()
            self.assertEqual(png_data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack_from(">II", png_data, 16), (192, 192))

            self.assertTrue(
                (
                    root
                    / "mobile-app/android/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml"
                ).is_file()
            )


if __name__ == "__main__":
    unittest.main()
