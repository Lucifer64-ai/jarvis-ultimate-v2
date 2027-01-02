"""Окно «Безопасность»: доверенные устройства, отзыв доступа, Steam Guard-подтверждение."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout,
)


class DevicesDialog(QDialog):
    """Управление доверенными Android-устройствами."""

    def __init__(self, brain, parent=None):
        super().__init__(parent)
        self.brain = brain
        self._devices = []

        self.setWindowTitle("JARVIS — безопасность и устройства")
        self.resize(560, 520)
        self.setStyleSheet("""
            QDialog { background-color: #040b13; color: #e6f5ff; }
            QLabel { color: #dff6ff; }
            QListWidget {
                background-color: rgba(4, 14, 24, 220); color: #e6f5ff;
                border: 1px solid rgba(72, 190, 230, 80); border-radius: 10px; padding: 4px;
            }
            QListWidget::item { padding: 8px; border-bottom: 1px solid rgba(70,160,200,45); }
            QListWidget::item:selected { background: rgba(18, 78, 108, 180); border-radius: 6px; }
            QCheckBox { color: #bfe9ff; spacing: 7px; }
            QPushButton {
                background-color: rgba(14, 85, 118, 210); color: #f2fcff;
                border: 1px solid rgba(80, 220, 250, 110); border-radius: 9px;
                padding: 8px 12px; font-weight: 700;
            }
            QPushButton:hover { background-color: rgba(24, 128, 170, 235); border-color: #62f4ff; }
            QPushButton:disabled { background-color: #152a38; color: #6a8798; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("Защита подключения (Steam Guard)")
        title.setStyleSheet("color:#bff7ff; font-size:18px; font-weight:800; letter-spacing:1px;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.approval_check = QCheckBox(
            "Запрашивать подтверждение на ПК при подключении нового устройства"
        )
        self.approval_check.setChecked(self._require_approval())
        self.approval_check.toggled.connect(self._toggle_approval)
        layout.addWidget(self.approval_check)

        hint = QLabel(
            "При сканировании QR-кода на ПК появится окно с кодом подтверждения — "
            "сверьте его с кодом на телефоне и нажмите «Разрешить». "
            "После одобрения телефон запоминается как доверенное устройство."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#6f9bb0; font-size:11px;")
        layout.addWidget(hint)

        self.info = QLabel("")
        self.info.setStyleSheet("color:#9defff; font-size:12px;")
        layout.addWidget(self.info)

        self.list = QListWidget()
        layout.addWidget(self.list, stretch=1)

        row = QHBoxLayout()
        self.refresh_btn = QPushButton("Обновить")
        self.refresh_btn.clicked.connect(self.refresh)
        self.revoke_btn = QPushButton("Отозвать выбранное")
        self.revoke_btn.clicked.connect(self._revoke_selected)
        self.revoke_all_btn = QPushButton("Отозвать все")
        self.revoke_all_btn.clicked.connect(self._revoke_all)
        self.close_btn = QPushButton("Закрыть")
        self.close_btn.clicked.connect(self.close)
        row.addWidget(self.refresh_btn)
        row.addWidget(self.revoke_btn)
        row.addWidget(self.revoke_all_btn)
        row.addWidget(self.close_btn)
        layout.addLayout(row)

        self.refresh()

    def _require_approval(self) -> bool:
        try:
            return bool(self.brain.config.get("mobile.require_approval", True))
        except Exception:
            return True

    def _toggle_approval(self, checked: bool):
        try:
            self.brain.config.set("mobile.require_approval", bool(checked))
            self.brain.config.save()
        except Exception:
            pass

    def _server(self):
        ws = getattr(self.brain, "ws_server", None)
        return ws

    def refresh(self):
        ws = self._server()
        self.list.clear()
        self._devices = []
        if ws is None:
            self.info.setText("Сервер подключения ещё не запущен. Попробуйте «Обновить» через пару секунд.")
            return
        try:
            devices = ws.list_devices()
        except Exception as e:
            self.info.setText(f"Не удалось получить список устройств: {e}")
            return
        self._devices = devices
        for d in devices:
            created = str(d.get("created", ""))[:10]
            expires = str(d.get("expires", ""))[:10]
            item = QListWidgetItem(
                f"{d.get('device_name', 'Устройство')}\n"
                f"    добавлено: {created or '—'}   действует до: {expires or '—'}   id: {d.get('id', '?')}"
            )
            item.setData(Qt.UserRole, d.get("id"))
            self.list.addItem(item)
        try:
            active = ws.active_connections()
        except Exception:
            active = []
        connected = [a for a in active if a.get("authenticated")]
        if connected:
            names = ", ".join(f"{a.get('device_name','?')} ({a.get('address','')})" for a in connected)
            self.info.setText(
                f"Доверенных устройств: {len(devices)} · Сейчас подключено: {len(connected)}\n{names}"
            )
        else:
            self.info.setText(f"Доверенных устройств: {len(devices)} · Активных подключений нет")
        self.revoke_btn.setEnabled(bool(devices))
        self.revoke_all_btn.setEnabled(bool(devices))

    def _revoke_selected(self):
        ws = self._server()
        item = self.list.currentItem()
        if ws is None or item is None:
            return
        dev_id = item.data(Qt.UserRole)
        res = QMessageBox.question(
            self,
            "Отозвать устройство",
            "Отозвать доступ для выбранного устройства?\n"
            "Телефону придётся заново сканировать QR-код и проходить подтверждение.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if res == QMessageBox.Yes:
            try:
                ws.revoke_device(dev_id)
            except Exception:
                pass
            self.refresh()

    def _revoke_all(self):
        ws = self._server()
        if ws is None:
            return
        res = QMessageBox.question(
            self,
            "Отозвать все устройства",
            "Отозвать доступ у всех доверенных устройств?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if res == QMessageBox.Yes:
            try:
                ws.revoke_all_devices()
            except Exception:
                pass
            self.refresh()
