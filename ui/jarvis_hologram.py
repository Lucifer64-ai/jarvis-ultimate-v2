"""
JARVIS Hologram Widget — голографический интерфейс Джарвиса.

Рисует круглую голограмму в стиле J.A.R.V.I.S. (не дуговой реактор Железного
человека): сегментированные внешние кольца, шкала делений, яркая внутренняя
полоса-дуга, технические кольца, оранжевая акцентная дуга и надпись
«J.A.R.V.I.S.» в центре, как на референсе.

Виджет переиспользуется в `hud/jarvis_hud.py`, `hud/holographic_ui.py` и
`ui/main_window.py`.
"""

import math

from PyQt5.QtCore import Qt, QPointF, QRectF, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt5.QtWidgets import QWidget


class JarvisHologramWidget(QWidget):
    """Круглая голограмма J.A.R.V.I.S. с анимацией."""

    status_changed = pyqtSignal(str)

    # Палитра по референсу (светло-голубой/циан + оранжевый акцент)
    CYAN = QColor(163, 236, 248)
    CYAN_BRIGHT = QColor(226, 252, 255)
    CYAN_MID = QColor(96, 185, 214)
    CYAN_DIM = QColor(61, 132, 160)
    CYAN_DARK = QColor(26, 74, 98)
    ORANGE = QColor(255, 170, 40)
    TEXT = QColor(228, 247, 255)
    BG = QColor(6, 17, 31)

    def __init__(self, parent=None, size: int = 260, show_status: bool = True):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self._status = "IDLE"
        self._voice_active = False
        self._show_status = show_status
        self._rotation = 0.0
        self._pulse = 0.0
        self._voice_phase = 0.0
        self._voice_level = 0.0
        self._compact = size < 200

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(40)

    # ---------- публичный API (совместим с прежним ArcReactorWidget) ----------
    def set_status(self, status: str):
        if status != self._status:
            self._status = status
            self.status_changed.emit(status)
            self.update()

    def set_voice_active(self, active: bool):
        if active != self._voice_active:
            self._voice_active = active
            self.update()

    def set_voice_level(self, level: float):
        self._voice_level = max(0.0, min(1.0, float(level)))
        self.update()

    def _animate(self):
        self._rotation = (self._rotation + 0.9) % 360.0
        self._pulse += 0.12
        if self._voice_active:
            self._voice_phase += 0.35
        self.update()

    # ---------- отрисовка ----------
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        base = min(w, h) / 2.0 - 8.0
        if base <= 10:
            painter.end()
            return

        pulse = 0.5 + 0.5 * math.sin(self._pulse)

        self._draw_backdrop(painter, cx, cy, base, pulse)
        self._draw_outer_ring(painter, cx, cy, base, pulse)
        self._draw_ticks(painter, cx, cy, base)
        self._draw_band(painter, cx, cy, base)
        self._draw_inner_rings(painter, cx, cy, base)
        self._draw_orange_arc(painter, cx, cy, base)
        self._draw_core(painter, cx, cy, base, pulse)
        self._draw_title(painter, cx, cy, base)
        if self._show_status and not self._compact:
            self._draw_status(painter, w, h, base)
        if self._voice_active:
            self._draw_voice_wave(painter, cx, cy, base)
        painter.end()

    def _draw_backdrop(self, painter: QPainter, cx, cy, base, pulse):
        grad = QRadialGradient(cx, cy, base * 1.06)
        grad.setColorAt(0.0, QColor(12, 42, 60, 170))
        grad.setColorAt(0.72, QColor(8, 26, 42, 130))
        grad.setColorAt(1.0, QColor(4, 14, 26, 0))
        painter.setBrush(grad)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, cy), base * 1.06, base * 1.06)

        glow = QRadialGradient(cx, cy, base * 0.9)
        glow.setColorAt(0.0, QColor(0, 170, 220, int(36 + 24 * pulse)))
        glow.setColorAt(0.6, QColor(0, 140, 200, int(14 + 8 * pulse)))
        glow.setColorAt(1.0, QColor(0, 120, 180, 0))
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(cx, cy), base * 0.9, base * 0.9)

    def _draw_outer_ring(self, painter: QPainter, cx, cy, base, pulse):
        r = base * 0.985
        width = max(2.0, base * 0.034)

        # Слабый широкий ореол
        pen = QPen(QColor(90, 200, 230, 60), width * 2.2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        # Основное кольцо (сегментированное, слегка вращается)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation * 0.35)
        pen = QPen(QColor(self.CYAN_MID.red(), self.CYAN_MID.green(),
                          self.CYAN_MID.blue(), 200), width)
        pen.setCapStyle(Qt.FlatCap)
        painter.setPen(pen)
        segment_pen = QPen(QColor(self.CYAN_BRIGHT.red(), self.CYAN_BRIGHT.green(),
                                  self.CYAN_BRIGHT.blue(), 235), width)
        segment_pen.setCapStyle(Qt.FlatCap)
        total = 28
        for i in range(total):
            if i % 4 == 0:
                painter.setPen(segment_pen)
            else:
                painter.setPen(pen)
            start = i * (360.0 / total)
            span = (360.0 / total) * 0.72
            rect = QRectF(-r, -r, r * 2, r * 2)
            painter.drawArc(rect, int((90 - start) * 16), int(-span * 16))
        painter.restore()

        # Тонкая внешняя обводка
        painter.setPen(QPen(QColor(200, 245, 255, int(110 + 50 * pulse)), max(1.0, base * 0.012)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

    def _draw_ticks(self, painter: QPainter, cx, cy, base):
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation * 0.18)
        n = 72
        for i in range(n):
            angle = math.radians(i * (360.0 / n))
            major = i % 6 == 0
            r0 = base * (0.845 if major else 0.865)
            r1 = base * (0.935 if major else 0.905)
            color = QColor(210, 248, 255, 210 if major else 130)
            painter.setPen(QPen(color, max(1.0, base * (0.014 if major else 0.009))))
            painter.drawLine(
                QPointF(math.cos(angle) * r0, math.sin(angle) * r0),
                QPointF(math.cos(angle) * r1, math.sin(angle) * r1),
            )
        painter.restore()

    def _draw_band(self, painter: QPainter, cx, cy, base):
        """Яркая широкая полоса (дуга) — основной опознавательный элемент."""
        r = base * 0.74
        band_width = max(4.0, base * 0.165)
        pen = QPen(QColor(84, 170, 202, 150), band_width)
        pen.setCapStyle(Qt.FlatCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        # Сегментированные светлые секции поверх полосы
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation * 0.25)
        rect = QRectF(-r, -r, r * 2, r * 2)
        total = 12
        bright = QPen(QColor(196, 243, 255, 235), band_width * 0.98)
        bright.setCapStyle(Qt.FlatCap)
        mid = QPen(QColor(120, 198, 226, 200), band_width * 0.9)
        mid.setCapStyle(Qt.FlatCap)
        for i in range(total):
            painter.setPen(bright if i % 3 == 0 else mid)
            start = i * (360.0 / total)
            span = (360.0 / total) * 0.66
            painter.drawArc(rect, int((90 - start) * 16), int(-span * 16))
        painter.restore()

        # Внешние и внутренние тонкие границы полосы
        painter.setPen(QPen(QColor(180, 238, 252, 170), max(1.0, base * 0.014)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), base * 0.815, base * 0.815)
        painter.setPen(QPen(QColor(200, 245, 255, 200), max(1.0, base * 0.016)))
        painter.drawEllipse(QPointF(cx, cy), base * 0.652, base * 0.652)

        # Маленькие жёлтые/белые маркеры на верхней части полосы
        for angle_deg in (-64, -52, -40, -28, -16, -4):
            a = math.radians(angle_deg)
            rr = base * 0.815
            x = cx + math.cos(a) * rr
            y = cy + math.sin(a) * rr
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(220, 255, 235, 235) if angle_deg % 24 == 0
                             else QColor(255, 224, 130, 235))
            painter.drawEllipse(QPointF(x, y), base * 0.011, base * 0.011)

    def _draw_inner_rings(self, painter: QPainter, cx, cy, base):
        # Техническое внутреннее кольцо с частыми делениями
        painter.setPen(QPen(QColor(112, 200, 228, 175), max(1.0, base * 0.022)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), base * 0.568, base * 0.568)

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self._rotation * 0.5)
        for i in range(48):
            a = math.radians(i * 7.5)
            r0 = base * 0.53
            r1 = base * (0.505 if i % 4 == 0 else 0.485)
            painter.setPen(QPen(QColor(150, 225, 245, 140), max(0.8, base * 0.007)))
            painter.drawLine(
                QPointF(math.cos(a) * r0, math.sin(a) * r0),
                QPointF(math.cos(a) * r1, math.sin(a) * r1),
            )
        painter.restore()

        # Внутренний диск-ядро
        core = QRadialGradient(cx, cy, base * 0.48)
        core.setColorAt(0.0, QColor(14, 48, 66, 230))
        core.setColorAt(0.75, QColor(9, 30, 46, 225))
        core.setColorAt(1.0, QColor(6, 20, 34, 200))
        painter.setBrush(core)
        painter.setPen(QPen(QColor(110, 200, 230, 190), max(1.0, base * 0.02)))
        painter.drawEllipse(QPointF(cx, cy), base * 0.478, base * 0.478)

        # Едва заметные радиальные «лучи» в ядре
        painter.save()
        painter.translate(cx, cy)
        for i in range(24):
            a = math.radians(i * 15 + self._rotation * 0.6)
            r0 = base * 0.2
            r1 = base * 0.46
            painter.setPen(QPen(QColor(70, 150, 180, 45), max(0.6, base * 0.004)))
            painter.drawLine(
                QPointF(math.cos(a) * r0, math.sin(a) * r0),
                QPointF(math.cos(a) * r1, math.sin(a) * r1),
            )
        painter.restore()

        # Внутреннее кольцо среднего радиуса (для текста)
        painter.setPen(QPen(QColor(150, 220, 240, 90), max(0.8, base * 0.01)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), base * 0.38, base * 0.38)

    def _draw_orange_arc(self, painter: QPainter, cx, cy, base):
        """Оранжевая акцентная дуга слева (как на референсе)."""
        r = base * 0.74
        rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        pen = QPen(QColor(255, 165, 40, 235), max(2.0, base * 0.034))
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        # В Qt углы: 0° = 3 часа, против часовой для положительных.
        # Дуга слева-снизу (как на картинке): от 145° до 215°.
        painter.drawArc(rect, int(150 * 16), int(62 * 16))
        painter.setPen(QPen(QColor(255, 200, 100, 210), max(1.0, base * 0.014)))
        painter.drawArc(rect, int(156 * 16), int(50 * 16))

    def _draw_core(self, painter: QPainter, cx, cy, base, pulse):
        if self._voice_active:
            glow = QRadialGradient(cx, cy, base * 0.55)
            glow.setColorAt(0.0, QColor(0, 255, 190, int(70 + 50 * pulse)))
            glow.setColorAt(0.7, QColor(0, 210, 255, int(25 + 20 * pulse)))
            glow.setColorAt(1.0, QColor(0, 180, 255, 0))
            painter.setBrush(glow)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(cx, cy), base * 0.55, base * 0.55)

    def _draw_title(self, painter: QPainter, cx, cy, base):
        font_size = max(6, int(base * 0.16))
        font = QFont("Arial", font_size, QFont.Bold)
        font.setFamily("Arial")
        font.setLetterSpacing(QFont.PercentageSpacing, 100)
        painter.setFont(font)
        target_rect = QRectF(cx - base * 0.74, cy - base * 0.12, base * 1.48, base * 0.24)
        painter.setPen(QPen(QColor(0, 40, 60, 180), 1))
        painter.drawText(target_rect, Qt.AlignCenter, "J.A.R.V.I.S.")
        painter.setPen(self.TEXT)
        painter.drawText(target_rect, Qt.AlignCenter, "J.A.R.V.I.S.")

        # Горизонтальная полоса-подчёркивание под текстом, как на референсе
        bar_w = base * 0.78
        bar_h = max(1.5, base * 0.014)
        grad = QRadialGradient(cx, cy + base * 0.16, bar_w * 0.5)
        grad.setColorAt(0.0, QColor(190, 245, 255, 220))
        grad.setColorAt(1.0, QColor(190, 245, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(grad)
        painter.drawRoundedRect(QRectF(cx - bar_w / 2, cy + base * 0.135,
                                       bar_w, bar_h), bar_h / 2, bar_h / 2)

    def _draw_status(self, painter: QPainter, w, h, base):
        painter.setFont(QFont("Arial", max(8, int(base * 0.085)), QFont.Bold))
        painter.setPen(QColor(150, 235, 255, 230))
        painter.drawText(QRectF(0, h - base * 0.24, w, base * 0.2),
                         Qt.AlignCenter, str(self._status))

    def _draw_voice_wave(self, painter: QPainter, cx, cy, base):
        path = QPainterPath()
        amp = base * (0.06 + 0.16 * self._voice_level)
        width = base * 0.78
        steps = 40
        for i in range(steps + 1):
            t = i / steps
            x = cx - width / 2 + width * t
            envelope = math.sin(math.pi * t)
            y = cy + base * 0.40 + math.sin(self._voice_phase + t * 14) * amp * envelope
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        pen = QPen(QColor(120, 255, 220, 220), max(1.0, base * 0.018))
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
