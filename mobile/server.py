"""
API сервер JARVIS для мобильного приложения
"""

import asyncio
import json
import hashlib
import secrets
import time
from typing import Dict, Optional
from datetime import datetime, timedelta
from pathlib import Path

try:
    from aiohttp import web
except ImportError:
    print("Установите: pip install aiohttp")


class MobileServer:
    """HTTP/WebSocket сервер для мобильного приложения."""

    def __init__(self, brain):
        self.brain = brain

        # Чтение из переменных окружения
        self.host = brain.config.mobile_api_host
        self.port = brain.config.mobile_api_port
        self.secret = brain.config.mobile_api_secret

        self._rate_buckets: Dict[str, list] = {}
        self.app = web.Application(middlewares=[self._rate_limit_middleware])
        self.tokens: Dict[str, Dict] = {}
        self.tokens_file = Path("data/api_tokens.json")
        self._load_tokens()
        self._setup_routes()

    @staticmethod
    def _client_ip(request) -> str:
        hdr = request.headers.get("CF-Connecting-IP") or request.headers.get("X-Forwarded-For")
        if hdr:
            return str(hdr).split(",")[0].strip() or "unknown"
        return str(getattr(request, "remote", "") or "unknown")

    @web.middleware
    async def _rate_limit_middleware(self, request, handler):
        """Ограничение частоты HTTP-запросов (особенно важно для доступа через туннель)."""
        try:
            if request.path.startswith("/api/") or request.path.startswith("/ws"):
                ip = self._client_ip(request)
                now = time.time()
                window = 60.0
                limit = 20 if request.path.startswith("/api/auth/") else 120
                bucket = [t for t in self._rate_buckets.get(ip, []) if now - t < window]
                if len(bucket) >= limit:
                    self.brain.logger.warning(f"HTTP API rate-limit: {ip} {request.path}")
                    return web.json_response({"error": "Too Many Requests"}, status=429)
                bucket.append(now)
                self._rate_buckets[ip] = bucket
                if len(self._rate_buckets) > 500:
                    for k in list(self._rate_buckets.keys()):
                        vals = [t for t in self._rate_buckets[k] if now - t < window]
                        if vals:
                            self._rate_buckets[k] = vals
                        else:
                            self._rate_buckets.pop(k, None)
        except Exception:
            pass
        return await handler(request)

    def _load_tokens(self):
        """Загрузка API токенов."""
        if self.tokens_file.exists():
            with open(self.tokens_file, "r") as f:
                self.tokens = json.load(f)

    def _save_tokens(self):
        """Сохранение токенов."""
        self.tokens_file.parent.mkdir(exist_ok=True)
        with open(self.tokens_file, "w") as f:
            json.dump(self.tokens, f, indent=2)

    def _setup_routes(self):
        """Настройка маршрутов."""
        # Прямой вход по логину/паролю отключён: только QR + Steam Guard на ПК.
        self.app.router.add_post("/api/auth/login", self.handle_auth_disabled)
        self.app.router.add_post("/api/auth/register", self.handle_auth_disabled)
        self.app.router.add_get("/api/ping", self.handle_ping)
        self.app.router.add_get("/api/status", self.handle_status)
        self.app.router.add_post("/api/command", self.handle_command)
        self.app.router.add_get("/api/system", self.handle_system_info)
        self.app.router.add_get("/api/devices", self.handle_devices)
        self.app.router.add_post("/api/device/control", self.handle_device_control)
        self.app.router.add_get("/api/sensors", self.handle_sensors)
        self.app.router.add_get("/api/tasks", self.handle_tasks)
        self.app.router.add_post("/api/tasks/clear", self.handle_tasks_clear)
        self.app.router.add_post("/api/notify", self.handle_notify)
        self.app.router.add_get("/ws", self.websocket_handler)

    def _device_from_token(self, token: Optional[str]) -> Optional[str]:
        """Проверка доверенного токена устройства (выдан после QR + Steam Guard)."""
        if not token:
            return None
        ws = getattr(self.brain, "ws_server", None)
        if ws is not None and hasattr(ws, "validate_device_token"):
            dev = ws.validate_device_token(token)
            if dev:
                return dev.get("device_name", "device")
        return None

    def _verify_token(self, request) -> Optional[str]:
        """Доступ к HTTP API только по доверенному токену устройства.

        Одноразовый QR-токен и старые логин/пароль-токены не принимаются:
        иначе можно было бы обойти подтверждение подключения на ПК.
        """
        auth = request.headers.get("Authorization", "")
        token = auth[7:].strip() if auth.startswith("Bearer ") else None
        if not token:
            token = str(request.query.get("token") or "").strip() or None
        return self._device_from_token(token)

    async def handle_auth_disabled(self, request):
        """Прямой вход по логину/паролю отключён (только QR + Steam Guard)."""
        return web.json_response(
            {"error": "Подключение только по QR-коду с подтверждением на ПК JARVIS (Steam Guard)"},
            status=403,
        )

    def _smart_home_devices(self) -> Dict:
        """Устройства умного дома из объекта SmartHome (или legacy-словаря)."""
        sh = getattr(self.brain, "smart_home", None)
        if sh is None:
            return {}
        if isinstance(sh, dict):
            return sh
        try:
            if hasattr(sh, "get_devices"):
                data = sh.get_devices()
                if isinstance(data, dict):
                    devices = data.get("devices")
                    return devices if isinstance(devices, dict) else {}
        except Exception:
            pass
        return {}

    @staticmethod
    def _normalize_devices(devices) -> list:
        out = []
        if isinstance(devices, dict):
            for entity_id, info in devices.items():
                item = {"entity_id": entity_id}
                if isinstance(info, dict):
                    for key in ("state", "attributes", "source", "last_changed"):
                        if key in info:
                            item[key] = info[key]
                else:
                    item["state"] = info
                out.append(item)
        elif isinstance(devices, list):
            out = devices
        return out

    async def handle_ping(self, request):
        """Публичная проверка доступности сервера JARVIS (без секретов)."""
        try:
            from core import __version__ as version
        except Exception:
            version = "unknown"
        return web.json_response({
            "status": "ok",
            "service": "JARVIS Ultimate",
            "version": version,
            "timestamp": datetime.now().isoformat(),
        })

    async def handle_status(self, request):
        """Статус JARVIS."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)

        status = self.brain.get_status()
        return web.json_response(status)

    async def handle_command(self, request):
        """Выполнение голосовой команды."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)

        data = await request.json()
        command = data.get("command") or data.get("text") or ""

        # Выполняем через brain.process_command (единый путь: задачи, LLM, доклады)
        result = self.brain.process_command(command)
        # Доклад о запуске — если это была запускающая команда
        if isinstance(result, dict) and result.get("launch_report"):
            try:
                await self._broadcast_push({
                    "type": "notify",
                    "title": "J.A.R.V.I.S.",
                    "message": result.get("message") or "Задача выполнена",
                    "kind": "launch",
                    "data": result.get("launch_report"),
                })
            except Exception:
                pass
        return web.json_response(result)

    async def handle_tasks(self, request):
        """История запросов/задач."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)
        store = getattr(self.brain, "task_store", None)
        tasks = store.list(limit=int(request.query.get("limit", 50))) if store else []
        return web.json_response({"tasks": tasks, "stats": store.stats() if store else {}})

    async def handle_tasks_clear(self, request):
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)
        store = getattr(self.brain, "task_store", None)
        if not store:
            return web.json_response({"error": "Task store unavailable"}, status=503)
        return web.json_response(store.clear())

    async def handle_notify(self, request):
        """Отправить push-уведомление на подключённые телефоны."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)
        data = await request.json()
        title = data.get("title", "J.A.R.V.I.S.")
        message = data.get("message", "")
        kind = data.get("kind", "info")
        ws = getattr(self.brain, "ws_server", None)
        if ws is not None:
            res = ws.push_notification(title, message, kind=kind, data=data.get("data") or {})
        else:
            res = {"status": "skipped"}
        await self._broadcast_push({"type": "notify", "title": title, "message": message, "kind": kind})
        return web.json_response(res)

    async def handle_system_info(self, request):
        """Информация о системе."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)

        hw = (getattr(self.brain, "modules", {}) or {}).get("hardware")
        if hw is not None and hasattr(hw, "get_full_report"):
            return web.json_response(hw.get_full_report())
        status = self.brain.get_status()
        return web.json_response({"status": status})

    async def handle_devices(self, request):
        """Список устройств умного дома."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)

        sh = getattr(self.brain, "smart_home", None)
        if isinstance(sh, dict) and "home_assistant" in sh:
            ha = sh["home_assistant"]
            devices = await ha.get_states()
            return web.json_response({"devices": devices})

        devices = self._normalize_devices(self._smart_home_devices())
        return web.json_response({
            "devices": devices,
            "message": "" if devices else "Home Assistant не подключен",
        })

    async def handle_device_control(self, request):
        """Управление устройством."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)

        data = await request.json()
        entity_id = data.get("entity_id")
        action = data.get("action")
        if not entity_id or action not in ("on", "off", "toggle"):
            return web.json_response({"error": "Unknown action"}, status=400)

        sh = getattr(self.brain, "smart_home", None)
        if isinstance(sh, dict) and "home_assistant" in sh:
            ha = sh["home_assistant"]
            domain = str(entity_id).split(".")[0]
            service = {"on": "turn_on", "off": "turn_off", "toggle": "toggle"}[action]
            result = await ha.call_service(domain, service, entity_id)
            return web.json_response(result)

        if sh is not None and hasattr(sh, "turn_on"):
            try:
                if action == "on":
                    result = sh.turn_on(entity_id)
                elif action == "off":
                    result = sh.turn_off(entity_id)
                else:
                    result = sh.toggle(entity_id)
                return web.json_response(result if isinstance(result, dict) else {"result": result})
            except Exception as e:
                return web.json_response({"error": str(e)}, status=500)

        return web.json_response({"error": "Home Assistant not connected"}, status=503)

    async def handle_sensors(self, request):
        """Данные датчиков."""
        user = self._verify_token(request)
        if not user:
            return web.json_response({"error": "Unauthorized"}, status=401)

        sh = getattr(self.brain, "smart_home", None)
        if isinstance(sh, dict) and "home_assistant" in sh:
            ha = sh["home_assistant"]
            states = await ha.get_states()
            sensors = [
                s for s in states
                if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("sensor.")
            ]
            return web.json_response({"sensors": sensors})

        devices = self._normalize_devices(self._smart_home_devices())
        sensors = [
            d for d in devices
            if isinstance(d, dict) and str(d.get("entity_id", "")).startswith("sensor.")
        ]
        return web.json_response({"sensors": sensors})

    async def _broadcast_push(self, message: dict):
        """Отправить событие всем подключённым мобильным WebSocket-клиентам."""
        targets = list(getattr(self, "_ws_clients", set()))
        if targets:
            await asyncio.gather(
                *[ws.send_json(message) for ws in targets],
                return_exceptions=True,
            )

    async def websocket_handler(self, request):
        """WebSocket для real-time обновлений: постоянное подключение + push-события."""
        ws = web.WebSocketResponse(heartbeat=25)
        await ws.prepare(request)
        if not hasattr(self, "_ws_clients"):
            self._ws_clients = set()
        self._ws_clients.add(ws)
        # Подключаем мощный сервер к brain для push-уведомлений
        try:
            if getattr(self.brain, "ws_server", None) is None:
                self.brain.ws_server = self
        except Exception:
            pass

        authed = False
        # Авторизация через query (?token=...)
        token_q = request.query.get("token")
        if token_q:
            if self._check_token_value(token_q):
                authed = True
                await ws.send_json({"type": "auth_success", "message": "Авторизация успешна"})

        try:
            async for msg in ws:
                if msg.type == web.WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                    except json.JSONDecodeError:
                        await ws.send_json({"type": "error", "message": "Неверный JSON"})
                        continue

                    mtype = data.get("type")
                    if mtype in ("ping",):
                        await ws.send_json({"type": "pong"})
                    elif mtype == "auth":
                        tok = data.get("token")
                        if self._check_token_value(tok):
                            authed = True
                            await ws.send_json({"type": "auth_success", "message": "Авторизация успешна"})
                        else:
                            await ws.send_json({"type": "auth_error", "message": "Неверный токен"})
                    elif mtype == "command":
                        if not authed:
                            await ws.send_json({"type": "error", "message": "Требуется авторизация"})
                            continue
                        result = self.brain.process_command(data.get("text") or data.get("command", ""))
                        await ws.send_json({"type": "command_result", "result": result})
                    elif mtype == "status":
                        if not authed:
                            await ws.send_json({"type": "error", "message": "Требуется авторизация"})
                            continue
                        await ws.send_json({"type": "status", "data": self.brain.get_status()})
                    elif mtype == "get_tasks":
                        if not authed:
                            await ws.send_json({"type": "error", "message": "Требуется авторизация"})
                            continue
                        store = getattr(self.brain, "task_store", None)
                        await ws.send_json({"type": "tasks",
                                            "tasks": store.list(limit=50) if store else []})
                    else:
                        await ws.send_json({"type": "error", "message": f"Неизвестный тип: {mtype}"})
                elif msg.type == web.WSMsgType.ERROR:
                    self.brain.logger.error(f"WebSocket error: {ws.exception()}")
        finally:
            self._ws_clients.discard(ws)
        return ws

    def _check_token_value(self, token: Optional[str]) -> bool:
        return self._device_from_token(token) is not None

    def push_notification(self, title: str, message: str, kind: str = "info", data: Optional[Dict] = None) -> Dict:
        """Метод-дублёр, чтобы brain.ws_server = MobileServer тоже работал."""
        payload = {"type": "notify", "title": title, "message": message, "kind": kind,
                   "data": data or {}, "timestamp": datetime.now().isoformat()}
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._broadcast_push(payload))
        except RuntimeError:
            loop = getattr(self, "_loop", None)
            if loop is not None and loop.is_running():
                asyncio.run_coroutine_threadsafe(self._broadcast_push(payload), loop)
        return {"status": "ok"}

    def start(self):
        """Запуск сервера (AppRunner — безопасно в фоновом потоке)."""
        import asyncio

        async def _serve():
            self._loop = asyncio.get_running_loop()
            runner = web.AppRunner(self.app)
            await runner.setup()
            try:
                site = web.TCPSite(runner, self.host, self.port)
                await site.start()
                self.brain.logger.info(f"Mobile API сервер запущен на {self.host}:{self.port}")
                while True:
                    await asyncio.sleep(3600)
            finally:
                await runner.cleanup()

        try:
            asyncio.run(_serve())
        except Exception as e:
            try:
                self.brain.logger.error(f"Mobile API сервер не запущен: {e}")
            except Exception:
                pass

    def start_async(self):
        """Запуск в отдельном потоке (без сигналов main-thread)."""
        import threading
        self._loop = None
        thread = threading.Thread(target=self.start, daemon=True)
        thread.start()
