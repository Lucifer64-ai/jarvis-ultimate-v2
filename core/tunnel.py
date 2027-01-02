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
        self._named_run = False
        self._quick_run = False
        self._named_monitor_started = False
        self._start_lock = threading.Lock()

    @staticmethod
    def _named_config():
        token = str(os.environ.get("CLOUDFLARE_TUNNEL_TOKEN") or "").strip()
        ws_host = str(os.environ.get("CLOUDFLARE_TUNNEL_WS_HOSTNAME") or "").strip()
        api_host = str(os.environ.get("CLOUDFLARE_TUNNEL_API_HOSTNAME") or "").strip()
        ws_host = re.sub(r"^[a-z]+://", "", ws_host, flags=re.IGNORECASE).strip("/")
        api_host = re.sub(r"^[a-z]+://", "", api_host, flags=re.IGNORECASE).strip("/")
        if token and ws_host and api_host:
            return token, ws_host, api_host
        return None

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

    def _start_named_process(self, token: str):
        exe = find_cloudflared()
        if not exe:
            self._errors["named"] = "cloudflared.exe не найден в сборке"
            return None
        cmd = [exe, "tunnel", "--no-autoupdate", "--protocol", "http2", "run", "--token", token]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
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

        def _reader():
            tail = []
            try:
                for line in proc.stdout:
                    tail.append(line.rstrip())
                    if len(tail) > 40:
                        tail.pop(0)
            except Exception:
                pass

        threading.Thread(target=_reader, name="cloudflared-named", daemon=True).start()
        time.sleep(1.8)
        if proc.poll() is not None:
            self._errors["named"] = f"cloudflared завершился (код {proc.returncode})"
            return None
        return proc

    def _monitor_named(self, token: str):
        while getattr(self, "_named_run", False):
            time.sleep(8)
            if not getattr(self, "_named_run", False):
                break
            p = self._procs.get("ws")
            if p is not None and p.poll() is not None:
                self._log("warning", "Именованный Cloudflare Tunnel остановился — перезапускаю")
                try:
                    newp = self._start_named_process(token)
                    if newp is not None:
                        with self._lock:
                            self._procs["ws"] = newp
                            self._procs["api"] = newp
                            self._errors.pop("named", None)
                except Exception as e:
                    self._errors["named"] = str(e)

    def _monitor_quick(self):
        while getattr(self, "_quick_run", False):
            time.sleep(6)
            if not getattr(self, "_quick_run", False):
                break
            with self._lock:
                for key in ("ws", "api"):
                    p = self._procs.get(key)
                    if p is not None and p.poll() is not None:
                        self._procs.pop(key, None)
                        self._urls.pop(key, None)
                        self._errors[key] = "Туннель остановился — создайте новый QR-код"
                        try:
                            self._log("warning", "Туннель %s остановился — создайте новый QR", key)
                        except Exception:
                            pass

    def _start_named(self, token: str, ws_host: str, api_host: str) -> Dict:
        self.stop()
        proc = self._start_named_process(token)
        if proc is None:
            return {
                "status": "error",
                "ws_url": None,
                "api_url": None,
                "host": None,
                "port": None,
                "tls": False,
                "errors": dict(self._errors),
            }
        with self._lock:
            self._procs["ws"] = proc
            self._procs["api"] = proc
            self._urls["ws"] = f"https://{ws_host}"
            self._urls["api"] = f"https://{api_host}"
        self._named_run = True
        if not self._named_monitor_started:
            self._named_monitor_started = True
            threading.Thread(target=self._monitor_named, args=(token,), name="named-tunnel-monitor", daemon=True).start()
        self._log("info", "Именованный туннель запущен: %s / %s", ws_host, api_host)
        return {
            "status": "ok",
            "ws_url": f"wss://{ws_host}",
            "api_url": f"https://{api_host}",
            "host": ws_host,
            "port": 443,
            "tls": True,
            "errors": {},
            "stable": True,
        }

    def _current_running_result(self) -> Optional[Dict]:
        with self._lock:
            ws_proc = self._procs.get("ws")
            api_proc = self._procs.get("api")
            ws = self._urls.get("ws") if ws_proc is not None and ws_proc.poll() is None else None
            api = self._urls.get("api") if api_proc is not None and api_proc.poll() is None else None
        if ws and api:
            return {
                "status": "ok",
                "ws_url": ws.replace("https://", "wss://").rstrip("/"),
                "api_url": api.rstrip("/"),
                "host": ws.replace("https://", "").strip("/"),
                "port": 443,
                "tls": True,
                "errors": {},
                "stable": bool(self._named_run),
            }
        return None

    def start(self, ws_port: int = 8765, api_port: int = 8080) -> Dict:
        """Поднять туннели (или вернуть уже работающие): именованный или Quick Tunnel."""
        with self._start_lock:
            existing = self._current_running_result()
            if existing is not None:
                return existing
            return self._start_locked(ws_port, api_port)

    def _start_locked(self, ws_port: int = 8765, api_port: int = 8080) -> Dict:
        named = self._named_config()
        if named:
            try:
                return self._start_named(*named)
            except Exception as e:
                self._errors["named"] = str(e)
                return {
                    "status": "error", "ws_url": None, "api_url": None,
                    "host": None, "port": None, "tls": False,
                    "errors": dict(self._errors),
                }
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
        if ws_https:
            self._quick_run = True
            threading.Thread(target=self._monitor_quick, name="quick-tunnel-monitor", daemon=True).start()
        return out

    def stop(self):
        self._named_run = False
        self._quick_run = False
        self._named_monitor_started = False
        with self._lock:
            procs = list({id(p): p for p in self._procs.values()}.values())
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
            "stable": bool(getattr(self, "_named_run", False)) or bool(ws and ws == api),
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
