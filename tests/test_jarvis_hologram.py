import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtGui import QImage, QPainter, QColor
    HAVE_QT = True
except Exception:  # PyQt5 не установлен
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, "PyQt5 недоступен")
class JarvisHologramTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_hologram_widget_paints_without_errors(self):
        from ui.jarvis_hologram import JarvisHologramWidget

        widget = JarvisHologramWidget(size=256, show_status=True)
        widget.set_status("READY")
        widget.set_voice_active(True)
        widget.set_voice_level(0.7)

        img = QImage(256, 256, QImage.Format_ARGB32)
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        widget.render(p)
        p.end()
        self.assertFalse(img.isNull())

    def test_hud_modules_build_and_render(self):
        import logging
        from types import SimpleNamespace

        from hud.holographic_ui import HolographicHUD
        from hud.jarvis_hud import JarvisHUD
        from modules.hud import JarvisHUD as ModulesHud

        stub = SimpleNamespace(
            logger=logging.getLogger("test"),
            config=SimpleNamespace(get=lambda k, d=None: d),
            system_monitor=None,
        )

        instances = [HolographicHUD(None), JarvisHUD(None), ModulesHud(stub)]
        for win in instances:
            win.resize(900, 700)
            win.show()
            self.app.processEvents()
            img = QImage(900, 700, QImage.Format_ARGB32)
            img.fill(QColor(8, 12, 21))
            p = QPainter(img)
            win.render(p)
            p.end()
            self.assertFalse(img.isNull())
            win.close()

    def test_chat_window_modern_hud_has_animated_hologram(self):
        from ui.chat_window import ChatWindow
        from ui.jarvis_hologram import JarvisHologramWidget

        win = ChatWindow(None)
        self.assertIsInstance(win.hologram, JarvisHologramWidget)
        self.assertTrue(win._tray_active is False)
        win.resize(1160, 760)
        win.show()
        self.app.processEvents()
        img = QImage(1160, 760, QImage.Format_ARGB32)
        img.fill(QColor(2, 6, 12))
        p = QPainter(img)
        win.render(p)
        p.end()
        self.assertFalse(img.isNull())
        win.hologram.pulse_response()
        win.hologram.set_mode("thinking")
        win.hologram.set_voice_active(True)
        win.hologram.set_voice_level(0.8)
        img2 = QImage(256, 256, QImage.Format_ARGB32)
        img2.fill(QColor(0, 0, 0, 0))
        p2 = QPainter(img2)
        win.hologram.render(p2)
        p2.end()
        self.assertFalse(img2.isNull())
        win._allow_close = True
        win.close()

    def test_main_window_uses_jarvis_hologram(self):
        from ui.main_window import MainWindow
        from ui.jarvis_hologram import JarvisHologramWidget

        win = MainWindow(None)
        self.assertIsInstance(win.arc_reactor, JarvisHologramWidget)
        win.resize(1000, 700)
        win.show()
        self.app.processEvents()
        img = QImage(1000, 700, QImage.Format_ARGB32)
        img.fill(QColor(8, 12, 21))
        p = QPainter(img)
        win.render(p)
        p.end()
        self.assertFalse(img.isNull())
        win.close()


if __name__ == "__main__":
    unittest.main()
