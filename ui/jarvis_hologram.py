"""
JARVIS Hologram Widget — динамическая голограмма J.A.R.V.I.S.

Виджет рисует живую нестатичную голограмму в стиле современных HUD-референсов:
вращающиеся сегментированные кольца, облако частиц, сканирующий луч,
сетчатое ядро-сфера, оранжевые акценты и реакцию на голос/ответ.
Используется в ChatWindow, MainWindow, HUD и holographic_ui.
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
    """Круглая динамическая голограмма J.A.R.V.I.S."""

    status_changed = pyqtSignal(str)

    CYAN = QColor(163, 236, 248)
    CYAN_BRIGHT = QColor(226, 252, 255)
    CYAN_MID = QColor(96, 185, 214)
    CYAN_DIM = QColor(61, 132, 160)
    CYAN_DARK = QColor(26, 74, 98)
    ORANGE = QColor(255, 170, 40)
    TEXT = QColor(228, 247, 255)
    BG = QColor(4, 11, 20)

    def __init__(self, parent=None, size: int = 260, show_status: bool = True):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self._status = "IDLE"
        self._mode = "idle"
        self._voice_active = False
        self._show_status = show_status
        self._rotation = 0.0
        self._rotation2 = 0.0
        self._scan = 0.0
        self._pulse = 0.0
        self._voice_phase = 0.0
        self._voice_level = 0.0
        self._burst = 0.0
        self._core_phase = 0.0
        self._compact = size < 200

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(40)

    # ---------- публичный API ----------
    def set_status(self, status: str):
        status = str(status or "IDLE")
        if status != self._status:
            self._status = status
            low = status.lower()
            if any(k in low for k in ("дума", "анализ", "обработ", "think", "loading", "загруз")):
                self._mode = "thinking"
            elif any(k in low for k in ("слуша", "listen", "запис")):
                self._mode = "listening"
            elif any(k in low for k in ("говор", "speak", "ответ")):
                self._mode = "speaking"
            else:
                self._mode = "idle"
            self.status_changed.emit(status)
            self.update()

    def set_mode(self, mode: str):
        """Режим: idle / thinking / listening / speaking."""
        mode = str(mode or "idle").lower()
        if mode not in ("idle", "thinking", "listening", "speaking"):
            mode = "idle"
        if mode != self._mode:
            self._mode = mode
            self.update()

    def set_voice_active(self, active: bool):
        active = bool(active)
        if active != self._voice_active:
            self._voice_active = active
            if active:
                self._mode = "speaking" if self._mode != "listening" else "listening"
            self.update()

    def set_voice_level(self, level: float):
        self._voice_level = max(0.0, min(1.0, float(level)))
        self.update()

    def pulse_response(self, strength: float = 1.0):
        """Кратковременная волна-вспышка при ответе J.A.R.V.I.S."""
        self._burst = max(self._burst, max(0.2, min(1.5, float(strength))))
        self.update()

    def _animate(self):
        speed = 1.0
        if self._mode == "thinking":
            speed = 1.7
        elif self._mode in ("listening", "speaking"):
            speed = 1.25
        self._rotation = (self._rotation + 0.8 * speed) % 360.0
        self._rotation2 = (self._rotation2 - 1.15 * speed) % 360.0
        self._scan = (self._scan + 2.6 * speed) % 360.0
        self._core_phase = (self._core_phase + 0.55 * speed) % 360.0
        self._pulse += 0.12 * speed
        if self._voice_active:
            self._voice_phase += 0.35
        if self._burst > 0:
            self._burst = max(0.0, self._burst - 0.055)
        self.update()

    # ---------- отрисовка ----------
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        try:
            w, h = self.width(), self.height()
            cx, cy = w / 2.0, h / 2.0
            base = min(w, h) / 2.0 - 8.0
            if base <= 10:
                return
            pulse = 0.5 + 0.5 * math.sin(self._pulse)
            accent = self._accent_color(pulse)
            self._draw_backdrop(painter, cx, cy, base, pulse, accent)
            self._draw_particles(painter, cx, cy, base, accent)
            self._draw_outer_ring(painter, cx, cy, base, pulse)
            self._draw_ticks(painter, cx, cy, base)
            self._draw_band(painter, cx, cy, base, pulse)
            self._draw_scan(painter, cx, cy, base)
            self._draw_inner_rings(painter, cx, cy, base)
            self._draw_orange_arc(painter, cx, cy, base, pulse)
            self._draw_core(painter, cx, cy, base, pulse, accent)
            self._draw_burst(painter, cx, cy, base)
            self._draw_title(painter, cx, cy, base)
            if self._show_status and not self._compact:
                self._draw_status(painter, w, h, base)
            if self._voice_active:
                self._draw_voice_wave(painter, cx, cy, base)
        finally:
            painter.end()

    def _accent_color(self, pulse: float) -> QColor:
        if self._mode == "thinking":
            return QColor(255, 178, 64)
        if self._mode == "listening":
            return QColor(80, 255, 220)
        if self._mode == "speaking":
            return QColor(190, 248, 255)
        return QColor(int(120 + 40 * pulse), int(225 + 20 * pulse), 255)

    def _draw_backdrop(self, painter, cx, cy, base, pulse, accent):
        grad = QRadialGradient(cx, cy, base * 1.08)
        grad.setColorAt(0.0, QColor(10, 38, 54, 210))
        grad.setColorAt(0.55, QColor(6, 24, 38, 170))
        grad.setColorAt(0.85, QColor(3, 13, 22, 110))
        grad.setColorAt(1.0, QColor(2, 8, 14, 0))
        painter.setBrush(grad)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, cy), base * 1.08, base * 1.08)

        glow = QRadialGradient(cx, cy, base * 0.95)
        glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), int(48 + 30 * pulse)))
        glow.setColorAt(0.55, QColor(0, 170, 230, int(18 + 10 * pulse)))
        glow.setColorAt(1.0, QColor(0, 120, 200, 0))
        painter.setBrush(glow)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, cy), base * 0.95, base * 0.95)

    def _draw_particles(self, painter, cx, cy, base, accent):
        """Плотное облако частиц вокруг и внутри голограммы."""
        painter.setPen(Qt.NoPen)
        # Внешний рой частиц (медленно вращается)
        for i in range(72):
            a = math.radians(i * 5.0 + self._rotation * 0.45)
            wobble = math.sin(self._pulse * 0.7 + i * 0.9)
            r = base * (0.92 + 0.11 * wobble)
            x = cx + math.cos(a) * r
            y = cy + math.sin(a) * r
            size = base * (0.006 + 0.004 * ((i * 7) % 5) / 4.0)
            alpha = int(70 + 110 * (0.5 + 0.5 * math.sin(self._pulse + i * 1.3)))
            if i % 11 == 0:
                col = QColor(self.ORANGE.red(), self.ORANGE.green(), self.ORANGE.blue(), min(220, alpha + 40))
            elif i % 7 == 0:
                col = QColor(220, 252, 255, min(240, alpha + 50))
            else:
                col = QColor(accent.red(), accent.green(), accent.blue(), alpha)
            painter.setBrush(col)
            painter.drawEllipse(QPointF(x, y), size, size)

        # Внутренние искры ядра
        for i in range(28):
            a = math.radians(i * (360.0 / 28) + self._rotation2 * 0.8)
            rr = base * (0.18 + 0.18 * abs(math.sin(i * 1.7 + self._pulse * 0.4)))
            x = cx + math.cos(a) * rr
            y = cy + math.sin(a) * rr
            s = base * (0.004 + 0.003 * ((i * 3) % 4) / 3.0)
            alpha = int(80 + 120 * (0.5 + 0.5 * math.sin(self._pulse * 1.3 + i)))
            painter.setBrush(QColor(190, 250, 255, alpha))
            painter.drawEllipse(QPointF(x, y), s, s)

    def _draw_outer_ring(self, painter, cx, cy, base, pulse):
        r = base * 0.985
        width = max(2.0, base * 0.032)
        pen = QPen(QColor(90, 200, 230, 55), width * 2.6)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation * 0.35)
        pen = QPen(QColor(self.CYAN_MID.red(), self.CYAN_MID.green(),
                          self.CYAN_MID.blue(), 190), width)
        pen.setCapStyle(Qt.FlatCap)
        bright = QPen(QColor(self.CYAN_BRIGHT.red(), self.CYAN_BRIGHT.green(),
                             self.CYAN_BRIGHT.blue(), 240), width)
        bright.setCapStyle(Qt.FlatCap)
        total = 32
        for i in range(total):
            painter.setPen(bright if i % 4 == 0 else pen)
            start = i * (360.0 / total)
            span = (360.0 / total) * 0.66
            rect = QRectF(-r, -r, r * 2, r * 2)
            painter.drawArc(rect, int((90 - start) * 16), int(-span * 16))
        painter.restore()

        # Контр-вращающееся тонкое внешнее кольцо
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation2 * 0.5)
        pen = QPen(QColor(180, 240, 255, 130), max(1.0, base * 0.009))
        pen.setDashPattern([4, 7])
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(0, 0), r * 1.02, r * 1.02)
        painter.restore()

        painter.setPen(QPen(QColor(200, 245, 255, int(100 + 55 * pulse)), max(1.0, base * 0.012)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

    def _draw_ticks(self, painter, cx, cy, base):
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation * 0.18)
        n = 72
        for i in range(n):
            angle = math.radians(i * (360.0 / n))
            major = i % 6 == 0
            r0 = base * (0.845 if major else 0.865)
            r1 = base * (0.935 if major else 0.905)
            color = QColor(210, 248, 255, 220 if major else 120)
            painter.setPen(QPen(color, max(1.0, base * (0.014 if major else 0.008))))
            painter.drawLine(
                QPointF(math.cos(angle) * r0, math.sin(angle) * r0),
                QPointF(math.cos(angle) * r1, math.sin(angle) * r1),
            )
        painter.restore()

    def _draw_band(self, painter, cx, cy, base, pulse):
        r = base * 0.74
        band_width = max(4.0, base * 0.15)
        pen = QPen(QColor(84, 170, 202, 145), band_width)
        pen.setCapStyle(Qt.FlatCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation * 0.25)
        rect = QRectF(-r, -r, r * 2, r * 2)
        total = 14
        bright = QPen(QColor(200, 246, 255, 238), band_width * 0.98)
        bright.setCapStyle(Qt.FlatCap)
        mid = QPen(QColor(110, 190, 220, 190), band_width * 0.88)
        mid.setCapStyle(Qt.FlatCap)
        for i in range(total):
            painter.setPen(bright if i % 3 == 0 else mid)
            start = i * (360.0 / total)
            span = (360.0 / total) * 0.68
            painter.drawArc(rect, int((90 - start) * 16), int(-span * 16))
        painter.restore()

        painter.setPen(QPen(QColor(180, 238, 252, 165), max(1.0, base * 0.013)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), base * 0.815, base * 0.815)
        painter.setPen(QPen(QColor(200, 245, 255, 195), max(1.0, base * 0.015)))
        painter.drawEllipse(QPointF(cx, cy), base * 0.652, base * 0.652)

        for angle_deg in (-64, -52, -40, -28, -16, -4):
            a = math.radians(angle_deg)
            rr = base * 0.815
            x = cx + math.cos(a) * rr
            y = cy + math.sin(a) * rr
            painter.setPen(Qt.NoPen)
            glow = int(170 + 80 * pulse)
            painter.setBrush(QColor(230, 255, 240, glow) if angle_deg % 24 == 0
                             else QColor(255, 224, 130, glow))
            painter.drawEllipse(QPointF(x, y), base * 0.012, base * 0.012)

    def _draw_scan(self, painter, cx, cy, base):
        """Вращающийся сканирующий сектор-луч."""
        r = base * 0.875
        rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        # В Qt положительный угол — против часовой стрелки от 3 часов.
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self._scan)
        for span, alpha, width in ((34, 28, 0.09), (18, 60, 0.045), (6, 150, 0.02)):
            pen = QPen(QColor(140, 245, 255, alpha), max(1.5, base * width))
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(QRectF(-r, -r, r * 2, r * 2), 0, int(span * 16))
        painter.restore()

    def _draw_inner_rings(self, painter, cx, cy, base):
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self._rotation2 * 0.35)
        painter.setPen(QPen(QColor(112, 200, 228, 160), max(1.0, base * 0.018)))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(0, 0), base * 0.568, base * 0.568)
        for i in range(48):
            a = math.radians(i * 7.5)
            r0 = base * 0.53
            r1 = base * (0.505 if i % 4 == 0 else 0.485)
            painter.setPen(QPen(QColor(150, 225, 245, 135), max(0.8, base * 0.006)))
            painter.drawLine(
                QPointF(math.cos(a) * r0, math.sin(a) * r0),
                QPointF(math.cos(a) * r1, math.sin(a) * r1),
            )
        painter.restore()

        # Тёмный диск ядра
        core = QRadialGradient(cx, cy, base * 0.48)
        core.setColorAt(0.0, QColor(12, 44, 62, 235))
        core.setColorAt(0.75, QColor(7, 26, 40, 230))
        core.setColorAt(1.0, QColor(4, 16, 28, 205))
        painter.setBrush(core)
        painter.setPen(QPen(QColor(110, 200, 230, 175), max(1.0, base * 0.018)))
        painter.drawEllipse(QPointF(cx, cy), base * 0.478, base * 0.478)

    def _draw_orange_arc(self, painter, cx, cy, base, pulse):
        r = base * 0.74
        rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        pen = QPen(QColor(255, 170, 44, int(200 + 40 * pulse)), max(2.0, base * 0.03))
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        offset = math.sin(self._pulse * 0.5) * 8.0
        painter.drawArc(rect, int((150 + offset) * 16), int(58 * 16))
        painter.setPen(QPen(QColor(255, 208, 120, 205), max(1.0, base * 0.012)))
        painter.drawArc(rect, int((156 + offset) * 16), int(46 * 16))

    def _draw_core(self, painter, cx, cy, base, pulse, accent):
        """Сетчатое ядро-сфера (wireframe) + свечение."""
        r_core = base * 0.40
        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), r_core, r_core)
        painter.save()
        painter.setClipPath(clip)

        # Сетка меридианов и параллелей — медленно вращается
        painter.translate(cx, cy)
        center_glow = QRadialGradient(0, 0, r_core)
        center_glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(),
                                           int(28 + 22 * pulse)))
        center_glow.setColorAt(0.8, QColor(0, 140, 200, 10))
        center_glow.setColorAt(1.0, QColor(0, 100, 160, 0))
        painter.setBrush(center_glow)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(0, 0), r_core, r_core)

        painter.setBrush(Qt.NoBrush)
        for i in range(3):
            w = r_core * (0.45 + i * 0.25)
            painter.setPen(QPen(QColor(170, 238, 255, int(46 + 16 * pulse)),
                                max(0.8, base * 0.005)))
            painter.drawEllipse(QPointF(0, 0), r_core * 0.98, w * 0.6)

        for angle in (0, 60, 120):
            painter.save()
            painter.rotate(angle + self._core_phase * 0.22)
            painter.setPen(QPen(QColor(185, 244, 255, 58), max(0.8, base * 0.005)))
            painter.drawEllipse(QPointF(0, 0), r_core * 0.98, r_core * 0.34)
            painter.restore()

        # Узлы сетки
        for i in range(18):
            a = math.radians(i * 20 + self._core_phase * 0.5)
            rr = r_core * (0.45 + 0.42 * abs(math.sin(i * 1.3 + self._pulse * 0.2)))
            x = math.cos(a) * rr
            y = math.sin(a) * rr * 0.72
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(220, 252, 255, 150))
            painter.drawEllipse(QPointF(x, y), max(1.0, base * 0.008), max(1.0, base * 0.008))
        painter.restore()

        # Яркое пульсирующее ядро
        core_r = base * (0.19 + 0.025 * pulse + 0.04 * self._voice_level)
        grad = QRadialGradient(cx, cy, core_r)
        if self._mode == "thinking":
            grad.setColorAt(0.0, QColor(255, 244, 210, 245))
            grad.setColorAt(0.35, QColor(255, 184, 70, 190))
            grad.setColorAt(0.75, QColor(255, 150, 30, 55))
        else:
            grad.setColorAt(0.0, QColor(235, 255, 255, 245))
            grad.setColorAt(0.32, QColor(120, 240, 255, 190))
            grad.setColorAt(0.72, QColor(0, 180, 235, 65))
        grad.setColorAt(1.0, QColor(0, 140, 220, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(grad)
        painter.drawEllipse(QPointF(cx, cy), core_r, core_r)

        # Тонкое кольцо вокруг ядра
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(210, 250, 255, int(130 + 70 * pulse)),
                            max(1.0, base * 0.012)))
        painter.drawEllipse(QPointF(cx, cy), r_core * 0.72, r_core * 0.72)

    def _draw_burst(self, painter, cx, cy, base):
        if self._burst <= 0.01:
            return
        t = 1.0 - min(1.0, self._burst)
        painter.setBrush(Qt.NoBrush)
        for lag, width in ((0.0, 2.4), (0.15, 1.4)):
            p = max(0.0, min(1.0, t - lag))
            if p <= 0:
                continue
            r = base * (0.58 + 0.5 * p)
            alpha = int(140 * (1.0 - p) * min(1.0, self._burst + 0.2))
            painter.setPen(QPen(QColor(150, 248, 255, alpha), max(1.0, base * 0.01 * width)))
            painter.drawEllipse(QPointF(cx, cy), r, r)

    def _draw_title(self, painter, cx, cy, base):
        font_size = max(7, int(base * 0.15))
        font = QFont("Segoe UI", font_size, QFont.Bold)
        font.setLetterSpacing(QFont.PercentageSpacing, 118)
        painter.setFont(font)
        target_rect = QRectF(cx - base * 0.76, cy - base * 0.11, base * 1.52, base * 0.22)
        painter.setPen(QPen(QColor(0, 25, 40, 220), 1))
        painter.drawText(target_rect, Qt.AlignCenter, "J.A.R.V.I.S.")
        painter.setPen(self.TEXT)
        painter.drawText(target_rect, Qt.AlignCenter, "J.A.R.V.I.S.")

        bar_w = base * 0.72
        bar_h = max(1.5, base * 0.01)
        grad = QRadialGradient(cx, cy + base * 0.14, bar_w * 0.5)
        grad.setColorAt(0.0, QColor(190, 245, 255, int(170 + 60 * math.sin(self._pulse))))
        grad.setColorAt(1.0, QColor(190, 245, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(grad)
        painter.drawRoundedRect(QRectF(cx - bar_w / 2, cy + base * 0.115,
                                       bar_w, bar_h), bar_h / 2, bar_h / 2)

    def _draw_status(self, painter, w, h, base):
        painter.setFont(QFont("Segoe UI", max(8, int(base * 0.08)), QFont.Bold))
        painter.setPen(QColor(170, 242, 255, 235))
        painter.drawText(QRectF(0, h - base * 0.24, w, base * 0.2),
                         Qt.AlignCenter, str(self._status))

    def _draw_voice_wave(self, painter, cx, cy, base):
        width = base * 0.82
        steps = 44
        amp_base = base * (0.035 + 0.13 * self._voice_level)
        for layer, (alpha, width_factor, phase_shift) in enumerate(((150, 1.0, 0.0), (90, 1.6, 0.8))):
            path = QPainterPath()
            amp = amp_base * width_factor
            for i in range(steps + 1):
                t = i / steps
                x = cx - width / 2 + width * t
                envelope = math.sin(math.pi * t)
                y = cy + base * (0.40 + layer * 0.03) + math.sin(
                    self._voice_phase + phase_shift + t * 14
                ) * amp * envelope
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            pen = QPen(QColor(120, 255, 230, alpha), max(1.0, base * 0.014))
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)
