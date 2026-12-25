"""
JARVIS AI Game / Desktop Agent — ИИ-агент, который следит за экраном,
принимает решения через LLM (vision или текст) и управляет мышкой/клавиатурой.

Цикл: скриншот → описание/анализ (LLM с vision, либо OCR/эвристики) →
решение в JSON (действие + аргументы) → выполнение (pyautogui) → повтор.

Безопасность:
- все действия ограничены белым списком;
- по умолчанию требуется подтверждение перед запуском (config game_agent.require_confirmation);
- есть лимит шагов/времени и мгновенная остановка (stop()).
"""

from __future__ import annotations

import base64
import io
import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageGrab

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except Exception:
    pyautogui = None
    PYAUTOGUI_AVAILABLE = False


# Разрешённые действия агента
ALLOWED_ACTIONS = {
    "click": ("x", "y"),
    "double_click": ("x", "y"),
    "right_click": ("x", "y"),
    "move": ("x", "y"),
    "key": ("key",),
    "hotkey": ("keys",),
    "type": ("text",),
    "scroll": ("clicks",),
    "wait": ("seconds",),
    "done": ("reason",),
}


class GameAgent:
    """ИИ-агент наблюдения за экраном и управления ПК/играми."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger
        cfg = brain.config.get("game_agent", {}) or {}
        self.enabled = cfg.get("enabled", True)
        self.require_confirmation = cfg.get("require_confirmation", True)
        self.max_steps = int(cfg.get("max_steps", 10))
        self.step_delay = float(cfg.get("step_delay", 1.0))
        self.max_seconds = float(cfg.get("max_seconds", 120))
        self.allowed_keys = set(cfg.get(
            "allowed_keys",
            ["up", "down", "left", "right", "enter", "space", "esc", "tab",
             "w", "a", "s", "d", "e", "f", "q", "r", "1", "2", "3", "4", "5"],
        ))
        self.vision_model = cfg.get("vision_model", "gpt-4o-mini")
        self.screenshot_dir = Path("data/agent")
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self.running = False
        self.history: List[Dict[str, Any]] = []
        self.last_decision: Optional[Dict[str, Any]] = None
        self._pending_task: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------------ status
    def get_status(self) -> Dict:
        return {
            "status": "ok",
            "enabled": self.enabled,
            "running": self.running,
            "pyautogui": PYAUTOGUI_AVAILABLE,
            "max_steps": self.max_steps,
            "require_confirmation": self.require_confirmation,
            "last_decision": self.last_decision,
            "steps_done": len(self.history),
        }

    # --------------------------------------------------------------- lifecycle
    def run_task(self, task: str, confirm: Optional[bool] = None) -> Dict:
        """Запустить задачу агента (в фоне). Требует подтверждения если включено."""
        if not self.enabled:
            return {"status": "error", "message": "AI-агент отключён в конфиге"}
        if self.running:
            return {"status": "error", "message": "Агент уже выполняет задачу"}

        needs_confirm = self.require_confirmation if confirm is None else not confirm
        if needs_confirm:
            self._pending_task = {"task": task}
            return {
                "status": "confirmation_required",
                "message": (f"ИИ-агент хочет управлять мышью/клавиатурой: «{task}». "
                            "Скажите «подтвердить» для запуска или «отмена»."),
            }

        self._start_thread(task)
        return {"status": "ok", "message": f"ИИ-агент запущен: {task}"}

    def confirm_pending(self) -> Optional[Dict]:
        if not self._pending_task:
            return None
        task = self._pending_task["task"]
        self._pending_task = None
        self._start_thread(task)
        return {"status": "ok", "message": f"ИИ-агент запущен: {task}"}

    def cancel_pending(self) -> Optional[Dict]:
        if self._pending_task:
            self._pending_task = None
            return {"status": "ok", "message": "Задача ИИ-агента отменена"}
        return None

    def _start_thread(self, task: str):
        self._stop_event.clear()
        self.running = True
        self.history = []
        self._thread = threading.Thread(target=self._loop, args=(task,), daemon=True)
        self._thread.start()

    def stop(self) -> Dict:
        if not self.running:
            return {"status": "ok", "message": "ИИ-агент не запущен"}
        self._stop_event.set()
        self.running = False
        return {"status": "ok", "message": "ИИ-агент остановлен"}

    # ------------------------------------------------------------------- loop
    def _loop(self, task: str):
        started = time.monotonic()
        try:
            for step in range(1, self.max_steps + 1):
                if self._stop_event.is_set():
                    break
                if time.monotonic() - started > self.max_seconds:
                    self.logger.info("ИИ-агент: превышен лимит времени")
                    break

                image = self.capture()
                decision = self.decide(task, image, step)
                self.last_decision = decision
                self.history.append({"step": step, "decision": decision})
                self.logger.info(f"ИИ-агент шаг {step}: {decision}")

                action = (decision or {}).get("action", "wait")
                if action == "done":
                    break
                self.execute(decision)
                if self._stop_event.wait(self.step_delay):
                    break
        except Exception as e:
            self.logger.error(f"Ошибка ИИ-агента: {e}")
        finally:
            self.running = False
            self.logger.info("ИИ-агент завершил работу")

    # --------------------------------------------------------------- capture
    def capture(self) -> Image.Image:
        img = ImageGrab.grab()
        return img

    # ---------------------------------------------------------------- decide
    def decide(self, task: str, image: Image.Image, step: int) -> Dict[str, Any]:
        """Получить решение от LLM (vision). Фолбэк — простое действие."""
        llm_decision = self._vision_decide(task, image, step)
        if llm_decision:
            return self._sanitize(llm_decision)
        return {"action": "wait", "seconds": 1, "reason": "Нет доступной vision-модели"}

    def _vision_decide(self, task: str, image: Image.Image, step: int) -> Optional[Dict]:
        cfg = self.brain.config
        api_key = (
            cfg.get_env("OPENAI_API_KEY")
            or cfg.get("ai.api_key", "")
            or ""
        )
        base_url = (cfg.get_env("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        if not api_key:
            return None
        try:
            import requests
            buf = io.BytesIO()
            w, h = image.size
            scale = min(1.0, 1280.0 / max(w, h))
            if scale < 1.0:
                image = image.resize((int(w * scale), int(h * scale)))
            image.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode()
            prompt = (
                "Ты — J.A.R.V.I.S., ИИ-ассистент, управляющий компьютером. "
                f"Задача: {task}. Шаг {step}.\\n"
                "Посмотри на скриншот и верни ТОЛЬКО JSON одного действия:\\n"
                '{"action":"click|double_click|right_click|move|key|hotkey|type|scroll|wait|done",'
                '"x":0,"y":0,"key":"","keys":[],"text":"","clicks":0,"seconds":1,"reason":"..."}\\n'
                "Координаты x,y — в пикселях ОРИГИНАЛЬНОГО экрана. "
                "Если задача выполнена — action=done."
            )
            payload = {
                "model": self.vision_model,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    ],
                }],
                "max_tokens": 300,
                "temperature": 0.2,
            }
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload, timeout=60,
            )
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            m = re.search(r"\{.*\}", content, re.DOTALL)
            if not m:
                return None
            decision = json.loads(m.group(0))
            # масштабируем координаты обратно
            if scale < 1.0:
                for k in ("x", "y"):
                    if isinstance(decision.get(k), (int, float)):
                        decision[k] = int(decision[k] / scale)
            return decision
        except Exception as e:
            self.logger.debug(f"Vision-решение недоступно: {e}")
            return None

    def _sanitize(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """Ограничить действия белым списком и проверить аргументы."""
        if not isinstance(decision, dict):
            return {"action": "wait", "seconds": 1}
        action = str(decision.get("action", "wait")).lower()
        if action not in ALLOWED_ACTIONS:
            return {"action": "wait", "seconds": 0.5, "reason": f"Действие запрещено: {action}"}
        out: Dict[str, Any] = {"action": action}
        for field in ALLOWED_ACTIONS[action]:
            if field in decision:
                out[field] = decision[field]
        if action in ("key",):
            out["key"] = str(out.get("key", "")).lower()
        if action == "hotkey":
            keys = out.get("keys", [])
            if isinstance(keys, str):
                keys = [k.strip().lower() for k in keys.replace("+", ",").split(",") if k.strip()]
            out["keys"] = [str(k).lower() for k in keys][:5]
        return out

    # ---------------------------------------------------------------- execute
    def execute(self, decision: Dict[str, Any]) -> Dict:
        """Выполнить действие через pyautogui."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        action = decision.get("action")
        try:
            if action == "click":
                pyautogui.click(int(decision.get("x", 0)), int(decision.get("y", 0)))
            elif action == "double_click":
                pyautogui.doubleClick(int(decision.get("x", 0)), int(decision.get("y", 0)))
            elif action == "right_click":
                pyautogui.rightClick(int(decision.get("x", 0)), int(decision.get("y", 0)))
            elif action == "move":
                pyautogui.moveTo(int(decision.get("x", 0)), int(decision.get("y", 0)), duration=0.2)
            elif action == "key":
                key = str(decision.get("key", "")).lower()
                if key and key in self.allowed_keys:
                    pyautogui.press(key)
            elif action == "hotkey":
                keys = [k for k in decision.get("keys", []) if k]
                if keys:
                    pyautogui.hotkey(*keys)
            elif action == "type":
                pyautogui.typewrite(str(decision.get("text", ""))[:500], interval=0.02)
            elif action == "scroll":
                pyautogui.scroll(int(decision.get("clicks", 0)))
            elif action == "wait":
                time.sleep(max(0.0, min(float(decision.get("seconds", 1)), 10.0)))
            return {"status": "ok", "action": action}
        except Exception as e:
            self.logger.error(f"Ошибка действия агента {action}: {e}")
            return {"status": "error", "message": str(e)}
