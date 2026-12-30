"""
Удалённый доступ к JARVIS через Cloudflare Quick Tunnel (cloudflared).

Позволяет телефону подключаться к ПК из любой сети (не только по домашнему Wi-Fi):
- на ПК запускается локальный сервер JARVIS (WebSocket 8765 + API 8080);
- облачный туннель Cloudflare даёт публичные HTTPS/WSS-адреса без настройки
  роутера, проброса портов и без прав администратора;
- телефон подключается к выданным адресам через интернет (нужен интернет на ПК).
"""

import atexit
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Dict, Optional

_URL_RE = re.compile(r"https://[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.trycloudflare\.com", re.IGNORECASE)
_RESERVED_TUNNEL_SUBDOMAINS = {"api", "www"}


def extract_tunnel_url(line: str) -> Optional[str]:
    """Извлечь публичный URL Quick Tunnel из строки лога cloudflared.

    cloudflared также печатает служебный адрес https://api.trycloudflare.com,
    который нельзя использовать как адрес туннеля — иначе QR-код и телефон
    получают нерабочий URL и подключение падает с ошибкой WebSocket.
    """
    for match in _URL_RE.finditer(str(line or "")):
        url = match.group(0).rstrip("/.").lower()
        host = url.split("://", 1)[-1]
        subdomain = host.split(".", 1)[0]
        if not subdomain or subdomain in _RESERVED_TUNNEL_SUBDOMAINS:
            continue
        return url
    return None


def find_cloudflared() -> Optional[str]:
    """Найти cloudflared.exe рядом с приложением/в _MEIPASS/в PATH."""
    roots = []
    try:
        roots.append(Path.cwd())
    except Exception:
        pass
    try:
        roots.append(Path(__file__).resolve().parent.parent)
    except Exception:
        pass
    try:
        if getattr(sys, "frozen", False):
            roots.append(Path(sys.executable).resolve().parent)
            if getattr(sys, "_MEIPASS", None):
                roots.append(Path(sys._MEIPASS))
    except Exception:
        pass
    names = ("cloudflared.exe", "cloudflared") if os.name == "nt" else ("cloudflared", "cloudflared.exe")
    for root in roots:
        for sub in ("tools", os.path.join("_internal", "tools"), ""):
            for name in names:
                try:
                    cand = Path(root) / sub / name if sub else Path(root) / name
                    if cand.is_file():
                        return str(cand)
                except Exception:
                    continue
    return shutil.which("cloudflared")


class TunnelManager:
    """Управляет процессами cloudflared для WebSocket и HTTP API."""

    def __init__(self, brain=None):
        self.brain = brain
        self.logger = getattr(brain, "logger", None)
        self._lock = threading.Lock()
        self._procs: Dict[str, subprocess.Popen] = {}
        self._urls: Dict[str, str] = {}
        self._errors: Dict[str, str] = {}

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

    def _is_alive(self, key: str) -> bool:
        p = self._procs.get(key)
        return p is not None and p.poll() is None and bool(self._urls.get(key))

    def _start_one(self, key: str, local_port: int, timeout: float = 40.0) -> Optional[str]:
        with self._lock:
            if self._is_alive(key):
                return self._urls.get(key)
        exe = find_cloudflared()
        if not exe:
            self._errors[key] = "cloudflared.exe не найден в сборке"
            self._log("warning", "Туннель: cloudflared не найден (%s)", key)
            return None
        try:
            cmd = [
                exe, "tunnel",
                "--url", f"http://127.0.0.1:{int(local_port)}",
                "--no-autoupdate",
                "--protocol", "http2",
            ]
            creationflags = 0
            if os.name == "nt":
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=creationflags,
            )
        except Exception as e:
            self._errors[key] = f"Не удалось запустить cloudflared: {e}"
            self._log("warning", "Туннель: ошибка запуска cloudflared: %s", e)
            return None

        found = {"url": None}
        tail = []

        def _reader():
            try:
                for line in proc.stdout:
                    tail.append(line.rstrip())
                    if len(tail) > 40:
                        tail.pop(0)
                    url = extract_tunnel_url(line)
                    if url and found["url"] is None:
                        found["url"] = url
            except Exception:
                pass

        threading.Thread(target=_reader, name=f"cloudflared-{key}", daemon=True).start()

        deadline = time.time() + timeout
        while time.time() < deadline and found["url"] is None:
            if proc.poll() is not None:
                break
            time.sleep(0.15)

        url = found["url"]
        if not url:
            self._errors[key] = "Не удалось получить URL туннеля (нет интернета или Cloudflare недоступен)"
            self._log("warning", "Туннель %s: URL не получен. Лог: %s", key, " | ".join(tail[-6:]))
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            return None

        with self._lock:
            self._procs[key] = proc
            self._urls[key] = url
            self._errors.pop(key, None)
        self._log("info", "Туннель %s готов: %s -> 127.0.0.1:%s", key, url, local_port)
        return url

    def start(self, ws_port: int = 8765, api_port: int = 8080) -> Dict:
        """Поднять оба туннеля (WebSocket и HTTP API) параллельно."""
        results: Dict[str, Optional[str]] = {"ws": None, "api": None}
        threads = [
            threading.Thread(
                target=lambda: results.__setitem__("ws", self._start_one("ws", ws_port)),
                daemon=True,
            ),
            threading.Thread(
                target=lambda: results.__setitem__("api", self._start_one("api", api_port)),
                daemon=True,
            ),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=55)
        ws_https = results.get("ws")
        api_https = results.get("api")
        if ws_https:
            ws_url = ws_https.replace("https://", "wss://").rstrip("/")
            host = ws_https.replace("https://", "").strip("/")
        else:
            ws_url = None
            host = None
        out = {
            "status": "ok" if ws_https else "error",
            "ws_url": ws_url,
            "api_url": api_https.rstrip("/") if api_https else None,
            "host": host,
            "port": 443 if ws_https else None,
            "tls": bool(ws_https),
            "errors": dict(self._errors),
        }
        return out

    def stop(self):
        with self._lock:
            procs = list(self._procs.values())
            self._procs.clear()
            self._urls.clear()
            self._errors.clear()
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass
        for p in procs:
            try:
                p.wait(timeout=3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass

    def state(self) -> Dict:
        with self._lock:
            ws = self._urls.get("ws") if self._is_alive("ws") else None
            api = self._urls.get("api") if self._is_alive("api") else None
            errors = dict(self._errors)
        return {
            "running": bool(ws),
            "host": ws.replace("https://", "").strip("/") if ws else None,
            "ws_url": ws.replace("https://", "wss://").rstrip("/") if ws else None,
            "api_url": api.rstrip("/") if api else None,
            "errors": errors,
        }


_MANAGER: Optional[TunnelManager] = None
_MANAGER_LOCK = threading.Lock()


def get_tunnel_manager(brain=None) -> TunnelManager:
    global _MANAGER
    with _MANAGER_LOCK:
        if _MANAGER is None:
            _MANAGER = TunnelManager(brain)
            atexit.register(stop_all_tunnels)
        elif brain is not None and _MANAGER.brain is None:
            _MANAGER.brain = brain
            _MANAGER.logger = getattr(brain, "logger", None)
        return _MANAGER


def stop_all_tunnels():
    global _MANAGER
    try:
        if _MANAGER is not None:
            _MANAGER.stop()
    except Exception:
        pass
