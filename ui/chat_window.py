"""
JARVIS Chat Window — футуристический HUD-интерфейс с живой голограммой.

Окно без стандартной рамки в стиле sci-fi HUD: анимированная голограмма
J.A.R.V.I.S., телеметрия, быстрые команды и чат. При закрытии окно
сворачивается в трей, голосовой режим продолжает работать.
"""

import html
import math
import os
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt, QTimer, QPoint, QPointF, QRectF, pyqtSignal
from PyQt5.QtGui import (
    QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient,
)
from PyQt5.QtWidgets import (
    QApplication, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMenu, QPushButton, QScrollArea, QSizeGrip, QSystemTrayIcon, QVBoxLayout,
    QWidget,
)

from ui.jarvis_hologram import JarvisHologramWidget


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


class _DragBar(QWidget):
    """Верхняя панель с перетаскиванием безрамочного окна."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self._window = window
        self._drag_offset = None
        self.setCursor(Qt.OpenHandCursor)
        self.setFixedHeight(48)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPos() - self._window.frameGeometry().topLeft()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            if self._window.isMaximized():
                self._window.showNormal()
            self._window.move(event.globalPos() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        self.setCursor(Qt.OpenHandCursor)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._window.isMaximized():
                self._window.showNormal()
            else:
                self._window.showMaximized()
            event.accept()



class ChatStream(QScrollArea):
    """Прокручиваемая лента сообщений с современными стеклянными пузырями."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("chatView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        container = QWidget()
        container.setObjectName("chatContainer")
        self._layout = QVBoxLayout(container)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(8)
        self._layout.addStretch(1)
        self.setWidget(container)

    def _insert(self, widget):
        self._layout.insertWidget(self._layout.count() - 1, widget)
        QTimer.singleShot(0, self._scroll_to_bottom)

    def _scroll_to_bottom(self):
        try:
            sb = self.verticalScrollBar()
            sb.setValue(sb.maximum())
        except Exception:
            pass

    def add_bubble(self, sender: str, text: str, user: bool = False):
        safe = html.escape(str(text)).replace("\n", "<br>")
        bubble = QLabel()
        bubble.setTextFormat(Qt.RichText)
        bubble.setWordWrap(True)
        bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bubble.setMaximumWidth(620)
        if user:
            label = "ВЫ"
            color = "#8de6ff"
            html_text = (
                f'<span style="color:{color}; font-size:9pt; font-weight:700; letter-spacing:1px;">'
                f'{label} · {html.escape(str(sender))}</span><br>'
                f'<span style="color:#f0fbff; font-size:10pt;">{safe}</span>'
            )
            bubble.setStyleSheet(
                "QLabel { background-color: rgba(10, 48, 74, 225);"
                " border: 1px solid rgba(54, 232, 255, 95); border-radius: 16px;"
                " padding: 10px 14px; }"
            )
        else:
            html_text = (
                f'<span style="color:#62f1ff; font-size:9pt; font-weight:700; letter-spacing:1px;">'
                f'J.A.R.V.I.S.</span><br>'
                f'<span style="color:#f0fbff; font-size:10pt;">{safe}</span>'
            )
            bubble.setStyleSheet(
                "QLabel { background-color: rgba(7, 23, 38, 230);"
                " border: 1px solid rgba(72, 190, 230, 75); border-radius: 16px;"
                " padding: 10px 14px; }"
            )
        bubble.setText(html_text)
        row_widget = QWidget()
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        if user:
            row.addStretch(1)
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch(1)
        self._insert(row_widget)

    def add_system(self, text: str):
        safe = html.escape(str(text)).replace("\n", "<br>")
        label = QLabel()
        label.setTextFormat(Qt.RichText)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet(
            "QLabel { color: #6596ad; font-size: 9pt; padding: 4px 8px; background: transparent; }"
        )
        label.setText(
            f'<span style="color:#6596ad; font-size:9pt; letter-spacing:1px;">{safe}</span>'
        )
        self._insert(label)

class HoloWaveWidget(QWidget):
    """Компактная голографическая волна голосовой активности."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(34)
        self._phase = 0.0
        self._active = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def set_active(self, active: bool):
        self._active = bool(active)
        self.update()

    def _tick(self):
        self._phase += 0.22
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cy = h / 2.0
        bars = 42
        gap = 3.0
        bar_w = max(1.5, (w - gap * (bars - 1)) / bars)
        for i in range(bars):
            t = i / max(1, bars - 1)
            env = math.sin(math.pi * t)
            if self._active:
                amp = 0.25 + 0.75 * abs(math.sin(self._phase + i * 0.42))
                height = max(3.0, (h - 6) * env * amp)
                color = QColor(90, 240, 255, 220)
            else:
                height = 3.0 + (h - 10) * 0.10 * env
                color = QColor(80, 160, 200, 90)
            x = i * (bar_w + gap)
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(x, cy - height / 2.0, bar_w, height), 1.5, 1.5)
        painter.end()


class ChatWindow(QWidget):
    """Футуристическое окно чата J.A.R.V.I.S. с динамической голограммой."""

    response_ready = pyqtSignal(str, str)   # user_text, response
    voice_message = pyqtSignal(str, str)    # recognized text, response
    device_approval_requested = pyqtSignal(object)
    status_message = pyqtSignal(str)
    ptt_requested = pyqtSignal()

    def __init__(self, brain=None):
        super().__init__()
        self.brain = brain
        self._tray_active = False
        self._allow_close = False
        self._busy = False
        self._tray_notified = False
        self._last_net = 0
        self._last_net_time = 0.0
        self.tray = None
        self.dashboard = None

        self.setWindowTitle("J.A.R.V.I.S. — Neural Interface")
        self.setWindowIcon(_app_icon())
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(1160, 760)
        self.setMinimumSize(960, 680)

        self.setStyleSheet(self._stylesheet())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(0)

        surface = QWidget()
        surface.setObjectName("surface")
        outer.addWidget(surface)
        root = QVBoxLayout(surface)
        root.setContentsMargins(18, 12, 18, 12)
        root.setSpacing(10)

        # ---------------- Верхняя панель ----------------
        header = _DragBar(self)
        hrow = QHBoxLayout(header)
        hrow.setContentsMargins(4, 0, 0, 0)
        hrow.setSpacing(10)

        brand = QLabel("◈")
        brand.setObjectName("brandMark")
        brand.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hrow.addWidget(brand)

        title_box = QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(0)
        title = QLabel("J.A.R.V.I.S.")
        title.setObjectName("brandTitle")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        subtitle = QLabel("JUST A RATHER VERY INTELLIGENT SYSTEM")
        subtitle.setObjectName("brandSub")
        subtitle.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        hrow.addLayout(title_box)
        hrow.addStretch(1)

        self.status_label = QLabel("ОНЛАЙН")
        self.status_label.setObjectName("statusPill")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hrow.addWidget(self.status_label)

        self.clock_label = QLabel("--:--:--")
        self.clock_label.setObjectName("clockLabel")
        self.clock_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hrow.addWidget(self.clock_label)

        self.settings_btn = QPushButton("НАСТРОЙКИ")
        self.settings_btn.setObjectName("headerBtn")
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.clicked.connect(self.show_settings_dialog)
        hrow.addWidget(self.settings_btn)

        self.qr_btn = QPushButton("ТЕЛЕФОН")
        self.qr_btn.setObjectName("headerBtn")
        self.qr_btn.setCursor(Qt.PointingHandCursor)
        self.qr_btn.clicked.connect(self.show_qr_dialog)
        hrow.addWidget(self.qr_btn)

        self.min_btn = QPushButton("—")
        self.min_btn.setObjectName("winBtn")
        self.min_btn.setToolTip("Свернуть")
        self.min_btn.setCursor(Qt.PointingHandCursor)
        self.min_btn.clicked.connect(self.showMinimized)
        hrow.addWidget(self.min_btn)

        self.close_top_btn = QPushButton("×")
        self.close_top_btn.setObjectName("winCloseBtn")
        self.close_top_btn.setToolTip("Скрыть в трей")
        self.close_top_btn.setCursor(Qt.PointingHandCursor)
        self.close_top_btn.clicked.connect(self.close)
        hrow.addWidget(self.close_top_btn)
        root.addWidget(header)

        # ---------------- Основная область ----------------
        body = QHBoxLayout()
        body.setSpacing(16)
        root.addLayout(body, stretch=1)

        # Левая колонка: голограмма и телеметрия
        left = QVBoxLayout()
        left.setSpacing(6)

        self.hologram = JarvisHologramWidget(size=318, show_status=False)
        left.addWidget(self.hologram, alignment=Qt.AlignCenter)

        self.holo_status = QLabel("ОНЛАЙН")
        self.holo_status.setObjectName("holoStatus")
        self.holo_status.setAlignment(Qt.AlignCenter)
        left.addWidget(self.holo_status)

        holo_sub = QLabel("НЕЙРО-ИНТЕРФЕЙС АКТИВЕН")
        holo_sub.setObjectName("holoSub")
        holo_sub.setAlignment(Qt.AlignCenter)
        left.addWidget(holo_sub)

        self.wave = HoloWaveWidget()
        left.addWidget(self.wave)

        # Телеметрия
        telemetry = QFrame()
        telemetry.setObjectName("glassPanel")
        tgrid = QGridLayout(telemetry)
        tgrid.setContentsMargins(12, 8, 12, 8)
        tgrid.setHorizontalSpacing(10)
        tgrid.setVerticalSpacing(2)
        self.cpu_label = self._metric_cell(tgrid, 0, 0, "CPU", "—")
        self.ram_label = self._metric_cell(tgrid, 0, 1, "RAM", "—")
        self.net_label = self._metric_cell(tgrid, 0, 2, "NET", "—")
        left.addWidget(telemetry)

        # Быстрые команды
        quick_title = QLabel("БЫСТРЫЕ КОМАНДЫ")
        quick_title.setObjectName("sectionCaption")
        left.addWidget(quick_title)
        qgrid = QGridLayout()
        qgrid.setContentsMargins(0, 0, 0, 0)
        qgrid.setHorizontalSpacing(8)
        qgrid.setVerticalSpacing(8)
        quick = (
            ("СТАТУС", "статус системы"),
            ("ОБНОВИСЬ", "обновись"),
            ("БРАУЗЕР", "запусти браузер"),
            ("ВРЕМЯ", "который час"),
        )
        for i, (label, cmd) in enumerate(quick):
            btn = QPushButton(label)
            btn.setObjectName("chipBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, _c=cmd: self._quick_send(_c))
            qgrid.addWidget(btn, i // 2, i % 2)
        left.addLayout(qgrid)
        left.addStretch(1)

        left_wrap = QWidget()
        left_wrap.setLayout(left)
        left_wrap.setFixedWidth(350)
        body.addWidget(left_wrap)

        # Правая колонка: чат и ввод
        right = QVBoxLayout()
        right.setSpacing(8)

        chat_head = QHBoxLayout()
        chat_title = QLabel("ДИАЛОГ")
        chat_title.setObjectName("sectionTitle")
        chat_head.addWidget(chat_title)
        chat_badge = QLabel("ЗАЩИЩЁННЫЙ КАНАЛ")
        chat_badge.setObjectName("miniBadge")
        chat_head.addWidget(chat_badge)
        chat_head.addStretch(1)
        right.addLayout(chat_head)

        self.chat = ChatStream()
        right.addWidget(self.chat, stretch=1)

        input_panel = QFrame()
        input_panel.setObjectName("inputPanel")
        row = QHBoxLayout(input_panel)
        row.setContentsMargins(10, 7, 7, 7)
        row.setSpacing(8)

        prompt = QLabel(">")
        prompt.setObjectName("promptMark")
        row.addWidget(prompt)

        self.input = QLineEdit()
        self.input.setObjectName("chatInput")
        self.input.setPlaceholderText("Скажите или напишите J.A.R.V.I.S…")
        self.input.returnPressed.connect(self._send)
        row.addWidget(self.input, stretch=1)

        self.ptt_btn = QPushButton("МИК")
        self.ptt_btn.setObjectName("micBtn")
        self.ptt_btn.setCursor(Qt.PointingHandCursor)
        self.ptt_btn.setToolTip("Включить/выключить микрофон (Ctrl+Alt+J)")
        self.ptt_btn.clicked.connect(self._toggle_mic_hotkey)
        row.addWidget(self.ptt_btn)

        self.send_btn = QPushButton("ОТПРАВИТЬ")
        self.send_btn.setObjectName("sendBtn")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.clicked.connect(self._send)
        row.addWidget(self.send_btn)
        right.addWidget(input_panel)

        footer = QHBoxLayout()
        hint = QLabel("Окно можно скрыть в трей — J.A.R.V.I.S. продолжит слушать.  Ctrl+Alt+J — микрофон.")
        hint.setObjectName("footerHint")
        footer.addWidget(hint)
        footer.addStretch(1)
        grip = QSizeGrip(self)
        grip.setFixedSize(18, 18)
        footer.addWidget(grip)
        right.addLayout(footer)

        body.addLayout(right, stretch=1)

        # ---------------- Сигналы и таймеры ----------------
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

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self._metrics_timer = QTimer(self)
        self._metrics_timer.timeout.connect(self._update_metrics)
        self._metrics_timer.start(1200)

        self.add_system(
            "Нейро-интерфейс активирован. Пишите сюда или говорите голосом "
            "(«Джарвис», push-to-talk Ctrl+Alt+J)."
        )
        try:
            if brain is not None and not bool(brain.config.get("ui.onboarding_done", False)):
                QTimer.singleShot(1200, self._start_onboarding)
        except Exception:
            pass

    @staticmethod
    def _stylesheet() -> str:
        return """
            QWidget { color: #e6f5ff; background: transparent; font-family: 'Segoe UI', 'Arial'; }
            QLabel#brandMark { color: #5ff2ff; font-size: 26px; font-weight: 700; }
            QLabel#brandTitle {
                color: #f2fcff; font-size: 18px; font-weight: 800; letter-spacing: 4px;
            }
            QLabel#brandSub { color: #5f93ad; font-size: 9px; letter-spacing: 2px; }
            QLabel#clockLabel {
                color: #9defff; font-size: 14px; font-weight: 700; letter-spacing: 1px;
                padding: 4px 8px;
            }
            QLabel#statusPill {
                color: #88fff0; font-size: 10px; font-weight: 800; letter-spacing: 1px;
                background-color: rgba(12, 68, 80, 130);
                border: 1px solid rgba(80, 240, 255, 110);
                border-radius: 11px; padding: 5px 12px;
            }
            QPushButton#headerBtn {
                color: #a9d9ee; background-color: rgba(10, 34, 52, 130);
                border: 1px solid rgba(70, 180, 220, 70); border-radius: 8px;
                padding: 6px 11px; font-size: 10px; font-weight: 700; letter-spacing: 1px;
            }
            QPushButton#headerBtn:hover {
                color: #ffffff; background-color: rgba(18, 88, 118, 170);
                border-color: rgba(100, 240, 255, 190);
            }
            QPushButton#winBtn, QPushButton#winCloseBtn {
                color: #9bd6ec; background-color: rgba(8, 26, 40, 120);
                border: 1px solid rgba(70, 160, 200, 60); border-radius: 8px;
                min-width: 30px; max-width: 30px; min-height: 28px; font-size: 15px; font-weight: 700;
            }
            QPushButton#winBtn:hover { background-color: rgba(20, 90, 120, 170); color: #ffffff; }
            QPushButton#winCloseBtn:hover { background-color: rgba(160, 38, 54, 190); border-color: #ff7088; color: #ffffff; }
            QLabel#holoStatus {
                color: #8ff8ff; font-size: 15px; font-weight: 800; letter-spacing: 4px;
            }
            QLabel#holoSub { color: #5d91aa; font-size: 9px; letter-spacing: 2px; }
            QLabel#sectionTitle {
                color: #c9f6ff; font-size: 12px; font-weight: 800; letter-spacing: 2px;
            }
            QLabel#sectionCaption {
                color: #5f93ad; font-size: 9px; font-weight: 700; letter-spacing: 2px;
                margin-top: 2px;
            }
            QLabel#miniBadge {
                color: #67d9ee; font-size: 8px; font-weight: 700; letter-spacing: 1px;
                border: 1px solid rgba(80, 200, 230, 70); border-radius: 8px;
                padding: 2px 7px; margin-left: 8px;
            }
            QLabel#footerHint { color: #4f7890; font-size: 10px; }
            QFrame#glassPanel {
                background-color: rgba(7, 23, 37, 170);
                border: 1px solid rgba(70, 180, 220, 55);
                border-radius: 12px;
            }
            QFrame#inputPanel {
                background-color: rgba(6, 20, 33, 220);
                border: 1px solid rgba(80, 220, 250, 115);
                border-radius: 14px;
            }
            QScrollArea#chatView {
                background-color: rgba(4, 14, 24, 175);
                border: 1px solid rgba(70, 180, 220, 65);
                border-radius: 16px;
            }
            QWidget#chatContainer { background: transparent; }
            QScrollBar:vertical { background: transparent; width: 8px; margin: 3px; }
            QScrollBar::handle:vertical {
                background: rgba(80, 200, 235, 120); border-radius: 4px; min-height: 26px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QLineEdit#chatInput {
                background: transparent; border: none; color: #f2fcff;
                font-size: 14px; padding: 4px 2px;
            }
            QLabel#promptMark { color: #5ff2ff; font-size: 16px; font-weight: 800; }
            QPushButton#sendBtn {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #28e8ff, stop:1 #168fd8);
                color: #021019; border: none; border-radius: 10px;
                padding: 9px 16px; font-size: 11px; font-weight: 800; letter-spacing: 1px;
            }
            QPushButton#sendBtn:hover { background-color: #62f4ff; }
            QPushButton#sendBtn:disabled { background-color: #183a4d; color: #6b8fa2; }
            QPushButton#micBtn {
                color: #9ceeff; background-color: rgba(12, 42, 62, 190);
                border: 1px solid rgba(80, 200, 235, 100); border-radius: 10px;
                padding: 9px 11px; font-size: 10px; font-weight: 800; letter-spacing: 1px;
            }
            QPushButton#micBtn:hover { background-color: rgba(20, 90, 120, 210); color: #ffffff; }
            QPushButton#micBtn[active="true"] {
                background-color: rgba(16, 110, 100, 220); border-color: #6effd8; color: #ffffff;
            }
            QPushButton#chipBtn {
                color: #9fd9ee; background-color: rgba(9, 29, 46, 170);
                border: 1px solid rgba(70, 170, 210, 75); border-radius: 10px;
                padding: 8px 6px; font-size: 10px; font-weight: 700; letter-spacing: 1px;
            }
            QPushButton#chipBtn:hover {
                color: #ffffff; background-color: rgba(18, 82, 108, 190);
                border-color: #55e6ff;
            }
            QMenu {
                background-color: #08131f; color: #dff6ff;
                border: 1px solid rgba(80, 200, 235, 120); padding: 4px;
            }
            QMenu::item { padding: 6px 18px; border-radius: 4px; }
            QMenu::item:selected { background-color: rgba(20, 100, 130, 200); }
        """

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        path = QPainterPath()
        path.addRoundedRect(r, 20, 20)
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        grad.setColorAt(0.0, QColor(3, 9, 16, 252))
        grad.setColorAt(0.45, QColor(6, 18, 30, 252))
        grad.setColorAt(1.0, QColor(3, 10, 18, 252))
        painter.fillPath(path, grad)

        painter.save()
        painter.setClipPath(path)
        # Тонкая техно-сетка
        painter.setPen(QPen(QColor(64, 160, 200, 16), 0.8))
        step = 34
        for x in range(int(r.left()), int(r.right()) + step, step):
            painter.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        for y in range(int(r.top()), int(r.bottom()) + step, step):
            painter.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        # Мягкое свечение под голограммой
        glow = QRadialGradient(QPointF(r.left() + 175, r.center().y() - 20), 280)
        glow.setColorAt(0.0, QColor(0, 190, 240, 34))
        glow.setColorAt(0.55, QColor(0, 130, 190, 12))
        glow.setColorAt(1.0, QColor(0, 80, 140, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(glow)
        painter.drawRect(r)
        painter.restore()

        border = QPen(QColor(70, 215, 250, 105), 1.2)
        painter.setPen(border)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        # Верхний световой акцент
        top_grad = QLinearGradient(r.left(), r.top(), r.right(), r.top())
        top_grad.setColorAt(0.0, QColor(80, 240, 255, 0))
        top_grad.setColorAt(0.35, QColor(80, 240, 255, 120))
        top_grad.setColorAt(0.65, QColor(80, 240, 255, 60))
        top_grad.setColorAt(1.0, QColor(80, 240, 255, 0))
        painter.setPen(QPen(QBrush(top_grad), 1.4))
        painter.drawLine(QPointF(r.left() + 24, r.top() + 1), QPointF(r.right() - 24, r.top() + 1))
        painter.end()

    def _metric_cell(self, grid: QGridLayout, row: int, col: int, title: str, value: str) -> QLabel:
        box = QVBoxLayout()
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        cap = QLabel(title)
        cap.setStyleSheet("color:#5f93ad; font-size:9px; font-weight:700; letter-spacing:1px;")
        val = QLabel(value)
        val.setStyleSheet("color:#a9f4ff; font-size:13px; font-weight:800;")
        box.addWidget(cap)
        box.addWidget(val)
        holder = QWidget()
        holder.setLayout(box)
        grid.addWidget(holder, row, col)
        return val

    def _update_clock(self):
        self.clock_label.setText(time.strftime("%H:%M:%S"))

    def _update_metrics(self):
        try:
            import psutil
        except Exception:
            return
        try:
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().percent
            self.cpu_label.setText(f"{cpu:.0f}%")
            self.ram_label.setText(f"{ram:.0f}%")
            self.cpu_label.setStyleSheet(
                f"color:{'#7dffcf' if cpu < 70 else '#ffc857' if cpu < 90 else '#ff6b7d'};"
                " font-size:13px; font-weight:800;"
            )
            self.ram_label.setStyleSheet(
                f"color:{'#7dffcf' if ram < 80 else '#ffc857' if ram < 95 else '#ff6b7d'};"
                " font-size:13px; font-weight:800;"
            )
            counters = psutil.net_io_counters()
            total = counters.bytes_sent + counters.bytes_recv
            now = time.time()
            if self._last_net_time > 0:
                speed = (total - self._last_net) / (now - self._last_net_time) / (1024 * 1024)
                self.net_label.setText(f"{max(0.0, speed):.1f} MB/s")
            self._last_net = total
            self._last_net_time = now
        except Exception:
            pass

    def _quick_send(self, text: str):
        if self._busy:
            return
        self.input.setText(text)
        self._send()

    # ------------------------------------------------------------------ hotkeys / status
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

    def _set_mic_active_ui(self, active: bool):
        try:
            self.ptt_btn.setProperty("active", "true" if active else "false")
            self.ptt_btn.style().unpolish(self.ptt_btn)
            self.ptt_btn.style().polish(self.ptt_btn)
        except Exception:
            pass
        try:
            self.hologram.set_mode("listening" if active else "idle")
            if active:
                self.holo_status.setText("СЛУШАЮ")
                self.hologram.set_status("СЛУШАЮ")
                self.wave.set_active(True)
            elif not self._busy:
                self.holo_status.setText("ОНЛАЙН")
                self.hologram.set_status("ОНЛАЙН")
                self.wave.set_active(False)
        except Exception:
            pass

    def _toggle_mic_hotkey(self):
        vr = getattr(self.brain, "voice_recognizer", None)
        if vr is None:
            return
        try:
            if getattr(vr, "is_listening", False):
                vr.stop_listening()
                self.add_system("Микрофон выключен (Ctrl+Alt+J).")
                self._set_mic_active_ui(False)
            else:
                vr.start_listening()
                self.add_system("Слушаю (Ctrl+Alt+J).")
                self._set_mic_active_ui(True)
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

    # ------------------------------------------------------------------ chat rendering
    def _add_bubble(self, sender: str, text: str, user: bool = False) -> None:
        self.chat.add_bubble(sender, text, user=user)

    def add_user(self, text: str) -> None:
        self._add_bubble("", text, user=True)

    def add_assistant(self, text: str) -> None:
        self._add_bubble("", text, user=False)

    def add_system(self, text: str) -> None:
        self.chat.add_system(text)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.send_btn.setEnabled(not busy)
        self.input.setEnabled(not busy)
        try:
            self.hologram.set_mode("thinking" if busy else "idle")
        except Exception:
            pass
        if busy:
            self.status_label.setText("АНАЛИЗ")
            self.status_label.setStyleSheet(
                "color:#ffd27a; font-size:10px; font-weight:800; letter-spacing:1px;"
                " background-color:rgba(84,56,12,150); border:1px solid rgba(255,190,80,130);"
                " border-radius:11px; padding:5px 12px;"
            )
            self.holo_status.setText("АНАЛИЗ")
            self.hologram.set_status("АНАЛИЗ")
            self.wave.set_active(True)
        else:
            self.status_label.setText("ОНЛАЙН")
            self.status_label.setStyleSheet(
                "color:#88fff0; font-size:10px; font-weight:800; letter-spacing:1px;"
                " background-color:rgba(12,68,80,130); border:1px solid rgba(80,240,255,110);"
                " border-radius:11px; padding:5px 12px;"
            )
            self.holo_status.setText("ОНЛАЙН")
            self.hologram.set_status("ОНЛАЙН")
            self.wave.set_active(False)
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
            self.hologram.pulse_response()
            self.hologram.set_mode("speaking")
            self.holo_status.setText("ОТВЕТ")
            self.wave.set_active(True)
            QTimer.singleShot(2400, self._reset_holo_after_reply)
        except Exception:
            pass
        try:
            if self.brain is not None and hasattr(self.brain, "speak") and response:
                self.brain.speak(response)
        except Exception:
            pass

    def _reset_holo_after_reply(self):
        if self._busy:
            return
        try:
            vr = getattr(self.brain, "voice_recognizer", None)
            listening = bool(vr is not None and getattr(vr, "is_listening", False))
            if listening:
                self._set_mic_active_ui(True)
            else:
                self.hologram.set_mode("idle")
                self.hologram.set_status("ОНЛАЙН")
                self.holo_status.setText("ОНЛАЙН")
                self.wave.set_active(False)
        except Exception:
            pass

    def _emit_voice_message(self, text: str, response: str) -> None:
        try:
            self.voice_message.emit(str(text), str(response or ""))
        except Exception:
            pass

    def _on_voice_message(self, text: str, response: str) -> None:
        self.add_user(text)
        if response:
            self.add_assistant(response)
        try:
            self.hologram.pulse_response(0.8)
        except Exception:
            pass

    # ------------------------------------------------------------------ tray
    def enable_tray(self, app: QApplication) -> bool:
        try:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                return False
            self.tray = QSystemTrayIcon(_app_icon(), self)
            self.tray.setToolTip("J.A.R.V.I.S. — голосовой режим активен")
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
            QApplication.beep()
        except Exception:
            pass
        approved = False
        try:
            approved = self._ask_device_approval(req)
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

    def _ask_device_approval(self, req) -> bool:
        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        dlg.setAttribute(Qt.WA_TranslucentBackground, True)
        dlg.setModal(True)
        dlg.setFixedWidth(430)
        wrapper = QVBoxLayout(dlg)
        wrapper.setContentsMargins(14, 14, 14, 14)
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color:#07131f; border:1px solid #38d9ff; border-radius:16px; }"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)
        cap = QLabel("STEAM GUARD · ПОДТВЕРЖДЕНИЕ ВХОДА")
        cap.setStyleSheet("color:#5ff2ff; font-size:11px; font-weight:800; letter-spacing:1px; border:none;")
        lay.addWidget(cap)
        title = QLabel("Новое устройство запрашивает доступ")
        title.setStyleSheet("color:#f0fbff; font-size:17px; font-weight:800; border:none;")
        title.setWordWrap(True)
        lay.addWidget(title)
        info = QLabel(
            f"Устройство: {req.get('device_name')}\n"
            f"Адрес: {req.get('info') or '—'}"
        )
        info.setStyleSheet("color:#9dc6d9; font-size:12px; border:none;")
        info.setWordWrap(True)
        lay.addWidget(info)
        code = QLabel(str(req.get("code") or ""))
        code.setAlignment(Qt.AlignCenter)
        code.setStyleSheet(
            "color:#ffffff; font-size:34px; font-weight:800; letter-spacing:9px;"
            " background-color:#0a2638; border:1px solid #2bc9ee; border-radius:12px; padding:12px;"
        )
        lay.addWidget(code)
        hint = QLabel("Сверьте код с телефоном и разрешите подключение.")
        hint.setStyleSheet("color:#6f9bb0; font-size:11px; border:none;")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        row = QHBoxLayout()
        deny = QPushButton("ОТКЛОНИТЬ")
        deny.setStyleSheet(
            "QPushButton { background-color:rgba(70,20,30,180); color:#ff9aab;"
            " border:1px solid rgba(255,110,135,150); border-radius:9px; padding:9px 16px;"
            " font-weight:700; } QPushButton:hover { background-color:rgba(130,35,50,220); color:#fff; }"
        )
        allow = QPushButton("РАЗРЕШИТЬ")
        allow.setStyleSheet(
            "QPushButton { background-color:#25d8f2; color:#021019; border:none;"
            " border-radius:9px; padding:9px 16px; font-weight:800; }"
            " QPushButton:hover { background-color:#6ef4ff; }"
        )
        row.addStretch(1)
        row.addWidget(deny)
        row.addWidget(allow)
        lay.addLayout(row)
        wrapper.addWidget(card)
        deny.clicked.connect(dlg.reject)
        allow.clicked.connect(dlg.accept)
        dlg.setStyleSheet("QDialog { background: transparent; }")
        return dlg.exec_() == QDialog.Accepted

    # ------------------------------------------------------------------ dialogs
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

    # ------------------------------------------------------------------ tray voice/mic menus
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
                self._set_mic_active_ui(True)
            else:
                vr.stop_listening()
                self._set_mic_active_ui(False)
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
                        "J.A.R.V.I.S.",
                        "Работаю в фоновом голосовом режиме. Двойной клик по иконке — открыть интерфейс.",
                        QSystemTrayIcon.Information,
                        3500,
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
