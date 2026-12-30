"""
Windows Toast Уведомления (win10toast -> plyer fallback, без спама предупреждений)
"""

from typing import Dict, Optional


class ToastNotifications:
    """Всплывающие Windows уведомления."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger
        self.app_name = "JARVIS"
        self._backend = None
        self._warned = False

    def _detect_backend(self) -> str:
        if self._backend is not None:
            return self._backend
        try:
            from win10toast import ToastNotifier  # noqa: F401
            self._backend = "win10toast"
            return self._backend
        except Exception:
            pass
        try:
            from plyer import notification  # noqa: F401
            self._backend = "plyer"
            return self._backend
        except Exception:
            pass
        self._backend = "none"
        return self._backend

    def _warn_once(self):
        if not self._warned:
            self._warned = True
            try:
                self.logger.warning("Toast-уведомления недоступны (win10toast/plyer не работают в сборке)")
            except Exception:
                pass

    def show_toast(self, title: str, message: str, icon: str = None, duration: int = 5) -> Dict:
        """Показать toast уведомление."""
        backend = self._detect_backend()
        if backend == "win10toast":
            try:
                from win10toast import ToastNotifier
                toaster = ToastNotifier()
                toaster.show_toast(
                    title,
                    message,
                    icon_path=icon,
                    duration=duration,
                    threaded=True
                )
                self.logger.info(f"Toast: {title} - {message}")
                return {"status": "ok", "message": "Уведомление показано"}
            except Exception as e:
                try:
                    self.logger.debug(f"win10toast не сработал: {e}")
                except Exception:
                    pass
                # Пробуем запасной вариант
                if self._try_plyer(title, message, duration):
                    return {"status": "ok", "message": "Уведомление показано"}
                self._warn_once()
                return {"status": "error", "message": str(e)}
        if backend == "plyer":
            if self._try_plyer(title, message, duration):
                return {"status": "ok", "message": "Уведомление показано"}
            self._backend = "none"
        self._warn_once()
        return {"status": "error", "message": "Toast-уведомления недоступны"}

    def _try_plyer(self, title: str, message: str, duration: int = 5) -> bool:
        try:
            from plyer import notification
            notification.notify(
                title=str(title),
                message=str(message),
                app_name=self.app_name,
                timeout=int(duration),
            )
            try:
                self.logger.info(f"Toast (plyer): {title} - {message}")
            except Exception:
                pass
            return True
        except Exception:
            return False

    def show_info(self, message: str) -> Dict:
        """Информационное уведомление."""
        return self.show_toast("JARVIS", message)

    def show_warning(self, message: str) -> Dict:
        """Предупреждение."""
        return self.show_toast("JARVIS - Предупреждение", message)

    def show_error(self, message: str) -> Dict:
        """Ошибка."""
        return self.show_toast("JARVIS - Ошибка", message)

    def show_success(self, message: str) -> Dict:
        """Успех."""
        return self.show_toast("JARVIS - Успешно", message)
