"""Диалог подключения телефона к JARVIS: QR-код + JSON для копирования."""

import json
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout,
)


class QRDialog(QDialog):
    """Показывает QR-код для подключения Android-приложения JARVIS."""

    def __init__(self, brain, parent=None):
        super().__init__(parent)
        self.brain = brain
        self._json = ""
        self._qr_path = ""

        self.setWindowTitle("Подключение телефона — JARVIS")
        self.resize(500, 640)
        self.setStyleSheet("""
            QDialog { background-color: #06101c; color: #e6f4ff; }
            QLabel { color: #e6f4ff; }
            QPushButton {
                background-color: #0b73b5; color: #ffffff; border: none;
                border-radius: 6px; padding: 8px 14px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1192df; }
            QTextEdit {
                background-color: #0a1a2b; color: #bfe9ff;
                border: 1px solid #0e4d6e; border-radius: 6px;
                font-family: 'Consolas', monospace; font-size: 11px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("Подключение Android-приложения")
        title.setStyleSheet("color:#00e5ff; font-size:18px; font-weight:bold;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.info = QLabel("")
        self.info.setAlignment(Qt.AlignCenter)
        self.info.setStyleSheet("color:#9fdcff; font-size:12px;")
        layout.addWidget(self.info)

        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setMinimumSize(380, 380)
        self.qr_label.setStyleSheet("background-color: #ffffff; border-radius: 8px; padding: 8px;")
        layout.addWidget(self.qr_label, stretch=1)

        hint = QLabel(
            "1. Откройте приложение JARVIS на телефоне\n"
            "2. Нажмите «Сканировать QR камерой» и наведите камеру\n"
            "3. Телефон и ПК должны быть в одной Wi-Fi сети; при запросе брандмауэра — разрешите"
        )
        hint.setStyleSheet("color:#6fa8c9; font-size:11px;")
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)

        self.json_view = QTextEdit()
        self.json_view.setReadOnly(True)
        self.json_view.setMaximumHeight(110)
        layout.addWidget(self.json_view)

        row = QHBoxLayout()
        self.copy_btn = QPushButton("Копировать JSON")
        self.copy_btn.clicked.connect(self._copy)
        self.refresh_btn = QPushButton("Обновить QR")
        self.refresh_btn.clicked.connect(self.refresh)
        self.close_btn = QPushButton("Закрыть")
        self.close_btn.clicked.connect(self.close)
        row.addWidget(self.copy_btn)
        row.addWidget(self.refresh_btn)
        row.addWidget(self.close_btn)
        layout.addLayout(row)

        self.refresh()

    def _ensure_manager(self):
        mgr = getattr(self.brain, "qr_connection", None)
        if mgr is None:
            from core.qr_connection import create_qr_connection_manager
            mgr = create_qr_connection_manager(self.brain)
            self.brain.qr_connection = mgr
        return mgr

    def refresh(self):
        try:
            mgr = self._ensure_manager()
            res = mgr.generate_connection_qr(device_name="Android")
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
                pix.scaled(360, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        else:
            self.qr_label.setText(f"QR сохранён:\n{self._qr_path}")
        qr_data = res.get("qr_data")
        if qr_data is None:
            qr_data = {
                "type": "jarvis_connection",
                "version": "1.0",
                "server_ip": getattr(mgr, "server_ip", ""),
                "server_port": getattr(mgr, "server_port", 8765),
                "auth_token": res.get("auth_token", ""),
                "expires_at": res.get("expires_at", 0),
                "device_name": "Android",
                "tls": bool(getattr(mgr, "tls_enabled", False)),
            }
        self._json = json.dumps(qr_data, ensure_ascii=False, indent=2)
        self.json_view.setPlainText(self._json)
        self.info.setText(
            f"IP: {qr_data.get('server_ip')}   порт: {qr_data.get('server_port')}   "
            "код действует 5 минут"
        )

    def _copy(self):
        try:
            QApplication.clipboard().setText(self._json)
            self.copy_btn.setText("Скопировано ✓")
        except Exception:
            pass
