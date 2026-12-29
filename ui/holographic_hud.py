"""
Голографический HUD J.A.R.V.I.S. (Tkinter, без зависимостей от Qt).

Полноэкранный полупрозрачный overlay поверх рабочего стола с круглой
голограммой Джарвиса: сегментированные кольца, шкала делений, яркая полоса,
оранжевая акцентная дуга и надпись «J.A.R.V.I.S.» в центре (см. референс).

ВНИМАНИЕ: Tkinter не thread-safe. Запускать `start()` из главного потока
или в отдельном процессе.
"""

import math
import time
from typing import Dict, Optional

try:
    import tkinter as tk
    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False


class HolographicHUD:
    """Полноэкранный голографический HUD J.A.R.V.I.S. поверх рабочего стола."""

    # Палитра по референсу
    BG = "#060f18"
    CYAN = "#a3ecf8"
    CYAN_BRIGHT = "#e2fcff"
    CYAN_MID = "#60b9d6"
    CYAN_DIM = "#3d84a0"
    ORANGE = "#ffaa28"
    TEXT = "#e4f7ff"

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        config = brain.config.get("holographic_hud", {}) or {}
        self.enabled = config.get("enabled", True)
        self.fullscreen = config.get("fullscreen", True)
        self.opacity = config.get("opacity", 0.85)
        self.refresh_rate = config.get("refresh_rate", 100)
        self.width = config.get("width", 1280)
        self.height = config.get("height", 720)
        self.position_x = config.get("position_x", 0)
        self.position_y = config.get("position_y", 0)

        self.root: Optional["tk.Tk"] = None
        self.canvas: Optional["tk.Canvas"] = None
        self.running = False
        self._status = "ONLINE"
        self._voice_active = False
        self._rotation = 0.0
        self._pulse = 0.0
        self._wave_phase = 0.0
        self._after_id = None
        self._ring_items: list = []

    # ------------------------- управление -------------------------
    def start(self) -> Dict:
        """Запуск HUD. Должен вызываться из главного потока."""
        if not self.enabled:
            return {"status": "ok", "message": "HUD отключен в конфиге"}
        if not TKINTER_AVAILABLE:
            return {"status": "error", "message": "tkinter недоступен"}
        if self.running:
            return {"status": "ok", "message": "HUD уже запущен"}

        self.running = True
        try:
            self.root = tk.Tk()
            self._setup_window()
            self._create_widgets()
            self._update_loop()
            self.logger.info("Голографический HUD J.A.R.V.I.S. запущен")
            self.root.mainloop()
        except Exception as e:
            self.logger.error(f"Ошибка запуска HUD: {e}")
            self.running = False
            self._safe_destroy()
            return {"status": "error", "message": str(e)}
        self.running = False
        return {"status": "ok", "message": "Голографический HUD остановлен"}

    def stop(self) -> Dict:
        """Остановка HUD (безопасно из любого потока)."""
        self.running = False
        root = self.root
        if root is not None:
            try:
                # Tk не thread-safe: если stop() вызван не из потока mainloop,
                # просим GUI-поток выполнить закрытие сам.
                root.after(0, self._safe_destroy)
            except Exception:
                self._safe_destroy()
        self.logger.info("Голографический HUD остановлен")
        return {"status": "ok", "message": "Голографический HUD остановлен"}

    def _safe_destroy(self):
        self.running = False
        if self._after_id is not None and self.root is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        if self.root is not None:
            try:
                self.root.quit()
                self.root.destroy()
            except Exception:
                pass
            self.root = None
            self.canvas = None

    def set_status(self, status: str):
        self._status = str(status)
        if self.canvas is not None:
            try:
                self.canvas.itemconfigure("status_text", text=self._status)
            except Exception:
                pass

    def set_voice_active(self, active: bool):
        self._voice_active = bool(active)

    def get_status(self) -> Dict:
        return {
            "status": "ok",
            "enabled": self.enabled,
            "running": self.running,
            "fullscreen": self.fullscreen,
            "opacity": self.opacity,
            "tkinter_available": TKINTER_AVAILABLE,
        }

    # ------------------------- окно -------------------------
    def _setup_window(self):
        root = self.root
        root.title("J.A.R.V.I.S. Hologram")
        root.configure(bg=self.BG)
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        try:
            root.attributes("-alpha", self.opacity)
        except Exception:
            pass

        if self.fullscreen:
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            root.geometry(f"{sw}x{sh}+0+0")
        else:
            root.geometry(f"{self.width}x{self.height}+{self.position_x}+{self.position_y}")

        root.bind("<Escape>", lambda e: self.stop())
        root.bind("<q>", lambda e: self.stop())

    def _create_widgets(self):
        root = self.root
        self.canvas = tk.Canvas(root, bg=self.BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self._draw_static()

    def _draw_static(self):
        c = self.canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w <= 1 or h <= 1:
            w = self.root.winfo_screenwidth() if self.fullscreen else self.width
            h = self.root.winfo_screenheight() if self.fullscreen else self.height
        self._size = (w, h)
        self._draw_hologram(0.0)
        # Подсказка
        c.create_text(w - 20, h - 20, anchor="se",
                      text="ESC / Q — закрыть", fill=self.CYAN_DIM,
                      font=("Consolas", 10))

    # ------------------------- отрисовка -------------------------
    @staticmethod
    def _mix(c1: str, c2: str, t: float) -> str:
        def rgb(c):
            return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
        a, b = rgb(c1), rgb(c2)
        return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

    def _draw_hologram(self, t: float):
        c = self.canvas
        if c is None:
            return
        w, h = self._size
        cx, cy = w / 2.0, h / 2.0
        base = min(w, h) * 0.42
        if base < 20:
            return

        c.delete("holo")
        pulse = 0.5 + 0.5 * math.sin(self._pulse)

        # фон-подложка
        c.create_oval(cx - base * 1.04, cy - base * 1.04, cx + base * 1.04, cy + base * 1.04,
                      fill="#081a28", outline="", tags="holo")
        for i in range(6):
            rr = base * (0.72 + i * 0.055)
            col = self._mix("#081a28", self.CYAN_DIM, 0.15 + 0.1 * pulse)
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=col, width=1, tags="holo")

        # внешнее сегментированное кольцо
        r = base * 0.985
        n = 28
        for i in range(n):
            a0 = math.radians(self._rotation * 0.35 + i * (360.0 / n))
            a1 = math.radians(self._rotation * 0.35 + i * (360.0 / n) + (360.0 / n) * 0.72)
            col = self.CYAN_BRIGHT if i % 4 == 0 else self.CYAN_MID
            c.create_arc(cx - r, cy - r, cx + r, cy + r, start=math.degrees(a0),
                         extent=math.degrees(a1 - a0), style="arc", outline=col,
                         width=max(2, int(base * 0.035)), tags="holo")
        c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=self.CYAN,
                      width=max(1, int(base * 0.012)), tags="holo")

        # шкала делений
        for i in range(72):
            ang = math.radians(i * 5 + self._rotation * 0.18)
            major = i % 6 == 0
            r0 = base * (0.845 if major else 0.865)
            r1 = base * (0.935 if major else 0.905)
            col = self.CYAN_BRIGHT if major else self.CYAN_MID
            c.create_line(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
                          cx + math.cos(ang) * r1, cy + math.sin(ang) * r1,
                          fill=col, width=max(1, int(base * (0.012 if major else 0.008))),
                          tags="holo")

        # яркая полоса-дуга
        rb = base * 0.74
        c.create_oval(cx - rb, cy - rb, cx + rb, cy + rb, outline="#4f9fbe",
                      width=max(4, int(base * 0.16)), tags="holo")
        for i in range(12):
            start = self._rotation * 0.25 + i * 30
            col = self.CYAN_BRIGHT if i % 3 == 0 else self.CYAN_MID
            c.create_arc(cx - rb, cy - rb, cx + rb, cy + rb, start=start, extent=20,
                         style="arc", outline=col, width=max(3, int(base * 0.14)),
                         tags="holo")
        c.create_oval(cx - base * 0.815, cy - base * 0.815, cx + base * 0.815,
                      cy + base * 0.815, outline=self.CYAN, width=max(1, int(base * 0.014)),
                      tags="holo")
        c.create_oval(cx - base * 0.652, cy - base * 0.652, cx + base * 0.652,
                      cy + base * 0.652, outline=self.CYAN_BRIGHT,
                      width=max(1, int(base * 0.016)), tags="holo")

        # маркеры на полосе
        for deg in (-64, -52, -40, -28, -16, -4):
            a = math.radians(deg)
            x = cx + math.cos(a) * base * 0.815
            y = cy + math.sin(a) * base * 0.815
            s = base * 0.011
            col = "#e0ffe8" if deg % 24 == 0 else "#ffe082"
            c.create_oval(x - s, y - s, x + s, y + s, fill=col, outline="", tags="holo")

        # техническое внутреннее кольцо
        c.create_oval(cx - base * 0.568, cy - base * 0.568, cx + base * 0.568,
                      cy + base * 0.568, outline=self.CYAN_MID,
                      width=max(1, int(base * 0.02)), tags="holo")
        for i in range(48):
            a = math.radians(i * 7.5 - self._rotation * 0.5)
            r0 = base * 0.53
            r1 = base * (0.505 if i % 4 == 0 else 0.485)
            c.create_line(cx + math.cos(a) * r0, cy + math.sin(a) * r0,
                          cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                          fill=self.CYAN_DIM, width=max(1, int(base * 0.006)), tags="holo")

        # ядро
        c.create_oval(cx - base * 0.478, cy - base * 0.478, cx + base * 0.478,
                      cy + base * 0.478, fill="#0c2f42", outline=self.CYAN_MID,
                      width=max(1, int(base * 0.018)), tags="holo")
        for i in range(24):
            a = math.radians(i * 15 + self._rotation * 0.6)
            c.create_line(cx + math.cos(a) * base * 0.2, cy + math.sin(a) * base * 0.2,
                          cx + math.cos(a) * base * 0.46, cy + math.sin(a) * base * 0.46,
                          fill="#2c6b85", width=max(1, int(base * 0.004)), tags="holo")
        c.create_oval(cx - base * 0.38, cy - base * 0.38, cx + base * 0.38,
                      cy + base * 0.38, outline=self.CYAN_DIM,
                      width=max(1, int(base * 0.01)), tags="holo")

        # оранжевая акцентная дуга слева-снизу (как на референсе)
        ra = base * 0.74
        c.create_arc(cx - ra, cy - ra, cx + ra, cy + ra, start=150, extent=62,
                     style="arc", outline=self.ORANGE, width=max(2, int(base * 0.034)),
                     tags="holo")
        c.create_arc(cx - ra, cy - ra, cx + ra, cy + ra, start=156, extent=50,
                     style="arc", outline="#ffc864", width=max(1, int(base * 0.014)),
                     tags="holo")

        # заголовок
        c.create_text(cx, cy, text="J.A.R.V.I.S.", fill=self.TEXT,
                      font=("Arial", max(8, int(base * 0.155)), "bold"), tags="holo")
        c.create_line(cx - base * 0.39, cy + base * 0.14, cx + base * 0.39,
                      cy + base * 0.14, fill=self.CYAN, width=max(1, int(base * 0.014)),
                      tags="holo")

        # статус
        if not self._voice_active:
            c.create_text(cx, h - base * 0.34, text=self._status, fill=self.CYAN,
                          font=("Arial", max(8, int(base * 0.075)), "bold"),
                          tags=("holo", "status_text"))

        # голосовая волна
        if self._voice_active:
            pts = []
            width = base * 0.78
            amp = base * 0.14
            steps = 40
            for i in range(steps + 1):
                tt = i / steps
                x = cx - width / 2 + width * tt
                env = math.sin(math.pi * tt)
                y = cy + base * 0.40 + math.sin(self._wave_phase + tt * 14) * amp * env
                pts.extend([x, y])
            if len(pts) >= 4:
                c.create_line(*pts, fill="#78ffdc", width=max(1, int(base * 0.018)),
                              smooth=True, tags="holo")

    # ------------------------- цикл и метрики -------------------------
    def _update_loop(self):
        if not self.running or self.root is None:
            return
        try:
            self._rotation = (self._rotation + 1.2) % 360.0
            self._pulse += 0.12
            if self._voice_active:
                self._wave_phase += 0.4
            cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
            if cw > 1 and ch > 1:
                self._size = (cw, ch)
            self._draw_hologram(time.time())
            self._draw_metrics()
        except Exception as e:
            self.logger.error(f"Ошибка обновления HUD: {e}")

        if self.running and self.root is not None:
            self._after_id = self.root.after(max(30, int(self.refresh_rate)), self._update_loop)

    def _draw_metrics(self):
        c = self.canvas
        if c is None:
            return
        w, h = self._size
        c.delete("metrics")
        if not PSUTIL_AVAILABLE:
            return
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
        except Exception:
            return
        cx, cy = w / 2.0, h / 2.0
        base = min(w, h) * 0.42
        # левая-верхняя панель: время и метрики, как на HUD
        c.create_text(30, 28, anchor="nw", text=time.strftime("%H:%M:%S"),
                      fill=self.CYAN_BRIGHT, font=("Consolas", 26, "bold"), tags="metrics")
        c.create_text(30, 62, anchor="nw", text=time.strftime("%d.%m.%Y"),
                      fill=self.CYAN_MID, font=("Consolas", 11), tags="metrics")
        c.create_text(30, h - 70, anchor="nw", text=f"CPU  {cpu:5.1f}%",
                      fill=self.TEXT, font=("Consolas", 12), tags="metrics")
        c.create_text(30, h - 48, anchor="nw", text=f"RAM  {ram:5.1f}%",
                      fill=self.TEXT, font=("Consolas", 12), tags="metrics")
        c.create_text(w - 30, 28, anchor="ne", text=self._status,
                      fill=self.CYAN_BRIGHT, font=("Consolas", 12, "bold"), tags="metrics")


if __name__ == "__main__":
    class _Brain:
        class logger:
            @staticmethod
            def info(msg): print(msg)
            @staticmethod
            def error(msg): print(msg)
        class config:
            @staticmethod
            def get(key, default=None):
                return {"enabled": True, "fullscreen": False, "width": 900, "height": 700}.get(
                    key.split(".")[-1], default)
    HolographicHUD(_Brain()).start()
