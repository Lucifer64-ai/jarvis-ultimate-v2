"""
JARVIS QR Connection - Подключение через QR-код
Генерирует QR-код для быстрого подключения с телефона
"""

import qrcode
import json
import uuid
import time
from typing import Dict, Optional
from pathlib import Path


class QRConnectionManager:
    """Менеджер QR-подключения."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        # Настройки
        self.server_ip = self._get_local_ip()
        self.server_port = brain.config.websocket_port
        self.tls_enabled = brain.config.websocket_tls_enabled
        self.auth_tokens = {}  # token -> {created_at, expires_at, device_name}
        self.qr_codes_dir = Path("assets/qr_codes")
        self.qr_codes_dir.mkdir(parents=True, exist_ok=True)

        self.logger.info(f"QR Connection Manager инициализирован. IP: {self.server_ip}")

    def candidate_ips(self):
        """Кандидаты IP для подключения: LAN (192.168/10/172.16) и Tailscale (100.64/10).

        IP активного интерфейса (default route) ставится первым, чтобы не выбрать
        случайно виртуальный адаптер/Hyper-V/VPN при нескольких сетевых картах.
        """
        import socket
        ips = []
        preferred = []
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.connect(("8.8.8.8", 80))
            pref_ip = sock.getsockname()[0]
            sock.close()
            preferred.append(pref_ip)
            ips.append(pref_ip)
        except Exception:
            pass
        try:
            for res in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ips.append(res[4][0])
        except Exception:
            pass
        # Tailscale IP (100.x), если установлен Tailscale
        try:
            import shutil as _sh
            import subprocess as _sp
            candidates = [_sh.which("tailscale"), _sh.which("tailscale.exe"),
                          r"C:\Program Files\Tailscale\tailscale.exe"]
            for exe in candidates:
                if not exe:
                    continue
                try:
                    r = _sp.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=3)
                    for line in (r.stdout or "").splitlines():
                        if line.strip():
                            ips.append(line.strip())
                    if r.stdout and r.stdout.strip():
                        break
                except Exception:
                    continue
        except Exception:
            pass

        def _valid(ip: str) -> bool:
            try:
                parts = [int(x) for x in ip.split(".")]
                if len(parts) != 4:
                    return False
                a, b = parts[0], parts[1]
                if a == 127 or (a == 169 and b == 254):
                    return False
                return (
                    (a == 192 and b == 168)
                    or a == 10
                    or (a == 172 and 16 <= b <= 31)
                    or (a == 100 and 64 <= b <= 127)
                )
            except Exception:
                return False

        def _score(ip: str) -> int:
            if ip.startswith("192.168."):
                return 0
            if ip.startswith("10."):
                return 1
            if ip.startswith("172."):
                return 2
            if ip.startswith("100."):
                return 5
            return 9

        uniq = []
        for ip in ips:
            if _valid(ip) and ip not in uniq:
                uniq.append(ip)
        pref = [p for p in preferred if p in uniq]
        uniq.sort(key=lambda x: (0 if x in pref else 1, _score(x), x))
        return uniq

    def ip_labels(self):
        """Подписи IP с именами сетевых адаптеров: {ip: 'Wi-Fi (Wi-Fi/LAN)'}."""
        labels = {}
        try:
            import psutil
            for iface, addrs in psutil.net_if_addrs().items():
                for addr in addrs:
                    ip = getattr(addr, "address", None)
                    if ip and ":" not in ip:
                        labels.setdefault(ip, iface)
        except Exception:
            pass
        return labels

    def _get_local_ip(self) -> str:
        """Лучший локальный IP (предпочитает Wi-Fi/LAN 192.168.x.x, а не VPN)."""
        cands = self.candidate_ips()
        return cands[0] if cands else "127.0.0.1"

    def generate_connection_qr(self, device_name: str = "Mobile", server_ip: Optional[str] = None,
                               server_port: Optional[int] = None, tls: Optional[bool] = None,
                               ws_url: Optional[str] = None, api_url: Optional[str] = None) -> Dict:
        """Генерация QR-кода для подключения (локально, Tailscale или через туннель)."""
        try:
            # Генерируем токен авторизации
            token = str(uuid.uuid4())
            expires_at = int(time.time()) + 300  # 5 минут

            # Сохраняем токен
            self.auth_tokens[token] = {
                "created_at": int(time.time()),
                "expires_at": expires_at,
                "device_name": device_name,
                "used": False
            }

            host = server_ip or self.server_ip
            port = int(server_port if server_port is not None else self.server_port)
            tls_flag = bool(self.tls_enabled if tls is None else tls)

            # Формируем данные для QR
            qr_data = {
                "type": "jarvis_connection",
                "version": "1.1",
                "server_ip": host,
                "server_port": port,
                "auth_token": token,
                "expires_at": expires_at,
                "device_name": device_name,
                "tls": tls_flag
            }
            if ws_url:
                qr_data["ws_url"] = str(ws_url)
            if api_url:
                qr_data["api_url"] = str(api_url)

            # Генерируем QR-код
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(json.dumps(qr_data))
            qr.make(fit=True)

            # Сохраняем QR-код
            img = qr.make_image(fill_color="black", back_color="white")
            qr_path = self.qr_codes_dir / f"connection_{token[:8]}.png"
            img.save(qr_path)

            self.logger.info(f"QR-код сгенерирован: {qr_path}")

            server_url = ws_url or f"{'wss' if tls_flag else 'ws'}://{host}:{port}"
            return {
                "status": "ok",
                "qr_path": str(qr_path),
                "qr_data": qr_data,
                "auth_token": token,
                "expires_at": expires_at,
                "server_url": server_url,
                "message": "QR-код создан. Действителен 5 минут."
            }

        except Exception as e:
            self.logger.error(f"Ошибка генерации QR: {e}")
            return {
                "status": "error",
                "message": f"Ошибка генерации QR-кода: {str(e)}"
            }

    def validate_token(self, token: str) -> Dict:
        """Проверка токена авторизации."""
        if token not in self.auth_tokens:
            return {"status": "error", "message": "Недействительный токен"}

        token_data = self.auth_tokens[token]

        # Проверяем срок действия
        if time.time() > token_data["expires_at"]:
            return {"status": "error", "message": "Токен истёк"}

        # Проверяем использование
        if token_data["used"]:
            return {"status": "error", "message": "Токен уже использован"}

        # Помечаем как использованный
        token_data["used"] = True

        return {
            "status": "ok",
            "device_name": token_data["device_name"],
            "message": "Авторизация успешна"
        }

    def cleanup_expired_tokens(self):
        """Удаление истёкших токенов."""
        current_time = time.time()
        expired = [
            token for token, data in self.auth_tokens.items()
            if current_time > data["expires_at"]
        ]

        for token in expired:
            del self.auth_tokens[token]
            self.logger.info(f"Удалён истёкший токен: {token[:8]}")

    def get_active_connections(self) -> Dict:
        """Получение списка активных подключений."""
        active = [
            {
                "token": token[:8] + "...",
                "device_name": data["device_name"],
                "created_at": data["created_at"],
                "used": data["used"]
            }
            for token, data in self.auth_tokens.items()
            if not data["used"] and time.time() < data["expires_at"]
        ]

        return {
            "status": "ok",
            "active_connections": active,
            "count": len(active)
        }


def create_qr_connection_manager(brain):
    """Фабричная функция."""
    return QRConnectionManager(brain)
