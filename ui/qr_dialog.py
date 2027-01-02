"""Диалог подключения телефона к JARVIS: QR-код, локальная сеть и интернет-туннель."""

import json
import os
import threading

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTextEdit, QVBoxLayout,
)


class QRDialog(QDialog):
    """Показывает QR-код для подключения Android-приложения JARVIS."""

    tunnel_ready = pyqtSignal(object)
    check_result = pyqtSignal(str)

    def __init__(self, brain, parent=None):
        super().__init__(parent)
        self.brain = brain
        self._json = ""
        self._qr_path = ""
        self._remote = None
        self._starting_tunnel = False

        self.setWindowTitle("Подключение телефона — JARVIS")
        self.resize(520, 720)
        self.setStyleSheet("""
            QDialog { background-color: #040b13; color: #e6f5ff; }
            QLabel { color: #dff6ff; }
            QPushButton {
                background-color: rgba(14, 85, 118, 210); color: #f2fcff;
                border: 1px solid rgba(80, 220, 250, 110); border-radius: 9px;
                padding: 8px 12px; font-weight: 700;
            }
            QPushButton:hover { background-color: rgba(24, 128, 170, 235); border-color: #62f4ff; }
            QPushButton:disabled { background-color: #152a38; color: #6a8798; }
            QComboBox {
                background-color: rgba(4, 14, 24, 220); color: #bfe9ff;
                border: 1px solid rgba(72, 190, 230, 80); border-radius: 8px; padding: 5px;
            }
            QTextEdit {
                background-color: rgba(4, 14, 24, 220); color: #b9f7ff;
                border: 1px solid rgba(72, 190, 230, 80); border-radius: 10px;
                font-family: 'Consolas', monospace; font-size: 11px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        title = QLabel("Подключение Android-приложения")
        title.setStyleSheet("color:#bff7ff; font-size:18px; font-weight:800; letter-spacing:1px;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.info = QLabel("")
        self.info.setAlignment(Qt.AlignCenter)
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color:#9defff; font-size:12px;")
        layout.addWidget(self.info)

        # Выбор IP для локальной сети (LAN / Tailscale)
        net_row = QHBoxLayout()
        net_label = QLabel("Сеть:")
        net_label.setStyleSheet("color:#9defff; font-size:12px;")
        net_row.addWidget(net_label)
        self.ip_combo = QComboBox()
        net_row.addWidget(self.ip_combo, stretch=1)
        layout.addLayout(net_row)

        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setMinimumSize(360, 360)
        self.qr_label.setStyleSheet("background-color: #ffffff; border-radius: 12px; padding: 8px; border: 1px solid #5ff2ff;")
        layout.addWidget(self.qr_label, stretch=1)

        self.hint = QLabel("")
        self.hint.setStyleSheet("color:#6f9bb0; font-size:11px;")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        self.json_view = QTextEdit()
        self.json_view.setReadOnly(True)
        self.json_view.setMaximumHeight(100)
        layout.addWidget(self.json_view)

        mode_row = QHBoxLayout()
        self.local_btn = QPushButton("Локальная сеть (Wi-Fi)")
        self.local_btn.clicked.connect(self.use_local)
        self.tunnel_btn = QPushButton("Через интернет")
        self.tunnel_btn.clicked.connect(self.start_tunnel)
        mode_row.addWidget(self.local_btn)
        mode_row.addWidget(self.tunnel_btn)
        layout.addLayout(mode_row)

        self.fw_btn = QPushButton("Разрешить JARVIS в брандмауэре Windows (UAC)")
        self.fw_btn.clicked.connect(self._open_firewall)
        if os.name != "nt":
            self.fw_btn.setEnabled(False)
        layout.addWidget(self.fw_btn)

        row = QHBoxLayout()
        self.copy_btn = QPushButton("Копировать JSON")
        self.copy_btn.clicked.connect(self._copy)
        self.refresh_btn = QPushButton("Обновить QR")
        self.refresh_btn.clicked.connect(self.refresh)
        self.check_btn = QPushButton("Проверить соединение")
        self.check_btn.clicked.connect(self.check_connection)
        self.close_btn = QPushButton("Закрыть")
        self.close_btn.clicked.connect(self.close)
        row.addWidget(self.copy_btn)
        row.addWidget(self.refresh_btn)
        row.addWidget(self.check_btn)
        row.addWidget(self.close_btn)
        layout.addLayout(row)

        self.tunnel_ready.connect(self._on_tunnel_ready)
        self.check_result.connect(self._on_check_result)

        try:
            mgr = self._ensure_manager()
            ips = mgr.candidate_ips() or [mgr.server_ip]
            iface_labels = mgr.ip_labels() if hasattr(mgr, "ip_labels") else {}
        except Exception:
            ips = ["127.0.0.1"]
            iface_labels = {}
        self.ip_combo.blockSignals(True)
        for idx_ip, ip in enumerate(ips):
            kind = "Tailscale VPN" if ip.startswith("100.") else ("Wi-Fi/LAN" if ip.startswith("192.168.") else "локальная сеть")
            iface = iface_labels.get(ip, "")
            label = f"{ip} — {iface} ({kind})" if iface else f"{ip} ({kind})"
            if idx_ip == 0 and len(ips) > 1:
                label += " · основной"
            self.ip_combo.addItem(label, ip)
        self.ip_combo.blockSignals(False)
        self.ip_combo.currentIndexChanged.connect(self._on_ip_changed)

        # Если туннель уже запущен — показываем интернет-режим
        try:
            from core.tunnel import get_tunnel_manager
            st = get_tunnel_manager(self.brain).state()
            if st.get("running"):
                self._remote = {
                    "status": "ok",
                    "host": st.get("host"),
                    "port": 443,
                    "tls": True,
                    "ws_url": st.get("ws_url"),
                    "api_url": st.get("api_url"),
                }
        except Exception:
            pass

        self.refresh()

        # Режим сервера: если туннель ещё запускается/поднят — показываем интернет-QR автоматически
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_tunnel_state)
        self._poll_timer.start(1500)
        self._auto_tried = False
        try:
            auto = (bool(self.brain.config.get("mobile.server_mode", True))
                    and bool(self.brain.config.get("mobile.auto_tunnel", True)))
        except Exception:
            auto = False
        if auto and self._remote is None and os.environ.get("JARVIS_DISABLE_TUNNEL") != "1":
            self._auto_tried = True
            QTimer.singleShot(350, self.start_tunnel)

    def _poll_tunnel_state(self):
        try:
            from core.tunnel import get_tunnel_manager
            st = get_tunnel_manager(self.brain).state()
            if st.get("running") and st.get("ws_url"):
                if not self._remote or self._remote.get("ws_url") != st.get("ws_url"):
                    self._remote = {
                        "status": "ok",
                        "host": st.get("host"),
                        "port": 443,
                        "tls": True,
                        "ws_url": st.get("ws_url"),
                        "api_url": st.get("api_url"),
                        "stable": bool(st.get("stable")),
                    }
                    self._starting_tunnel = False
                    self.tunnel_btn.setEnabled(True)
                    self.refresh()
        except Exception:
            pass

    def _ensure_manager(self):
        mgr = getattr(self.brain, "qr_connection", None)
        if mgr is None:
            from core.qr_connection import create_qr_connection_manager
            mgr = create_qr_connection_manager(self.brain)
            self.brain.qr_connection = mgr
        return mgr

    def _on_ip_changed(self, _idx):
        if self._remote is None:
            self.refresh()

    def _overrides(self):
        mgr = self._ensure_manager()
        if self._remote and self._remote.get("status") == "ok" and self._remote.get("ws_url"):
            return {
                "server_ip": self._remote.get("host"),
                "server_port": self._remote.get("port") or 443,
                "tls": True,
                "ws_url": self._remote.get("ws_url"),
                "api_url": self._remote.get("api_url"),
            }
        ip = self.ip_combo.currentData() or mgr.server_ip
        return {"server_ip": ip, "server_port": mgr.server_port, "tls": bool(mgr.tls_enabled)}

    def refresh(self):
        try:
            mgr = self._ensure_manager()
            res = mgr.generate_connection_qr(device_name="Android", **self._overrides())
        except Exception as e:
            self.info.setText(f"Ошибка генерации QR: {e}")
            return
        if not isinstance(res, dict) or res.get("status") != "ok":
            self.info.setText(f"Ошибка: {res.get('message', 'не удалось создать QR')}")
            return
        self._qr_path = res.get("qr_path", "")
        pix = QPixmap(self._qr_path)
        if not pix.isNull():
            self.qr_label.setPixmap(
                pix.scaled(340, 340, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        else:
            self.qr_label.setText(f"QR сохранён:\n{self._qr_path}")
        qr_data = res.get("qr_data") or {}
        self._json = json.dumps(qr_data, ensure_ascii=False, indent=2)
        self.json_view.setPlainText(self._json)

        if qr_data.get("ws_url"):
            stable = bool(self._remote and self._remote.get("stable"))
            mode_txt = "постоянный Cloudflare Tunnel" if stable else "Cloudflare Quick Tunnel"
            self.info.setText(
                f"Режим сервера: через интернет ({mode_txt})\n"
                f"WebSocket: {qr_data.get('ws_url')}\n"
                f"API: {qr_data.get('api_url') or '—'}\n"
                "QR действует 5 минут (сервер работает, пока запущен JARVIS)"
            )
            if stable:
                hint = (
                    "Постоянный адрес сервера: телефон подключается из любой сети и после "
                    "перезапуска ПК (адрес не меняется)."
                )
            else:
                hint = (
                    "Телефон может быть в любой сети (мобильный интернет/другой Wi-Fi).\n"
                    "На ПК нужен интернет. После перезапуска ПК быстрый адрес меняется — "
                    "откройте QR заново или настройте постоянный туннель/Tailscale."
                )
            self.hint.setText(hint)
        else:
            ip = qr_data.get("server_ip")
            kind = "Tailscale VPN (стабильный адрес)" if str(ip).startswith("100.") else "локальная сеть"
            self.info.setText(
                f"Режим: {kind}   IP: {ip}:{qr_data.get('server_port')}\n"
                "QR действует 5 минут"
            )
            self.hint.setText(
                "1. Телефон и ПК в одной Wi-Fi сети: первые три цифры IP должны совпадать "
                "(например, 192.168.2.x у обоих).\n"
                "2. Если у ПК несколько сетевых адаптеров — выберите в списке «Сеть» IP вашей Wi-Fi сети.\n"
                "3. Нажмите «Сканировать QR камерой» в приложении JARVIS, при запросе брандмауэра — разрешите доступ.\n"
                "Нет общей сети или разные подсети? Нажмите «Через интернет»."
            )

    def use_local(self):
        self._remote = None
        if self._starting_tunnel:
            return
        self.tunnel_btn.setEnabled(True)
        self.refresh()

    def start_tunnel(self):
        if self._starting_tunnel:
            return
        self._starting_tunnel = True
        self.tunnel_btn.setEnabled(False)
        self.info.setText("Создаю защищённый туннель Cloudflare…\nОбычно это занимает 10–30 секунд.")
        threading.Thread(target=self._tunnel_worker, daemon=True).start()

    def _tunnel_worker(self):
        res = {"status": "error", "errors": {"tunnel": "неизвестная ошибка"}}
        try:
            mgr = self._ensure_manager()
            try:
                api_port = int(self.brain.config.mobile_api_port)
            except Exception:
                api_port = 8080
            from core.tunnel import get_tunnel_manager
            res = get_tunnel_manager(self.brain).start(ws_port=mgr.server_port, api_port=api_port)
        except Exception as e:
            res = {"status": "error", "errors": {"tunnel": str(e)}}
        self.tunnel_ready.emit(res)

    def _on_tunnel_ready(self, res):
        self._starting_tunnel = False
        self.tunnel_btn.setEnabled(True)
        if isinstance(res, dict) and res.get("status") == "ok" and res.get("ws_url"):
            self._remote = res
            if hasattr(self.brain, "server_manager") and self.brain.server_manager is not None:
                try:
                    self.brain.server_manager._save_state(res)
                except Exception:
                    pass
            self.refresh()
            if not res.get("api_url"):
                self.hint.setText(
                    "WebSocket-туннель активен, но API-туннель не поднялся — "
                    "часть HTTP-функций (история задач) может быть недоступна."
                )
        else:
            self._remote = None
            try:
                self.refresh()
            except Exception:
                pass
            errs = res.get("errors") if isinstance(res, dict) else None
            msg = "; ".join(str(v) for v in (errs or {}).values()) or "не удалось получить URL"
            self.info.setText(
                "Не удалось создать интернет-туннель.\n"
                f"{msg}\n"
                "Показан локальный QR (Wi-Fi/Tailscale). Проверьте интернет на ПК."
            )
            self.refresh_btn.setEnabled(True)

    def _open_firewall(self):
        try:
            from core.firewall import add_firewall_rules
            res = add_firewall_rules()
            if res.get("status") == "ok":
                QMessageBox.information(self, "Брандмауэр", res.get("message", "Готово"))
            else:
                QMessageBox.warning(self, "Брандмауэр", res.get("message", "Ошибка"))
        except Exception as e:
            QMessageBox.warning(self, "Брандмауэр", f"Не удалось добавить правило: {e}")

    def check_connection(self):
        self.check_btn.setEnabled(False)
        self.hint.setText("Проверяю доступность серверов и туннеля…")
        threading.Thread(target=self._check_worker, daemon=True).start()

    def _check_worker(self):
        import socket
        try:
            import json as _json
            data = _json.loads(self._json or "{}")
            mgr = self._ensure_manager()
            lines = []
            try:
                api_port = int(self.brain.config.mobile_api_port)
            except Exception:
                api_port = 8080
            # Локальные серверы
            for name, port in (("WebSocket", mgr.server_port), ("API", api_port)):
                try:
                    s = socket.create_connection(("127.0.0.1", int(port)), timeout=2)
                    s.close()
                    lines.append(f"Локальный {name} 127.0.0.1:{port}: OK")
                except Exception as e:
                    lines.append(f"Локальный {name} 127.0.0.1:{port}: НЕДОСТУПЕН ({e})")
            if os.name == "nt":
                try:
                    from core.firewall import check_firewall_rules
                    if not check_firewall_rules():
                        lines.append("Брандмауэр Windows: правила JARVIS не найдены — нажмите «Разрешить JARVIS в брандмауэре Windows»")
                except Exception:
                    pass
            if data.get("ws_url"):
                host = str(data.get("ws_url")).replace("wss://", "https://").replace("ws://", "http://")
                try:
                    import urllib.request
                    import urllib.error
                    req = urllib.request.Request(host, headers={"User-Agent": "JARVIS-check"})
                    try:
                        with urllib.request.urlopen(req, timeout=8) as resp:
                            code = resp.status
                    except urllib.error.HTTPError as he:
                        code = he.code
                    lines.append(f"Туннель {host}: доступен (HTTP {code})")
                except Exception as e:
                    lines.append(f"Туннель {host}: ОШИБКА ({e})")
            else:
                ip = data.get("server_ip")
                port = data.get("server_port")
                if ip and port:
                    try:
                        s = socket.create_connection((ip, int(port)), timeout=3)
                        s.close()
                        lines.append(f"Адрес {ip}:{port}: доступен")
                    except Exception as e:
                        lines.append(f"Адрес {ip}:{port}: НЕДОСТУПЕН ({e})")
            self.check_result.emit("\n".join(lines))
        except Exception as e:
            self.check_result.emit(f"Ошибка проверки: {e}")

    def _on_check_result(self, text: str):
        self.check_btn.setEnabled(True)
        self.hint.setText(text)

    def _copy(self):
        try:
            QApplication.clipboard().setText(self._json)
            self.copy_btn.setText("Скопировано ✓")
        except Exception:
            pass
