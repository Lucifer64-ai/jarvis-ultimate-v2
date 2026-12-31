"""Глобальная горячая клавиша Windows (Ctrl+Alt+J) для push-to-talk."""

import sys

from PyQt5.QtCore import QAbstractNativeEventFilter
from PyQt5.QtWidgets import QApplication

HOTKEY_ID = 0x4A415256  # 'JARV'
WM_HOTKEY = 0x0312


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, eventType, message):
        try:
            if sys.platform == "win32" and eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                import ctypes
                from ctypes import wintypes
                msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == WM_HOTKEY and int(msg.wParam) == HOTKEY_ID:
                    try:
                        self._callback()
                    except Exception:
                        pass
                    return True, 0
        except Exception:
            pass
        return False, 0


def register_push_to_talk(callback):
    """Зарегистрировать глобальную Ctrl+Alt+J (только Windows). Возвращает handle или None."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        user32 = ctypes.windll.user32
        MOD_ALT = 0x0001
        MOD_CONTROL = 0x0002
        MOD_NOREPEAT = 0x4000
        VK_J = 0x4A
        if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_J):
            return None
        app = QApplication.instance()
        if app is None:
            return None
        filt = _WinHotkeyFilter(callback)
        app.installNativeEventFilter(filt)
        return {"filter": filt, "id": HOTKEY_ID}
    except Exception:
        return None


def unregister_push_to_talk(handle):
    if not handle or sys.platform != "win32":
        return
    try:
        import ctypes
        app = QApplication.instance()
        if app is not None and handle.get("filter") is not None:
            app.removeNativeEventFilter(handle["filter"])
        ctypes.windll.user32.UnregisterHotKey(None, int(handle.get("id", HOTKEY_ID)))
    except Exception:
        pass
