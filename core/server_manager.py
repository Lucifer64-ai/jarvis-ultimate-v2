"""Режим ПК-сервера JARVIS: локальные серверы + интернет-туннель + статус."""

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional


class ServerManager:
    """Управляет режимом сервера: автозапуск туннеля и состояние подключения."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = getattr(brain, "logger", None)
        self._lock = threading.Lock()
        self._starting = False
        self._state_file = Path("data") / "server_state.json"
        self._state_file.parent.mkdir(parents=True, exist_ok=True)

    def _log(self, level: str, msg: str, *args):
        try:
            if self.logger is not None:
                getattr(self.logger, level, self.logger.info)(msg, *args)
                return
        except Exception:
            pass
        try:
            print(msg % args if args else msg)
        except Exception:
            pass

    def _cfg(self, key: str, default=None):
        try:
            return self.brain.config.get(key, default)
        except Exception:
            return default

    def is_enabled(self) -> bool:
        if getattr(self.brain, "config", None) is None:
            return False
        try:
            return bool(self._cfg("mobile.server_mode", True))
        except Exception:
            return False

    def auto_tunnel_enabled(self) -> bool:
        if os.environ.get("JARVIS_DISABLE_TUNNEL") == "1":
            return False
        if getattr(self.brain, "config", None) is None:
            return False
        try:
            return bool(self._cfg("mobile.auto_tunnel", True))
        except Exception:
            return False

    def _load_state(self) -> Dict:
        try:
            if self._state_file.is_file():
                return json.loads(self._state_file.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {}

    def _save_state(self, data: Dict):
        try:
            payload = dict(data)
            payload["updated"] = datetime.now().isoformat()
            self._state_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    def _ports(self):
        try:
            ws_port = int(self._cfg("mobile.ws_port", None) or self.brain.config.websocket_port)
        except Exception:
            ws_port = 8765
        try:
            api_port = int(self.brain.config.mobile_api_port)
        except Exception:
            api_port = 8080
        return ws_port, api_port

    def _start_tunnel(self) -> Dict:
        from core.tunnel import get_tunnel_manager
        ws_port, api_port = self._ports()
        res = get_tunnel_manager(self.brain).start(ws_port=ws_port, api_port=api_port)
        self._save_state({
            "status": res.get("status"),
            "ws_url": res.get("ws_url"),
            "api_url": res.get("api_url"),
            "host": res.get("host"),
            "stable": bool(res.get("stable")),
            "errors": res.get("errors", {}),
            "ws_port": ws_port,
            "api_port": api_port,
        })
        if res.get("status") == "ok" and res.get("ws_url"):
            stable_txt = " (постоянный адрес)" if res.get("stable") else ""
            self._log("info", "ПК-сервер доступен из любой сети%s: %s", stable_txt, res.get("ws_url"))
            try:
                notify = getattr(self.brain, "_notify_ui_status", None)
                if callable(notify):
                    notify(f"Сервер JARVIS доступен из любой сети{stable_txt}:\n{res.get('ws_url')}")
            except Exception:
                pass
        else:
            self._log("warning", "Интернет-туннель не запущен: %s", res.get("errors"))
        return res

    def start_background(self, delay: float = 3.0):
        """Запустить интернет-туннель в фоне при старте JARVIS."""
        if not self.is_enabled():
            self._log("info", "Режим сервера отключён в настройках (только LAN)")
            return False
        if not self.auto_tunnel_enabled():
            return False
        with self._lock:
            if self._starting:
                return True
            self._starting = True

        def _worker():
            try:
                if delay:
                    time.sleep(delay)
                if self.is_enabled() and self.auto_tunnel_enabled():
                    self._start_tunnel()
            except Exception as e:
                self._log("warning", "Ошибка запуска туннеля сервера: %s", e)
            finally:
                with self._lock:
                    self._starting = False

        threading.Thread(target=_worker, name="jarvis-server-mode", daemon=True).start()
        return True

    def apply_config(self):
        """Применить настройки режима сервера на лету."""
        try:
            if not self.is_enabled() or not self.auto_tunnel_enabled():
                self.stop()
                return
            from core.tunnel import get_tunnel_manager
            st = get_tunnel_manager(self.brain).state()
            if not st.get("running"):
                self.start_background(delay=0.3)
        except Exception as e:
            self._log("warning", "Не удалось применить режим сервера: %s", e)

    def stop(self):
        try:
            from core.tunnel import stop_all_tunnels
            stop_all_tunnels()
        except Exception:
            pass
        saved = self._load_state()
        saved.update({"status": "stopped", "ws_url": None, "api_url": None})
        self._save_state(saved)

    def status(self) -> Dict:
        ws_port, api_port = self._ports()
        local_ips = []
        try:
            qr = getattr(self.brain, "qr_connection", None)
            if qr is not None and hasattr(qr, "candidate_ips"):
                local_ips = qr.candidate_ips()
        except Exception:
            pass
        tunnel = {}
        try:
            from core.tunnel import get_tunnel_manager
            tunnel = get_tunnel_manager(self.brain).state()
        except Exception:
            tunnel = {}
        running = bool(tunnel.get("running"))
        saved = self._load_state()
        connected = 0
        try:
            ws = getattr(self.brain, "ws_server", None)
            if ws is not None and hasattr(ws, "active_connections"):
                connected = len([a for a in ws.active_connections() if a.get("authenticated")])
        except Exception:
            pass
        return {
            "status": "ok",
            "server_enabled": self.is_enabled(),
            "auto_tunnel": self.auto_tunnel_enabled(),
            "starting": bool(self._starting),
            "mode": "internet" if running else "lan",
            "ws_port": ws_port,
            "api_port": api_port,
            "local_ips": local_ips,
            "ws_server": bool(getattr(self.brain, "ws_server", None)),
            "tunnel_running": running,
            "stable": bool(tunnel.get("stable")),
            "ws_url": tunnel.get("ws_url") if running else None,
            "api_url": tunnel.get("api_url") if running else None,
            "errors": tunnel.get("errors", {}),
            "connected_devices": connected,
            "saved": saved,
        }


_MANAGER: Optional[ServerManager] = None
_MANAGER_LOCK = threading.Lock()


def get_server_manager(brain=None) -> ServerManager:
    global _MANAGER
    with _MANAGER_LOCK:
        if _MANAGER is None and brain is not None:
            _MANAGER = ServerManager(brain)
        elif _MANAGER is not None and brain is not None and _MANAGER.brain is None:
            _MANAGER.brain = brain
        if _MANAGER is None:
            raise RuntimeError("ServerManager не инициализирован (нужен brain)")
        return _MANAGER


def create_server_manager(brain) -> ServerManager:
    return ServerManager(brain)
