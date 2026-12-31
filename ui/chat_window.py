"""
JARVIS Chat Window — окно общения с JARVIS (чат) с сворачиванием в трей.

При закрытии окна приложение продолжает работать в фоне (голосовой режим):
иконка остаётся в системном трее, голосовое прослушивание не останавливается.
"""

import html
import sys
import threading
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPixmap, QBrush
from PyQt5.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
    QSystemTrayIcon, QTextBrowser, QVBoxLayout, QWidget,
)


def _app_icon() -> QIcon:
    """Иконка приложения: assets/jarvis.ico или нарисованная заглушка."""
    try:
        app_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
        for name in ("jarvis.ico", "jarvis.svg", "jarvis.png"):
            p = app_root / "assets" / name
            if p.is_file():
                icon = QIcon(str(p))
                if not icon.isNull():
                    return icon
    except Exception:
        pass
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QBrush(QColor("#04121f")))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(2, 2, 60, 60)
    painter.setBrush(QBrush(QColor("#00d4ff")))
    painter.drawEllipse(14, 14, 36, 36)
    painter.setBrush(QBrush(QColor("#ffffff")))
    painter.drawEllipse(25, 25, 14, 14)
    painter.end()
    return QIcon(pm)


class ChatWindow(QWidget):
    """Окно чата с JARVIS. Закрытие сворачивает окно в трей."""

    response_ready = pyqtSignal(str, str)   # user_text, response
    voice_message = pyqtSignal(str, str)    # recognized text, response
    device_approval_requested = pyqtSignal(object)  # Steam Guard-подтверждение
    status_message = pyqtSignal(str)        # системные статусы (загрузка модели и т.п.)
    ptt_requested = pyqtSignal()            # глобальная горячая клавиша Ctrl+Alt+J

    def __init__(self, brain=None):
        super().__init__()
        self.brain = brain
        self._tray_active = False
        self._allow_close = False
        self._busy = False
        self._tray_notified = False
        self.tray = None
        self.dashboard = None

        self.setWindowTitle("JARVIS — чат")
        self.setWindowIcon(_app_icon())
        self.resize(920, 720)
        self.setMinimumSize(640, 480)
        self.setStyleSheet("""
            QWidget {
                background-color: #06101c;
                color: #e6f4ff;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Заголовок
        header = QHBoxLayout()
        title = QLabel("J.A.R.V.I.S.")
        title.setStyleSheet("color:#00e5ff; font-size:20px; font-weight:bold; letter-spacing:3px;")
        header.addWidget(title)
        header.addStretch()
        self.settings_btn = QPushButton("⚙ Настройки")
        self.settings_btn.setStyleSheet("""
            QPushButton {
                background-color: #0b4a6b; color: #ffffff; border: none;
                border-radius: 6px; padding: 6px 10px; font-size: 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #0f6c96; }
        """)
        self.settings_btn.clicked.connect(self.show_settings_dialog)
        header.addWidget(self.settings_btn)
        self.qr_btn = QPushButton("📱 Подключить телефон")
        self.qr_btn.setStyleSheet("""
            QPushButton {
                background-color: #0b5d86; color: #ffffff; border: none;
                border-radius: 6px; padding: 6px 12px; font-size: 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1192df; }
        """)
        self.qr_btn.clicked.connect(self.show_qr_dialog)
        header.addWidget(self.qr_btn)
        self.status_label = QLabel("ГОТОВ")
        self.status_label.setStyleSheet("color:#00ff80; font-size:12px; font-weight:bold;")
        header.addWidget(self.status_label)
        root.addLayout(header)

        # История чата
        self.chat = QTextBrowser()
        self.chat.setOpenExternalLinks(False)
        self.chat.setStyleSheet("""
            QTextBrowser {
                background-color: #0a1a2b;
                border: 1px solid #0e4d6e;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
            }
        """)
        root.addWidget(self.chat, stretch=1)

        # Поле ввода
        row = QHBoxLayout()
        row.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Напишите сообщение JARVIS…")
        self.input.setStyleSheet("""
            QLineEdit {
                background-color: #0c2135;
                border: 1px solid #0b5d86;
                border-radius: 6px;
                padding: 9px 12px;
                color: #ffffff;
                font-size: 13px;
            }
            QLineEdit:focus { border: 1px solid #00e5ff; }
        """)
        self.input.returnPressed.connect(self._send)
        row.addWidget(self.input, stretch=1)

        self.send_btn = QPushButton("Отправить")
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #0b73b5;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 9px 18px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #1192df; }
            QPushButton:disabled { background-color: #1c3a50; color: #7a9bb3; }
        """)
        self.send_btn.clicked.connect(self._send)
        row.addWidget(self.send_btn)
        root.addLayout(row)

        hint = QLabel("Закройте окно — JARVIS продолжит работать в трее и слушать голосовые команды.")
        hint.setStyleSheet("color:#6fa8c9; font-size:11px;")
        root.addWidget(hint)

        self.response_ready.connect(self._on_response)
        self.voice_message.connect(self._on_voice_message)
        self.device_approval_requested.connect(self._on_device_approval_requested)
        self.status_message.connect(self.add_system)
        self.ptt_requested.connect(self._toggle_mic_hotkey)

        if brain is not None:
            try:
                if not hasattr(brain, "_ui_message_callbacks"):
                    brain._ui_message_callbacks = []
                brain._ui_message_callbacks.append(self._emit_voice_message)
            except Exception:
                pass
            try:
                brain.register_device_approval_handler(self._approval_handler)
            except Exception:
                pass
            try:
                if hasattr(brain, "register_status_callback"):
                    brain.register_status_callback(self._emit_status_message)
            except Exception:
                pass
            try:
                if hasattr(brain, "register_quit_handler"):
                    brain.register_quit_handler(self.quit_application)
            except Exception:
                pass

        self._global_hotkey = None
        self._ptt_shortcut = None
        self._setup_hotkeys()

        self.add_system(
            "Чат с JARVIS готов. Пишите сюда или говорите голосом "
            "(слово-активация «Джарвис», push-to-talk Ctrl+Alt+J)."
        )
        try:
            if brain is not None and not bool(brain.config.get("ui.onboarding_done", False)):
                QTimer.singleShot(1200, self._start_onboarding)
        except Exception:
            pass

    def _setup_hotkeys(self):
        try:
            from PyQt5.QtWidgets import QShortcut
            from PyQt5.QtGui import QKeySequence
            self._ptt_shortcut = QShortcut(QKeySequence("Ctrl+Alt+J"), self)
            self._ptt_shortcut.activated.connect(self._toggle_mic_hotkey)
        except Exception:
            pass
        try:
            from ui.global_hotkey import register_push_to_talk
            self._global_hotkey = register_push_to_talk(self.ptt_requested.emit)
        except Exception:
            self._global_hotkey = None

    def _toggle_mic_hotkey(self):
        vr = getattr(self.brain, "voice_recognizer", None)
        if vr is None:
            return
        try:
            if getattr(vr, "is_listening", False):
                vr.stop_listening()
                self.add_system("Микрофон выключен (Ctrl+Alt+J).")
            else:
                vr.start_listening()
                self.add_system("Слушаю (Ctrl+Alt+J).")
        except Exception:
            pass

    def _emit_status_message(self, text: str) -> None:
        try:
            self.status_message.emit(str(text))
        except Exception:
            pass

    def _start_onboarding(self):
        try:
            self.add_system(
                "Первый запуск: проверьте микрофон, голос, модель ИИ и при желании "
                "подключите телефон в окне настроек."
            )
        except Exception:
            pass
        try:
            self.show_settings_dialog()
            cfg = getattr(self.brain, "config", None)
            if cfg is not None:
                cfg.set("ui.onboarding_done", True)
                cfg.save()
        except Exception:
            pass

    # ------------------------------------------------------------------ UI helpers
    def _add_bubble(self, sender: str, text: str, user: bool = False) -> None:
        safe = html.escape(str(text)).replace("\n", "<br>")
        if user:
            bg, label_color, sender_txt = "#0d4b7a", "#9fdcff", "Вы"
            align, width = "right", "78%"
        else:
            bg, label_color, sender_txt = "#0c2233", "#00e5ff", "JARVIS"
            align, width = "left", "86%"
        self.chat.append(
            f'<table align="{align}" width="{width}" cellspacing="0" cellpadding="8">'
            f'<tr><td bgcolor="{bg}">'
            f'<span style="color:{label_color}; font-size:11px; font-weight:bold;">{sender_txt} · {sender}</span><br>'
            f'<span style="color:#ffffff; font-size:13px;">{safe}</span>'
            f'</td></tr></table><br>'
        )
        sb = self.chat.verticalScrollBar()
        sb.setValue(sb.maximum())

    def add_user(self, text: str) -> None:
        self._add_bubble("", text, user=True)

    def add_assistant(self, text: str) -> None:
        self._add_bubble("", text, user=False)

    def add_system(self, text: str) -> None:
        safe = html.escape(str(text)).replace("\n", "<br>")
        self.chat.append(
            f'<p style="color:#6fa8c9; font-size:11px; text-align:center;">{safe}</p>'
        )
        sb = self.chat.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.send_btn.setEnabled(not busy)
        self.input.setEnabled(not busy)
        if busy:
            self.status_label.setText("ДУМАЮ…")
            self.status_label.setStyleSheet("color:#ffcc00; font-size:12px; font-weight:bold;")
        else:
            self.status_label.setText("ГОТОВ")
            self.status_label.setStyleSheet("color:#00ff80; font-size:12px; font-weight:bold;")
            try:
                self.input.setFocus()
            except Exception:
                pass

    # ------------------------------------------------------------------ chat logic
    def _send(self) -> None:
        text = self.input.text().strip()
        if not text or self._busy:
            return
        self.input.clear()
        self.add_user(text)
        self._set_busy(True)
        threading.Thread(target=self._process, args=(text,), daemon=True).start()

    def _process(self, text: str) -> None:
        try:
            if self.brain is not None and hasattr(self.brain, "process_command"):
                result = self.brain.process_command(text)
                if isinstance(result, dict):
                    response = result.get("message") or result.get("response") or str(result)
                else:
                    response = str(result)
            else:
                response = "Мозг JARVIS недоступен."
        except Exception as e:
            response = f"Ошибка: {e}"
        self.response_ready.emit(text, response)

    def _on_response(self, _text: str, response: str) -> None:
        if self._busy:
            self._set_busy(False)
        self.add_assistant(response)
        try:
            if self.brain is not None and hasattr(self.brain, "speak") and response:
                self.brain.speak(response)
        except Exception:
            pass

    # voice path (from brain's voice recognizer callback)
    def _emit_voice_message(self, text: str, response: str) -> None:
        try:
            self.voice_message.emit(str(text), str(response or ""))
        except Exception:
            pass

    def _on_voice_message(self, text: str, response: str) -> None:
        self.add_user(text)
        if response:
            self.add_assistant(response)

    # ------------------------------------------------------------------ tray
    def enable_tray(self, app: QApplication) -> bool:
        try:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                return False
            self.tray = QSystemTrayIcon(_app_icon(), self)
            self.tray.setToolTip("JARVIS Ultimate — голосовой режим активен")
            self._tray_menu = QMenu(self)
            menu = self._tray_menu
            act_chat = menu.addAction("Открыть чат")
            act_chat.triggered.connect(self.show_chat)
            act_panel = menu.addAction("Открыть панель")
            act_panel.triggered.connect(self.show_dashboard)
            act_qr = menu.addAction("Подключить телефон (QR)")
            act_qr.triggered.connect(self.show_qr_dialog)
            act_sec = menu.addAction("Безопасность / Устройства")
            act_sec.triggered.connect(self.show_devices_dialog)
            act_set = menu.addAction("Настройки")
            act_set.triggered.connect(self.show_settings_dialog)
            menu.addSeparator()
            self.voice_action = menu.addAction("Слушать микрофон")
            self.voice_action.setCheckable(True)
            self.voice_action.setChecked(True)
            self.voice_action.triggered.connect(self._toggle_voice)
            self.voices_menu = menu.addMenu("Голос")
            self._refresh_voices_menu()
            self.mics_menu = menu.addMenu("Микрофон")
            self._refresh_mics_menu()
            menu.addSeparator()
            act_quit = menu.addAction("Выход")
            act_quit.triggered.connect(self.quit_application)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self._on_tray_activated)
            self.tray.show()
            app.setQuitOnLastWindowClosed(False)
            self._tray_active = True
            return True
        except Exception:
            self._tray_active = False
            return False

    def show_chat(self) -> None:
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ---------------------------------------------------------- Steam Guard
    def _approval_handler(self, device_name: str, code: str, info: str = "") -> bool:
        """Вызывается из потока WebSocket: показать окно подтверждения на ПК и дождаться ответа."""
        req = {
            "device_name": str(device_name or "Устройство"),
            "code": str(code or ""),
            "info": str(info or ""),
            "event": threading.Event(),
            "approved": False,
        }
        try:
            self.device_approval_requested.emit(req)
        except Exception:
            return False
        try:
            req["event"].wait(120.0)
        except Exception:
            pass
        return bool(req["approved"])

    def _on_device_approval_requested(self, req) -> None:
        try:
            self.show_chat()
        except Exception:
            pass
        try:
            if self.brain is not None and getattr(self.brain, "logger", None) is not None:
                self.brain.logger.info(
                    f"🛡 Steam Guard: окно подтверждения {req.get('device_name')} (код {req.get('code')})"
                )
        except Exception:
            pass
        try:
            if self.tray is not None:
                self.tray.showMessage(
                    "JARVIS — Steam Guard",
                    f"Запрос подключения: {req.get('device_name')} · код {req.get('code')}",
                    QSystemTrayIcon.Information,
                    8000,
                )
        except Exception:
            pass
        try:
            QApplication.beep()
        except Exception:
            pass
        approved = False
        try:
            box = QMessageBox(self)
            box.setWindowFlags(box.windowFlags() | Qt.WindowStaysOnTopHint)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle("JARVIS — подтверждение подключения")
            box.setText("Запрос на подключение нового устройства")
            box.setInformativeText(
                f"Устройство: {req.get('device_name')}\n"
                f"Адрес: {req.get('info') or '—'}\n"
                f"Код подтверждения: {req.get('code')}\n\n"
                "Сверьте код с кодом в уведомлении на телефоне.\n"
                "Разрешить этому устройству доступ к JARVIS?"
            )
            btn_yes = box.addButton("Разрешить", QMessageBox.AcceptRole)
            btn_no = box.addButton("Отклонить", QMessageBox.RejectRole)
            box.setDefaultButton(btn_no)
            box.raise_()
            box.activateWindow()
            box.exec_()
            approved = box.clickedButton() is btn_yes
        except Exception:
            approved = False
        try:
            if approved:
                self.add_system(f"Устройство одобрено: {req.get('device_name')} (код {req.get('code')})")
            else:
                self.add_system(f"Подключение отклонено: {req.get('device_name')} (код {req.get('code')})")
        except Exception:
            pass
        req["approved"] = approved
        try:
            req["event"].set()
        except Exception:
            pass

    def show_settings_dialog(self) -> None:
        try:
            if getattr(self, "_settings_dialog", None) is not None:
                try:
                    self._settings_dialog.show()
                    self._settings_dialog.raise_()
                    self._settings_dialog.activateWindow()
                    return
                except Exception:
                    self._settings_dialog = None
            from ui.settings_dialog import SettingsDialog
            self._settings_dialog = SettingsDialog(self.brain, self)
            self._settings_dialog.show()
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
        except Exception as e:
            try:
                self.add_system(f"Не удалось открыть настройки: {e}")
            except Exception:
                pass

    def show_devices_dialog(self) -> None:
        try:
            if getattr(self, "_devices_dialog", None) is not None:
                try:
                    self._devices_dialog.refresh()
                    self._devices_dialog.show()
                    self._devices_dialog.raise_()
                    self._devices_dialog.activateWindow()
                    return
                except Exception:
                    self._devices_dialog = None
            from ui.devices_dialog import DevicesDialog
            self._devices_dialog = DevicesDialog(self.brain, self)
            self._devices_dialog.show()
            self._devices_dialog.raise_()
            self._devices_dialog.activateWindow()
        except Exception as e:
            try:
                self.add_system(f"Не удалось открыть окно безопасности: {e}")
            except Exception:
                pass

    def show_qr_dialog(self) -> None:
        try:
            if getattr(self, "_qr_dialog", None) is not None:
                try:
                    self._qr_dialog.refresh()
                    self._qr_dialog.show()
                    self._qr_dialog.raise_()
                    self._qr_dialog.activateWindow()
                    return
                except Exception:
                    self._qr_dialog = None
            from ui.qr_dialog import QRDialog
            self._qr_dialog = QRDialog(self.brain, self)
            self._qr_dialog.show()
            self._qr_dialog.raise_()
            self._qr_dialog.activateWindow()
        except Exception as e:
            try:
                self.add_system(f"Не удалось открыть QR-код: {e}")
            except Exception:
                pass

    def show_dashboard(self) -> None:
        try:
            if self.dashboard is None:
                from ui.main_window import MainWindow
                self.dashboard = MainWindow(self.brain)
                self.dashboard._hide_on_close = True
            self.dashboard.show()
            self.dashboard.raise_()
            self.dashboard.activateWindow()
        except Exception:
            pass

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_chat()

    def _refresh_voices_menu(self) -> None:
        try:
            self.voices_menu.clear()
        except Exception:
            return
        self._voice_group = None
        speaker = getattr(self.brain, "voice_speaker", None)
        if speaker is None or not hasattr(speaker, "available_voices"):
            self.voices_menu.addAction("(голоса недоступны)")
            return
        try:
            from PyQt5.QtWidgets import QAction, QActionGroup
            group = QActionGroup(self)
            group.setExclusive(True)
            if hasattr(speaker, "voice_options"):
                cur_id = speaker.current_voice_id() if hasattr(speaker, "current_voice_id") else ""
                for opt in speaker.voice_options():
                    act = QAction(opt.get("label", opt.get("id", "?")), self)
                    act.setCheckable(True)
                    act.setChecked(opt.get("id") == cur_id)
                    group.addAction(act)
                    act.triggered.connect(lambda _checked=False, _id=opt.get("id"): self._select_voice(_id))
                    self.voices_menu.addAction(act)
            else:
                cur = speaker.current_voice_name() if hasattr(speaker, "current_voice_name") else ""
                for f in speaker.available_voices():
                    act = QAction(f.name, self)
                    act.setCheckable(True)
                    act.setChecked(f.name == cur)
                    group.addAction(act)
                    act.triggered.connect(lambda _checked=False, _n=f.name: self._select_voice(_n))
                    self.voices_menu.addAction(act)
            self._voice_group = group
        except Exception:
            pass

    def _refresh_mics_menu(self) -> None:
        try:
            self.mics_menu.clear()
        except Exception:
            return
        self._mic_group = None
        vr = getattr(self.brain, "voice_recognizer", None)
        if vr is None or not hasattr(vr, "list_microphones"):
            self.mics_menu.addAction("(микрофон недоступен)")
            return
        try:
            from PyQt5.QtWidgets import QAction, QActionGroup
            group = QActionGroup(self)
            group.setExclusive(True)
            cur_idx = None
            try:
                mic = getattr(vr, "microphone", None)
                cur_idx = getattr(mic, "device_index", None) if mic is not None else None
            except Exception:
                pass
            act_default = QAction("По умолчанию", self)
            act_default.setCheckable(True)
            act_default.setChecked(cur_idx is None)
            group.addAction(act_default)
            act_default.triggered.connect(lambda: self._select_microphone(None))
            self.mics_menu.addAction(act_default)
            seen = set()
            for idx, name in vr.list_microphones():
                label = f"{idx}: {name}"
                if label in seen:
                    continue
                seen.add(label)
                act = QAction(label, self)
                act.setCheckable(True)
                act.setChecked(cur_idx == idx)
                group.addAction(act)
                act.triggered.connect(lambda _checked=False, _i=idx: self._select_microphone(_i))
                self.mics_menu.addAction(act)
            self._mic_group = group
        except Exception:
            pass

    def _select_microphone(self, idx) -> None:
        vr = getattr(self.brain, "voice_recognizer", None)
        if vr is None or not hasattr(vr, "set_microphone"):
            return
        res = vr.set_microphone(idx)
        if isinstance(res, dict) and res.get("status") == "ok":
            self._refresh_mics_menu()
            try:
                mic_name = "по умолчанию"
                if idx is not None:
                    mic_name = str(idx)
                    if hasattr(vr, "list_microphones"):
                        for i, n in vr.list_microphones():
                            if i == idx:
                                mic_name = f"{idx}: {n}"
                                break
                self.add_system(f"Микрофон переключён: {mic_name}")
            except Exception:
                pass
        else:
            try:
                self.add_system(f"Не удалось переключить микрофон: {res}")
            except Exception:
                pass

    def _select_voice(self, name: str) -> None:
        speaker = getattr(self.brain, "voice_speaker", None)
        if speaker is None or not hasattr(speaker, "set_voice"):
            return
        res = speaker.set_voice(name)
        if isinstance(res, dict) and res.get("status") == "ok":
            self._refresh_voices_menu()
            try:
                speaker.speak("Слушаю, Сэр.")
            except Exception:
                pass
        else:
            try:
                self.add_system(f"Не удалось переключить голос: {res}")
            except Exception:
                pass

    def _toggle_voice(self, checked: bool) -> None:
        try:
            vr = getattr(self.brain, "voice_recognizer", None)
            if vr is None:
                return
            if checked:
                vr.start_listening()
            else:
                vr.stop_listening()
        except Exception:
            pass

    def closeEvent(self, event) -> None:
        if self._tray_active and not self._allow_close:
            event.ignore()
            self.hide()
            try:
                from core.paths import log_stage
                log_stage("chat window hidden to tray; voice mode continues")
            except Exception:
                pass
            if not self._tray_notified and self.tray is not None:
                self._tray_notified = True
                try:
                    self.tray.showMessage(
                        "JARVIS",
                        "Работаю в фоновом голосовом режиме. "
                        "Двойной клик по иконке в трее — открыть чат.",
                        QSystemTrayIcon.Information,
                        4000,
                    )
                except Exception:
                    pass
            return
        event.accept()

    def quit_application(self) -> None:
        self._allow_close = True
        try:
            if getattr(self, "_global_hotkey", None):
                from ui.global_hotkey import unregister_push_to_talk
                unregister_push_to_talk(self._global_hotkey)
                self._global_hotkey = None
        except Exception:
            pass
        try:
            if self.brain is not None and hasattr(self.brain, "stop"):
                self.brain.stop()
        except Exception:
            pass
        try:
            if self.tray is not None:
                self.tray.hide()
        except Exception:
            pass
        try:
            app = QApplication.instance()
            if app is not None:
                app.quit()
        except Exception:
            pass
