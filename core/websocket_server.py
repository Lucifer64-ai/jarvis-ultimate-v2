"""
JARVIS WebSocket Server - Сервер для мобильного приложения
Постоянное подключение с телефона (QR-код + долгоживущий токен),
push-уведомления («доклад о запуске»), история задач.
"""

import asyncio
import json
import secrets
import ssl
import time
from datetime import datetime, timedelta
from collections import deque
from pathlib import Path
from typing import Dict, Optional, Set

import websockets


class JarvisWebSocketServer:
    """WebSocket сервер для связи с мобильным приложением."""

    def __init__(self, brain, host="0.0.0.0", port=8765):
        self.brain = brain
        self.logger = brain.logger
        self.host = host
        self.port = port

        # Подключённые клиенты
        self.connected_clients: Set = set()
        self.client_info: Dict = {}  # websocket -> {device_name, connected_at, authenticated}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._auth_failures: Dict[str, list] = {}

        # Сервер
        self.server = None
        self.running = False
        self.command_log = deque(maxlen=100)

        # Долгоживущие токены устройств (постоянное переподключение без QR)
        self.devices_file = Path("data/mobile_devices.json")
        self.devices: Dict[str, Dict] = self._load_devices()

        self.logger.info(f"WebSocket сервер инициализирован: {host}:{port}")

    # ---------------------------------------------------------- device tokens
    def _load_devices(self) -> Dict:
        if self.devices_file.exists():
            try:
                return json.loads(self.devices_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_devices(self):
        try:
            self.devices_file.parent.mkdir(exist_ok=True)
            self.devices_file.write_text(
                json.dumps(self.devices, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    def issue_device_token(self, device_name: str = "Mobile") -> str:
        """Выдать долгоживущий токен для устройства (переподключение без QR)."""
        token = secrets.token_hex(24)
        self.devices[token] = {
            "id": secrets.token_hex(4),
            "device_name": device_name,
            "created": datetime.now().isoformat(),
            "expires": (datetime.now() + timedelta(days=365)).isoformat(),
            "approved": True,
        }
        self._save_devices()
        return token

    def _ensure_device_ids(self):
        changed = False
        for token, data in list(self.devices.items()):
            if isinstance(data, dict) and not data.get("id"):
                data["id"] = secrets.token_hex(4)
                changed = True
        if changed:
            self._save_devices()

    def list_devices(self):
        """Список доверенных устройств (для окна «Безопасность»)."""
        self._ensure_device_ids()
        out = []
        for token, data in list(self.devices.items()):
            try:
                if datetime.now() > datetime.fromisoformat(data.get("expires", "2000-01-01T00:00:00")):
                    continue
            except Exception:
                pass
            out.append({
                "id": data.get("id", token[:8]),
                "device_name": data.get("device_name", "Mobile"),
                "created": data.get("created", ""),
                "expires": data.get("expires", ""),
                "token_preview": token[:8] + "…",
            })
        return sorted(out, key=lambda x: x.get("created", ""), reverse=True)

    def _kick_token_clients(self, token: str):
        try:
            loop = self._loop
            if loop is None:
                return
            for ws, info in list(self.client_info.items()):
                if info.get("token") == token:
                    info["authenticated"] = False
                    try:
                        asyncio.run_coroutine_threadsafe(
                            ws.close(code=4001, reason="device revoked"), loop
                        )
                    except Exception:
                        pass
        except Exception:
            pass

    def revoke_device(self, device_id: str) -> bool:
        """Отозвать доверенное устройство по id (или префиксу токена)."""
        self._ensure_device_ids()
        target = None
        for token, data in list(self.devices.items()):
            if data.get("id") == device_id or (device_id and token.startswith(device_id)):
                target = token
                break
        if not target:
            return False
        self.devices.pop(target, None)
        self._save_devices()
        self._kick_token_clients(target)
        self.logger.info(f"Устройство отозвано: {device_id}")
        return True

    def revoke_all_devices(self) -> int:
        self._ensure_device_ids()
        tokens = list(self.devices.keys())
        self.devices.clear()
        self._save_devices()
        for t in tokens:
            self._kick_token_clients(t)
        self.logger.info(f"Отозваны все устройства: {len(tokens)}")
        return len(tokens)

    def active_connections(self):
        out = []
        try:
            for ws, info in list(self.client_info.items()):
                out.append({
                    "device_name": info.get("device_name", "Unknown"),
                    "address": str(info.get("address", "")),
                    "authenticated": bool(info.get("authenticated")),
                    "connected_at": info.get("connected_at", ""),
                })
        except Exception:
            pass
        return out

    @staticmethod
    def _generate_pair_code() -> str:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        return "".join(secrets.choice(alphabet) for _ in range(5))

    @staticmethod
    def _extract_ip(address) -> str:
        """IP клиента без порта (для rate-limit по адресу, а не по соединению)."""
        if isinstance(address, (tuple, list)) and address:
            return str(address[0])
        text = str(address or "").strip()
        if text.startswith("(") and text.endswith(")"):
            text = text[1:-1]
        parts = [p.strip().strip("'\"") for p in text.split(",")]
        if parts and parts[0]:
            return parts[0]
        return "unknown"

    async def _request_device_approval(self, device_name: str, code: str, client_address) -> bool:
        handler = getattr(self.brain, "request_device_approval", None)
        if handler is None:
            self.logger.warning("Подтверждение устройства: UI недоступен — отклонено")
            return False
        try:
            loop = asyncio.get_running_loop()
            approved = await asyncio.wait_for(
                loop.run_in_executor(None, handler, device_name, code, str(client_address)),
                timeout=120,
            )
            return bool(approved)
        except asyncio.TimeoutError:
            self.logger.warning("Подтверждение устройства: таймаут ожидания")
            return False
        except Exception as e:
            self.logger.error(f"Ошибка подтверждения устройства: {e}")
            return False

    def validate_device_token(self, token: str) -> Optional[Dict]:
        """Проверить долгоживущий токен."""
        if not token:
            return None
        data = self.devices.get(token)
        if not data:
            return None
        # Старые токены, выданные до Steam Guard (без approved), не считаем доверенными
        if not data.get("approved"):
            return None
        try:
            if datetime.now() > datetime.fromisoformat(data.get("expires", "2000-01-01T00:00:00")):
                self.devices.pop(token, None)
                self._save_devices()
                return None
        except Exception:
            pass
        return data

    async def start(self):
        """Запуск WebSocket сервера."""
        try:
            ssl_context = None
            if getattr(self.brain.config, "websocket_tls_enabled", False):
                cert = self.brain.config.websocket_tls_cert
                key = self.brain.config.websocket_tls_key
                if not cert or not key:
                    raise RuntimeError("WEBSOCKET_TLS_CERT и WEBSOCKET_TLS_KEY обязательны")
                ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ssl_context.load_cert_chain(cert, key)

            self._loop = asyncio.get_running_loop()
            self.server = await websockets.serve(
                self.handle_client,
                self.host,
                self.port,
                ssl=ssl_context,
                ping_interval=20,      # keep-alive для «постоянного подключения»
                ping_timeout=30,
            )
            self.running = True
            self.logger.info(f"✅ WebSocket сервер запущен на {self.host}:{self.port}")

            # Держим сервер запущенным
            await self.server.wait_closed()

        except Exception as e:
            self.logger.error(f"Ошибка запуска WebSocket сервера: {e}")
            self.running = False

    async def stop(self):
        """Остановка сервера."""
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            self.running = False
            self.logger.info("WebSocket сервер остановлен")

    async def handle_client(self, websocket, path=None):
        """Обработка подключений клиентов."""
        client_address = websocket.remote_address
        self.logger.info(f"📱 Новое подключение от {client_address}")

        self.connected_clients.add(websocket)
        self.client_info[websocket] = {
            "device_name": "Unknown",
            "address": str(client_address),
            "ip": self._extract_ip(client_address),
            "authenticated": False,
            "connected_at": datetime.now().isoformat()
        }

        try:
            # Отправляем приветствие
            await websocket.send(json.dumps({
                "type": "welcome",
                "message": "Добро пожаловать в JARVIS!",
                "timestamp": datetime.now().isoformat()
            }))

            # Слушаем сообщения; неавторизованные соединения закрываем через 60 сек,
            # даже если клиент молчит (таймаут работает и без входящих сообщений).
            _connected_at = time.time()
            while True:
                if not self.client_info.get(websocket, {}).get("authenticated"):
                    remaining = 60.0 - (time.time() - _connected_at)
                    if remaining <= 0:
                        try:
                            await websocket.send(json.dumps({
                                "type": "auth_error",
                                "message": "Таймаут авторизации (60 сек)",
                            }))
                        except Exception:
                            pass
                        break
                    try:
                        message = await asyncio.wait_for(websocket.recv(), timeout=remaining)
                    except asyncio.TimeoutError:
                        try:
                            await websocket.send(json.dumps({
                                "type": "auth_error",
                                "message": "Таймаут авторизации (60 сек)",
                            }))
                        except Exception:
                            pass
                        break
                else:
                    message = await websocket.recv()
                await self.process_message(websocket, message)

        except websockets.exceptions.ConnectionClosed:
            self.logger.info(f"📱 Клиент {client_address} отключился")
        except Exception as e:
            self.logger.error(f"Ошибка обработки клиента: {e}")
        finally:
            self.connected_clients.discard(websocket)
            self.client_info.pop(websocket, None)

    async def process_message(self, websocket, message):
        """Обработка входящего сообщения."""
        try:
            data = json.loads(message)
            msg_type = data.get("type")

            self.logger.info(f"📨 Получено сообщение: {msg_type}")

            if msg_type == "auth":
                # Авторизация: одноразовый QR-токен ИЛИ долгоживущий токен устройства
                if not hasattr(self, "_auth_failures"):
                    self._auth_failures = {}
                _info = self.client_info.get(websocket, {})
                _ip = str(_info.get("ip") or self._extract_ip(_info.get("address")) or "unknown")
                _now = time.time()
                _fails = [t for t in self._auth_failures.get(_ip, []) if _now - t < 300]
                self._auth_failures[_ip] = _fails
                if len(_fails) >= 8:
                    self.logger.warning(f"Слишком много неудачных попыток авторизации с {_ip}")
                    await websocket.send(json.dumps({
                        "type": "auth_error",
                        "message": "Слишком много попыток. Подождите 5 минут.",
                    }))
                    try:
                        await websocket.close(code=4003, reason="too many auth failures")
                    except Exception:
                        pass
                    return
                token = data.get("token")
                device = self.validate_device_token(token)
                reused_token = token if device is not None else None
                result = None
                if device is not None:
                    self.client_info[websocket]["device_name"] = (
                        device.get("device_name") or data.get("device_name") or "Mobile"
                    )
                    self.client_info[websocket]["authenticated"] = True
                    self.client_info[websocket]["token"] = token
                    result = {"status": "ok", "device_name": self.client_info[websocket]["device_name"]}
                elif getattr(self.brain, "qr_connection", None) is not None:
                    qr_result = self.brain.qr_connection.validate_token(token)
                    if qr_result.get("status") == "ok":
                        device_name = qr_result.get("device_name") or data.get("device_name") or "Mobile"
                        require_approval = True
                        try:
                            require_approval = bool(self.brain.config.get("mobile.require_approval", True))
                        except Exception:
                            require_approval = True
                        approved = True
                        if require_approval:
                            # Steam Guard-стиль: код показывается на ПК и на телефоне
                            code = self._generate_pair_code()
                            try:
                                await websocket.send(json.dumps({
                                    "type": "auth_pending",
                                    "message": "Подтвердите подключение на компьютере JARVIS",
                                    "code": code,
                                    "device_name": device_name,
                                }))
                            except Exception:
                                pass
                            _addr = self.client_info.get(websocket, {}).get("address") or getattr(websocket, "remote_address", "")
                            try:
                                self.logger.info(f"🛡 Steam Guard: запрос подтверждения {device_name} ({_addr}), код {code}")
                            except Exception:
                                pass
                            approved = await self._request_device_approval(device_name, code, _addr)
                            if approved:
                                self.logger.info(f"✅ Устройство подтверждено: {device_name} (код {code})")
                            else:
                                self.logger.warning(f"❌ Подключение устройства отклонено: {device_name} (код {code})")
                        if approved:
                            self.client_info[websocket]["device_name"] = device_name
                            self.client_info[websocket]["authenticated"] = True
                            result = {"status": "ok", "device_name": device_name}
                        else:
                            result = {"status": "error", "message": "Подключение отклонено на компьютере JARVIS"}
                    else:
                        result = qr_result
                else:
                    result = {"status": "error", "message": "Неверный токен"}

                if result["status"] == "ok":
                    # Доверенное устройство переподключается по тому же токену;
                    # новый долгоживущий токен выдаём только после QR + Steam Guard.
                    if reused_token:
                        persistent = reused_token
                    else:
                        persistent = self.issue_device_token(
                            self.client_info[websocket].get("device_name", "Mobile")
                        )
                    self.client_info[websocket]["token"] = persistent
                    await websocket.send(json.dumps({
                        "type": "auth_success",
                        "message": "Авторизация успешна",
                        "device_token": persistent,
                        "device_name": self.client_info[websocket].get("device_name", "Mobile"),
                    }))
                else:
                    try:
                        self._auth_failures.setdefault(_ip, []).append(time.time())
                    except Exception:
                        pass
                    await websocket.send(json.dumps({
                        "type": "auth_error",
                        "message": result.get("message", "Авторизация не удалась")
                    }))
                    return
                try:
                    self._auth_failures.pop(_ip, None)
                except Exception:
                    pass
                return

            if msg_type in ("command", "get_status", "get_logs", "clear_logs", "get_tasks"):
                if not self.client_info[websocket].get("authenticated"):
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": "Требуется авторизация"
                    }))
                    return

            if msg_type == "ping":
                await websocket.send(json.dumps({"type": "pong",
                                                 "timestamp": datetime.now().isoformat()}))
                return

            if msg_type == "command":
                # Выполнение команды
                command_text = data.get("text", "")
                self.logger.info(f"🎯 Команда от мобильного: {command_text}")

                # Выполняем команду через brain
                result = self.brain.process_command(command_text)
                self.command_log.append({
                    "timestamp": datetime.now().isoformat(),
                    "device": self.client_info[websocket].get("device_name", "Unknown"),
                    "command": command_text,
                    "status": result.get("status", "ok") if isinstance(result, dict) else "ok",
                })

                await websocket.send(json.dumps({
                    "type": "command_result",
                    "request": command_text,
                    "result": result,
                    "timestamp": datetime.now().isoformat()
                }))

            elif msg_type == "get_tasks":
                store = getattr(self.brain, "task_store", None)
                tasks = store.list(limit=int(data.get("limit", 50))) if store else []
                await websocket.send(json.dumps({"type": "tasks", "tasks": tasks}))

            elif msg_type == "get_status":
                # Получение статуса системы
                import psutil

                status = {
                    "cpu": psutil.cpu_percent(),
                    "ram": psutil.virtual_memory().percent,
                    "network": self._get_network_speed(),
                    "uptime": self._get_uptime(),
                    "processes": len(psutil.pids())
                }

                await websocket.send(json.dumps({
                    "type": "status",
                    "data": status,
                    "timestamp": datetime.now().isoformat()
                }))

            elif msg_type == "get_logs":
                # Получение логов
                logs = self._get_recent_logs()

                await websocket.send(json.dumps({
                    "type": "logs_history",
                    "logs": logs
                }))

            elif msg_type == "clear_logs":
                self.command_log.clear()
                await websocket.send(json.dumps({
                    "type": "logs_history",
                    "logs": []
                }))

            else:
                await websocket.send(json.dumps({
                    "type": "error",
                    "message": f"Неизвестный тип сообщения: {msg_type}"
                }))

        except json.JSONDecodeError:
            await websocket.send(json.dumps({
                "type": "error",
                "message": "Неверный формат JSON"
            }))
        except Exception as e:
            self.logger.error(f"Ошибка обработки сообщения: {e}")
            await websocket.send(json.dumps({
                "type": "error",
                "message": str(e)
            }))

    def _get_network_speed(self) -> str:
        """Получение скорости сети."""
        try:
            import speedtest
            st = speedtest.Speedtest()
            download = st.download() / 1_000_000  # Mbps
            return f"{download:.1f} Mbps"
        except Exception:
            return "N/A"

    def _get_uptime(self) -> str:
        """Получение времени работы системы."""
        import psutil
        boot_time = psutil.boot_time()
        uptime_seconds = int(datetime.now().timestamp() - boot_time)
        hours = uptime_seconds // 3600
        minutes = (uptime_seconds % 3600) // 60
        seconds = uptime_seconds % 60
        return f"{hours}:{minutes:02d}:{seconds:02d}"

    def _get_recent_logs(self, limit=50) -> list:
        """Получение последних команд из памяти сервера."""
        return list(self.command_log)[-limit:]

    async def broadcast(self, message: dict, authenticated_only: bool = False):
        """Отправка сообщения всем подключённым клиентам."""
        clients = [
            c for c in self.connected_clients
            if not authenticated_only or self.client_info.get(c, {}).get("authenticated")
        ]
        if clients:
            await asyncio.gather(
                *[client.send(json.dumps(message)) for client in clients],
                return_exceptions=True
            )

    async def _push_event_async(self, message: dict):
        await self.broadcast(message, authenticated_only=True)

    def push_event(self, message: dict) -> Dict:
        """Отправить событие на телефон из любого потока (thread-safe)."""
        loop = self._loop
        payload = dict(message)
        payload.setdefault("timestamp", datetime.now().isoformat())
        if loop is None or not loop.is_running() or not self.connected_clients:
            return {"status": "skipped", "reason": "нет подключённых клиентов"}
        try:
            asyncio.run_coroutine_threadsafe(self._push_event_async(payload), loop)
            return {"status": "ok"}
        except Exception as e:
            self.logger.debug(f"push_event fail: {e}")
            return {"status": "error", "message": str(e)}

    def push_notification(self, title: str, message: str, kind: str = "info",
                          data: Optional[Dict] = None) -> Dict:
        """Отправить push-уведомление на телефон («доклад»)."""
        return self.push_event({
            "type": "notify",
            "title": title,
            "message": message,
            "kind": kind,
            "data": data or {},
        })


def create_websocket_server(brain, host="0.0.0.0", port=8765):
    """Фабричная функция."""
    return JarvisWebSocketServer(brain, host, port)
