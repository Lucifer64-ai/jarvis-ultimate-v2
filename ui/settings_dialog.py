"""Окно настроек JARVIS: голос/микрофон, ИИ, подключение/безопасность, система."""

import os
import subprocess
import sys
import threading

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QSpinBox, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)


class SettingsDialog(QDialog):
    """Настройки JARVIS в одном окне (сохраняет в config.json и применяет на лету)."""

    mic_test_result = pyqtSignal(bool, str)
    model_check_result = pyqtSignal(bool, str)
    model_download_progress = pyqtSignal(str)
    model_download_result = pyqtSignal(bool, str)
    vosk_download_result = pyqtSignal(bool, str)
    vosk_download_progress = pyqtSignal(str)
    services_test_result = pyqtSignal(str)
    update_check_result = pyqtSignal(str)

    def __init__(self, brain, parent=None):
        super().__init__(parent)
        self.brain = brain
        try:
            from core import __version__ as _ver
            self.setWindowTitle(f"JARVIS — Настройки v{_ver}")
        except Exception:
            self.setWindowTitle("JARVIS — Настройки")
        self.resize(720, 620)
        self.setStyleSheet("""
            QDialog { background-color: #040b13; color: #e6f5ff; }
            QLabel { color: #dff6ff; background: transparent; }
            QTabWidget::pane { border: 1px solid rgba(72, 205, 240, 85); border-radius: 12px; background: rgba(5, 16, 27, 180); top: -1px; }
            QTabBar::tab {
                background: transparent; color: #7fb2c8; padding: 9px 16px;
                border: 1px solid transparent; border-top-left-radius: 9px; border-top-right-radius: 9px;
                font-weight: 700; font-size: 11px; letter-spacing: 1px;
            }
            QTabBar::tab:selected {
                background: rgba(14, 56, 78, 200); color: #ffffff;
                border: 1px solid rgba(80, 220, 250, 120); border-bottom-color: transparent;
            }
            QTabBar::tab:hover:!selected { color: #d5f5ff; }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit {
                background-color: rgba(4, 14, 24, 220); color: #e6f5ff;
                border: 1px solid rgba(72, 190, 230, 80); border-radius: 8px; padding: 5px 8px;
                selection-background-color: rgba(0, 200, 255, 110);
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus {
                border: 1px solid #5ff2ff;
            }
            QComboBox QAbstractItemView {
                background-color: #07131f; color: #e6f5ff; border: 1px solid rgba(80, 210, 245, 120);
                selection-background-color: rgba(20, 100, 130, 200);
            }
            QCheckBox { color: #bfe9ff; spacing: 7px; }
            QPushButton {
                background-color: rgba(14, 85, 118, 210); color: #f2fcff;
                border: 1px solid rgba(80, 220, 250, 110); border-radius: 9px;
                padding: 8px 14px; font-weight: 700;
            }
            QPushButton:hover { background-color: rgba(24, 128, 170, 235); border-color: #62f4ff; }
            QPushButton:pressed { background-color: #0d5d83; }
            QPushButton:disabled { background-color: #152a38; color: #6a8798; border-color: rgba(80,160,190,50); }
            QLabel#banner {
                background: rgba(18, 58, 86, 200); color: #e6f5ff;
                border: 1px solid rgba(80, 220, 250, 130); border-radius: 10px; padding: 9px;
            }
            QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
            QScrollBar::handle:vertical { background: rgba(80, 190, 225, 120); border-radius: 4px; min-height: 24px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        try:
            onboarding_done = bool(self._cfg("ui.onboarding_done", False))
        except Exception:
            onboarding_done = True
        if not onboarding_done:
            banner = QLabel(
                "Мастер первого запуска: проверьте микрофон и голос, модель ИИ, "
                "при желании подключите телефон по QR и нажмите «Сохранить»."
            )
            banner.setWordWrap(True)
            banner.setStyleSheet(
                "background:rgba(18,58,86,200); color:#e6f5ff; border:1px solid rgba(80,220,250,130); "
                "border-radius:6px; padding:8px; font-size:12px;"
            )
            root.addWidget(banner)

        tabs = QTabWidget()
        root.addWidget(tabs, stretch=1)

        # Общие поля API-ключей (сохраняются в .env рядом с config.json)
        try:
            from core.paths import app_home as _app_home
            self.env_path = _app_home() / ".env"
        except Exception:
            self.env_path = None
        self._env_vals = self._read_env()
        self.key_fields = {}
        self._syncing_openai = False

        # ---------------- Звуковой модуль ----------------

        voice_tab = QWidget()
        vf = QFormLayout(voice_tab)
        vf.setSpacing(8)

        self.tts_engine = QComboBox()
        self.tts_engine.addItem("Silero — нейроголос (рекомендуется)", "silero")
        self.tts_engine.addItem("Piper — быстрый офлайн", "piper")
        cur_engine = str(self._cfg("tts.primary_engine", "silero") or "silero").lower()
        self.tts_engine.setCurrentIndex(0 if cur_engine != "piper" else 1)
        vf.addRow("Движок TTS:", self.tts_engine)

        self.silero_speaker = QComboBox()
        try:
            from voice.silero_tts import SPEAKERS
            cur_spk = str(self._cfg("tts.silero.speaker", "aidar") or "aidar")
            for sid, title in SPEAKERS.items():
                self.silero_speaker.addItem(title, sid)
                if sid == cur_spk:
                    self.silero_speaker.setCurrentIndex(self.silero_speaker.count() - 1)
        except Exception:
            pass
        vf.addRow("Голос Silero:", self.silero_speaker)

        self.piper_voice = QComboBox()
        self.piper_voice.addItem("(авто)", "")
        try:
            sp = getattr(self.brain, "voice_speaker", None)
            piper_files = sp.available_voices() if sp is not None and hasattr(sp, "available_voices") else []
            cur_piper = str(self._cfg("tts.piper.model_path", "") or "")
            for f in piper_files:
                self.piper_voice.addItem(f.name, f.name)
                if cur_piper.endswith(f.name):
                    self.piper_voice.setCurrentIndex(self.piper_voice.count() - 1)
        except Exception:
            pass
        vf.addRow("Голос Piper:", self.piper_voice)

        self.wake_word = QLineEdit(str(self._cfg("voice.wake_word", "джарвис") or "джарвис"))
        vf.addRow("Слово-активация:", self.wake_word)

        self.energy_threshold = QSpinBox()
        self.energy_threshold.setRange(0, 5000)
        self.energy_threshold.setSingleStep(50)
        self.energy_threshold.setToolTip("0 — авто-настройка порога; больше — менее чувствительный микрофон")
        try:
            self.energy_threshold.setValue(int(self._cfg("voice.energy_threshold", 0) or 0))
        except Exception:
            self.energy_threshold.setValue(0)
        vf.addRow("Порог чувствительности (0=авто):", self.energy_threshold)

        self.voice_api_key = QLineEdit(self._env_vals.get("OPENAI_API_KEY", os.environ.get("OPENAI_API_KEY", "")))
        self.voice_api_key.setEchoMode(QLineEdit.Password)
        self.voice_api_key.setPlaceholderText("Необязательно: ключ OpenAI для облачной TTS/Whisper")
        self.key_fields["OPENAI_API_KEY"] = (self.voice_api_key, True, "OpenAI API Key")
        vf.addRow("API-ключ (OpenAI, необязательно):", self.voice_api_key)

        self.voice_prompt = QTextEdit()
        self.voice_prompt.setMaximumHeight(80)
        self.voice_prompt.setPlaceholderText("Например: говорить спокойно, по-британски сдержанно, кратко, обращаться «Сэр»")
        self.voice_prompt.setPlainText(str(self._cfg("voice.prompt", "") or ""))
        vf.addRow("Промт звукового модуля:", self.voice_prompt)

        self.mic_combo = QComboBox()
        self.mic_combo.addItem("По умолчанию (системный)", "default")
        vr = getattr(self.brain, "voice_recognizer", None)
        cur_mic = self._cfg("voice.microphone_index", "default")
        try:
            if vr is not None and hasattr(vr, "list_microphones"):
                for idx, name in vr.list_microphones():
                    self.mic_combo.addItem(f"{idx}: {name}", str(idx))
                    if str(cur_mic) == str(idx):
                        self.mic_combo.setCurrentIndex(self.mic_combo.count() - 1)
        except Exception:
            pass
        vf.addRow("Микрофон:", self.mic_combo)

        mic_row = QHBoxLayout()
        self.mic_test_btn = QPushButton("Проверить микрофон (4 сек)")
        self.mic_test_btn.clicked.connect(self._test_microphone)
        self.voice_test_btn = QPushButton("Прослушать голос")
        self.voice_test_btn.clicked.connect(self._preview_voice)
        mic_row.addWidget(self.mic_test_btn)
        mic_row.addWidget(self.voice_test_btn)
        vf.addRow("", mic_row)

        self.mic_status = QLabel("")
        self.mic_status.setWordWrap(True)
        self.mic_status.setStyleSheet("color:#9defff; font-size:12px;")
        vf.addRow("", self.mic_status)
        self.mic_test_result.connect(self._on_mic_result)

        self.vosk_status = QLabel("")
        self.vosk_status.setWordWrap(True)
        self.vosk_status.setStyleSheet("color:#9defff; font-size:11px;")
        vf.addRow("", self.vosk_status)
        self.vosk_btn = QPushButton("Скачать улучшенную модель Vosk 0.42 (~1.8 ГБ)")
        self.vosk_btn.clicked.connect(self._download_vosk_large)
        vf.addRow("", self.vosk_btn)
        self.vosk_download_progress.connect(lambda s: self.vosk_status.setText(f"Vosk: {s}"))
        self.vosk_download_result.connect(self._on_vosk_download_result)
        try:
            cur_vosk = str(self._cfg("voice.vosk.model_path", "") or "")
            if "0.42" in cur_vosk:
                self.vosk_status.setText("Установлена улучшенная модель Vosk 0.42")
        except Exception:
            pass

        tabs.addTab(voice_tab, "Звуковой модуль")

        # ---------------- ИИ-модуль ----------------
        ai_tab = QWidget()
        af = QFormLayout(ai_tab)
        af.setSpacing(8)

        self.ai_provider = QComboBox()
        self.ai_provider.addItem("Локальная LLM (llama.cpp, офлайн)", "local")
        self.ai_provider.addItem("OpenAI API", "openai")
        self.ai_provider.addItem("Ollama (локальный сервер)", "ollama")
        cur_provider = str(self._cfg("ai.provider", "local") or "local").lower()
        for i in range(self.ai_provider.count()):
            if self.ai_provider.itemData(i) == cur_provider:
                self.ai_provider.setCurrentIndex(i)
        af.addRow("Провайдер ИИ:", self.ai_provider)

        self.ai_api_key = QLineEdit(self._env_vals.get("OPENAI_API_KEY", os.environ.get("OPENAI_API_KEY", "")))
        self.ai_api_key.setEchoMode(QLineEdit.Password)
        self.ai_api_key.setPlaceholderText("Необязательно: используется для OpenAI API")
        af.addRow("API-ключ OpenAI:", self.ai_api_key)

        self.openai_base_url = QLineEdit(
            self._env_vals.get("OPENAI_BASE_URL", os.environ.get("OPENAI_BASE_URL", ""))
        )
        self.openai_base_url.setPlaceholderText("https://api.openai.com/v1 (Gemini: .../v1beta/openai/)")
        self.key_fields["OPENAI_BASE_URL"] = (self.openai_base_url, False, "Base URL")
        af.addRow("Base URL (Gemini/Groq/OpenRouter):", self.openai_base_url)

        self.ai_model = QLineEdit(str(
            self._cfg("ai.model", "") or self._env_vals.get("OPENAI_MODEL", "") or "gpt-4o-mini"
        ))
        self.ai_model.setPlaceholderText("gpt-4o-mini")
        self.key_fields["OPENAI_MODEL"] = (self.ai_model, False, "Модель OpenAI")
        af.addRow("Модель OpenAI:", self.ai_model)

        self.ai_prompt = QTextEdit()
        self.ai_prompt.setMaximumHeight(110)
        self.ai_prompt.setPlaceholderText("Например: Ты — Джарвис, вежливый британский дворецкий-инженер. Отвечай кратко и по делу, обращайся «Сэр».")
        self.ai_prompt.setPlainText(str(self._cfg("ai.system_prompt", "") or ""))
        af.addRow("Промт ИИ (характер/стиль):", self.ai_prompt)

        self.model_path = QLineEdit(str(self._cfg("ai.llama_cpp.model_path", "") or ""))
        af.addRow("Путь к GGUF-модели:", self.model_path)

        self.model_preset = QComboBox()
        self.model_preset.addItem("(выбрать пресет…)", "")
        try:
            from core.model_manager import MODEL_PRESETS
            cur_name = os.path.basename(str(self._cfg("ai.llama_cpp.model_path", "") or ""))
            for p in MODEL_PRESETS:
                self.model_preset.addItem(p["title"], p["file"])
                if cur_name.lower() == p["file"].lower():
                    self.model_preset.setCurrentIndex(self.model_preset.count() - 1)
        except Exception:
            pass
        self.model_preset.currentIndexChanged.connect(self._on_model_preset_changed)
        af.addRow("Пресет модели:", self.model_preset)

        model_row = QHBoxLayout()
        self.model_check_btn = QPushButton("Проверить модель")
        self.model_check_btn.clicked.connect(self._check_model)
        self.model_download_btn = QPushButton("Скачать выбранную модель")
        self.model_download_btn.clicked.connect(self._download_selected_model)
        model_row.addWidget(self.model_check_btn)
        model_row.addWidget(self.model_download_btn)
        af.addRow("", model_row)
        self.model_status = QLabel("")
        self.model_status.setWordWrap(True)
        self.model_status.setStyleSheet("color:#9defff; font-size:11px;")
        af.addRow("", self.model_status)
        self.model_check_result.connect(self._on_model_check_result)
        self.model_download_progress.connect(self._on_model_download_progress)
        self.model_download_result.connect(self._on_model_download_result)

        self.cpu_only = QCheckBox("Только CPU (видеокарта остаётся свободной)")
        self.cpu_only.setChecked(bool(self._cfg("ai.llama_cpp.cpu_only", True)))
        af.addRow("", self.cpu_only)

        gpu_label = QLabel(self._gpu_info_text())
        gpu_label.setWordWrap(True)
        gpu_label.setStyleSheet("color:#6f9bb0; font-size:11px;")
        af.addRow("", gpu_label)

        self.lazy_load = QCheckBox("Ленивая загрузка (загружать модель при первом запросе)")
        self.lazy_load.setChecked(bool(self._cfg("ai.llama_cpp.lazy_load", True)))
        af.addRow("", self.lazy_load)

        self.n_ctx = QSpinBox()
        self.n_ctx.setRange(512, 32768)
        self.n_ctx.setSingleStep(512)
        try:
            self.n_ctx.setValue(int(self._cfg("ai.llama_cpp.n_ctx", 4096)))
        except Exception:
            self.n_ctx.setValue(4096)
        af.addRow("Контекст (n_ctx):", self.n_ctx)

        self.n_threads = QLineEdit(str(self._cfg("ai.llama_cpp.n_threads", "auto")))
        self.n_threads.setPlaceholderText("auto или число потоков")
        af.addRow("Потоки CPU:", self.n_threads)

        self.max_tokens = QSpinBox()
        self.max_tokens.setRange(32, 4096)
        self.max_tokens.setSingleStep(32)
        try:
            self.max_tokens.setValue(int(self._cfg("ai.llama_cpp.max_tokens", 512)))
        except Exception:
            self.max_tokens.setValue(512)
        af.addRow("Максимум токенов ответа:", self.max_tokens)

        self.temperature = QDoubleSpinBox()
        self.temperature.setRange(0.0, 2.0)
        self.temperature.setSingleStep(0.05)
        try:
            self.temperature.setValue(float(self._cfg("ai.llama_cpp.temperature", 0.7)))
        except Exception:
            self.temperature.setValue(0.7)
        af.addRow("Температура:", self.temperature)

        ai_hint = QLabel(
            "Локальная LLM работает офлайн через llama.cpp. Промпт, температура и лимит "
            "токенов применяются сразу; смена модели/контекста/потоков перезагрузит "
            "модель при следующем запросе."
        )
        ai_hint.setWordWrap(True)
        ai_hint.setStyleSheet("color:#6f9bb0; font-size:11px;")
        af.addRow("", ai_hint)
        self.ai_api_key.textChanged.connect(lambda _t: self._sync_text(self.ai_api_key, self.voice_api_key))
        self.voice_api_key.textChanged.connect(lambda _t: self._sync_text(self.voice_api_key, self.ai_api_key))
        tabs.addTab(ai_tab, "ИИ-модуль")

        # ---------------- Подключение и безопасность ----------------
        conn_tab = QWidget()
        cf = QVBoxLayout(conn_tab)
        cf.setSpacing(8)

        self.server_mode = QCheckBox(
            "Режим сервера: ПК постоянно принимает подключения (LAN + интернет)"
        )
        self.server_mode.setChecked(bool(self._cfg("mobile.server_mode", True)))
        cf.addWidget(self.server_mode)

        self.auto_tunnel = QCheckBox(
            "Автозапуск интернет-туннеля при старте JARVIS (доступ из любой сети)"
        )
        self.auto_tunnel.setChecked(bool(self._cfg("mobile.auto_tunnel", True)))
        cf.addWidget(self.auto_tunnel)

        self.require_approval = QCheckBox(
            "Steam Guard: подтверждать на ПК подключение каждого нового устройства"
        )
        self.require_approval.setChecked(bool(self._cfg("mobile.require_approval", True)))
        cf.addWidget(self.require_approval)

        conn_note = QLabel(
            "Доверенные устройства подключаются повторно без подтверждения. "
            "Пароль/код подтверждения приходит на телефон и показывается на ПК.\n"
            "Для постоянного адреса сервера заполните Cloudflare Tunnel Token/WS/API hostname "
            "в «Сервисах и ключах» (или используйте Tailscale IP). Иначе поднимается быстрый "
            "туннель Cloudflare — его адрес меняется после перезапуска ПК."
        )
        conn_note.setWordWrap(True)
        conn_note.setStyleSheet("color:#6f9bb0; font-size:11px;")
        cf.addWidget(conn_note)

        row_conn = QHBoxLayout()
        self.devices_btn = QPushButton("Безопасность / Устройства")
        self.devices_btn.clicked.connect(self._open_devices)
        self.qr_btn = QPushButton("QR для телефона")
        self.qr_btn.clicked.connect(self._open_qr)
        row_conn.addWidget(self.devices_btn)
        row_conn.addWidget(self.qr_btn)
        cf.addLayout(row_conn)

        self.tunnel_status = QLabel("")
        self.tunnel_status.setWordWrap(True)
        self.tunnel_status.setStyleSheet("color:#9defff; font-size:12px;")
        cf.addWidget(self.tunnel_status)
        self.tunnel_stop_btn = QPushButton("Остановить интернет-туннель")
        self.tunnel_stop_btn.clicked.connect(self._stop_tunnel)
        cf.addWidget(self.tunnel_stop_btn)

        firewall_note = QLabel(
            "Локальный Wi-Fi режим требует разрешения JARVIS в брандмауэре Windows "
            "(частные сети) и портов 8765/8080. Для работы из любой сети используйте "
            "«Через интернет» в окне QR либо Tailscale IP (100.x) в списке «Сеть»."
        )
        firewall_note.setWordWrap(True)
        firewall_note.setStyleSheet("color:#6f9bb0; font-size:11px;")
        cf.addWidget(firewall_note)

        self.fw_btn = QPushButton("Разрешить JARVIS в брандмауэре Windows (UAC)")
        self.fw_btn.clicked.connect(self._open_firewall)
        if os.name != "nt":
            self.fw_btn.setEnabled(False)
        cf.addWidget(self.fw_btn)
        cf.addStretch()
        tabs.addTab(conn_tab, "Подключение")

        # ---------------- Сервисы и API-ключи ----------------
        api_tab = QWidget()
        apif = QFormLayout(api_tab)
        apif.setSpacing(8)

        self.weather_city = QLineEdit(str(self._cfg("weather.city", "Москва") or "Москва"))
        apif.addRow("Город для погоды:", self.weather_city)

        service_defs = [
            ("OPENWEATHER_API_KEY", "OpenWeather API Key (погода, необязательно)", True),
            ("NEWS_API_KEY", "NewsAPI Key (новости, необязательно)", True),
            ("HOME_ASSISTANT_URL", "Home Assistant URL", False),
            ("HOME_ASSISTANT_TOKEN", "Home Assistant Token", True),
            ("CLOUDFLARE_TUNNEL_TOKEN", "Cloudflare Tunnel Token (стабильный адрес)", True),
            ("CLOUDFLARE_TUNNEL_WS_HOSTNAME", "Cloudflare WS hostname (jarvis-ws.example.com)", False),
            ("CLOUDFLARE_TUNNEL_API_HOSTNAME", "Cloudflare API hostname (jarvis-api.example.com)", False),
        ]
        for key, label, secret in service_defs:
            edit = QLineEdit(self._env_vals.get(key, os.environ.get(key, "")))
            if secret:
                edit.setEchoMode(QLineEdit.Password)
            self.key_fields[key] = (edit, secret, label)
            apif.addRow(label + ":", edit)

        self.show_keys = QCheckBox("Показать введённые ключи")
        self.show_keys.toggled.connect(self._toggle_keys_visibility)
        apif.addRow("", self.show_keys)

        keys_note = QLabel(
            "Все API-ключи необязательны: погода работает через Open-Meteo без ключа, "
            "новости — через RSS; локальный ИИ (Qwen2.5), голос Silero и распознавание Vosk "
            "работают офлайн.\nКлючи сохраняются в файл .env рядом с конфигом приложения."
        )
        keys_note.setWordWrap(True)
        keys_note.setStyleSheet("color:#6f9bb0; font-size:11px;")
        apif.addRow("", keys_note)

        self.services_test_btn = QPushButton("Проверить сервисы")
        self.services_test_btn.clicked.connect(self._test_services)
        apif.addRow("", self.services_test_btn)
        self.services_status = QLabel("")
        self.services_status.setWordWrap(True)
        self.services_status.setStyleSheet("color:#9defff; font-size:11px;")
        apif.addRow("", self.services_status)
        self.services_test_result.connect(self._on_services_result)

        if self.env_path is not None:
            env_label = QLabel(f"Файл: {self.env_path}")
            env_label.setWordWrap(True)
            env_label.setStyleSheet("color:#6f9bb0; font-size:11px;")
            apif.addRow("", env_label)
        tabs.addTab(api_tab, "Сервисы и ключи")

        # ---------------- Система ----------------
        sys_tab = QWidget()
        sf = QVBoxLayout(sys_tab)
        sf.setSpacing(8)

        self.autostart = QCheckBox("Запускать JARVIS при входе в Windows")
        self.autostart.setChecked(self._get_autostart())
        if os.name != "nt":
            self.autostart.setEnabled(False)
        sf.addWidget(self.autostart)

        self.auto_restart = QCheckBox("Автоматически перезапускаться после обновления с GitHub")
        self.auto_restart.setChecked(bool(self._cfg("updater.auto_restart", True)))
        sf.addWidget(self.auto_restart)

        row_sys = QHBoxLayout()
        self.logs_btn = QPushButton("Открыть папку логов")
        self.logs_btn.clicked.connect(self._open_logs)
        self.cfg_btn = QPushButton("Открыть config.json")
        self.cfg_btn.clicked.connect(self._open_config)
        row_sys.addWidget(self.logs_btn)
        row_sys.addWidget(self.cfg_btn)
        sf.addLayout(row_sys)

        row_sys2 = QHBoxLayout()
        self.diag_btn = QPushButton("Собрать диагностику")
        self.diag_btn.clicked.connect(self._collect_diagnostics)
        self.upd_btn = QPushButton("Проверить обновления")
        self.upd_btn.clicked.connect(self._check_updates)
        self.reset_upd_btn = QPushButton("Сбросить автообновление")
        self.reset_upd_btn.clicked.connect(self._reset_overlay)
        row_sys2.addWidget(self.diag_btn)
        row_sys2.addWidget(self.upd_btn)
        row_sys2.addWidget(self.reset_upd_btn)
        sf.addLayout(row_sys2)
        self.update_status = QLabel("")
        self.update_status.setWordWrap(True)
        self.update_status.setStyleSheet("color:#9defff; font-size:11px;")
        sf.addWidget(self.update_status)
        self.update_check_result.connect(self._on_update_check_result)

        try:
            from core import __version__ as _ver
            try:
                from core import updater as _upd
                _us = _upd.update_summary()
                _ov = f" · overlay: {str(_us.get('commit') or '')[:8]}" if _us.get("has_overlay") else " · overlay не активен"
            except Exception:
                _ov = ""
            self.version_label = QLabel(f"Версия: JARVIS Ultimate v{_ver}{_ov}")
        except Exception:
            self.version_label = QLabel("")
        self.version_label.setWordWrap(True)
        self.version_label.setStyleSheet("color:#6f9bb0; font-size:11px;")
        sf.addWidget(self.version_label)

        try:
            from core.paths import app_home
            self.paths_label = QLabel(f"Рабочий каталог: {app_home()}")
        except Exception:
            self.paths_label = QLabel("")
        self.paths_label.setWordWrap(True)
        self.paths_label.setStyleSheet("color:#6f9bb0; font-size:11px;")
        sf.addWidget(self.paths_label)
        sf.addStretch()
        tabs.addTab(sys_tab, "Система")

        # ---------------- Кнопки ----------------
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.save_btn = QPushButton("Сохранить")
        self.save_btn.clicked.connect(self._save)
        self.close_btn = QPushButton("Закрыть")
        self.close_btn.clicked.connect(self.close)
        btn_row.addWidget(self.save_btn)
        btn_row.addWidget(self.close_btn)
        root.addLayout(btn_row)

        self._refresh_tunnel_status()

    # ------------------------------------------------------------------ helpers
    def _cfg(self, key: str, default=None):
        try:
            return self.brain.config.get(key, default)
        except Exception:
            return default

    def _get_autostart(self) -> bool:
        if os.name != "nt":
            return False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ) as key:
                winreg.QueryValueEx(key, "JARVIS Ultimate")
                return True
        except Exception:
            return False

    def _set_autostart(self, enabled: bool):
        if os.name != "nt":
            return
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    exe = sys.executable
                    if str(exe).lower().endswith((".py", ".pyw")):
                        cmd = f'"{exe}" "{sys.argv[0]}"'
                    else:
                        cmd = f'"{exe}"'
                    winreg.SetValueEx(key, "JARVIS Ultimate", 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, "JARVIS Ultimate")
                    except FileNotFoundError:
                        pass
        except Exception:
            pass

    def _refresh_tunnel_status(self):
        try:
            from core.tunnel import get_tunnel_manager
            st = get_tunnel_manager(self.brain).state()
        except Exception:
            st = {}
        if st.get("running"):
            self.tunnel_status.setText(
                f"Туннель активен:\nWS: {st.get('ws_url')}\nAPI: {st.get('api_url')}"
            )
            self.tunnel_stop_btn.setEnabled(True)
        else:
            self.tunnel_status.setText("Интернет-туннель не запущен (запускается в окне QR → «Через интернет»)")
            self.tunnel_stop_btn.setEnabled(False)

    def _open_firewall(self):
        """Добавить правила брандмауэра Windows для JARVIS (порты 8765/8080 и exe)."""
        if os.name != "nt":
            return
        try:
            import tempfile
            from pathlib import Path as _P
            exe = sys.executable
            exe_ps = str(exe).replace("'", "''")
            ps = (
                "$ErrorActionPreference='Stop'; "
                "foreach ($n in @('JARVIS Ultimate','JARVIS Ultimate WS 8765','JARVIS Ultimate API 8080')) "
                "{ Remove-NetFirewallRule -DisplayName $n -ErrorAction SilentlyContinue }; "
                "New-NetFirewallRule -DisplayName 'JARVIS Ultimate' -Direction Inbound "
                "-Action Allow -Profile Private,Domain -Program '" + exe_ps + "' | Out-Null; "
                "New-NetFirewallRule -DisplayName 'JARVIS Ultimate WS 8765' -Direction Inbound "
                "-Action Allow -Profile Private,Domain -Protocol TCP -LocalPort 8765 | Out-Null; "
                "New-NetFirewallRule -DisplayName 'JARVIS Ultimate API 8080' -Direction Inbound "
                "-Action Allow -Profile Private,Domain -Protocol TCP -LocalPort 8080 | Out-Null; "
                "Write-Output 'OK'"
            )
            script_path = _P(tempfile.gettempdir()) / "jarvis_firewall_rules.ps1"
            script_path.write_text(ps, encoding="utf-8-sig")
            sp = str(script_path).replace("'", "''")
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                   f"Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','{sp}'"]
            subprocess.run(cmd, timeout=90)
            QMessageBox.information(
                self, "Брандмауэр",
                "Правила добавлены (если UAC был подтверждён).\n"
                "Проверьте подключение по локальному IP."
            )
        except Exception as e:
            QMessageBox.warning(self, "Брандмауэр", f"Не удалось добавить правило: {e}")

    def _stop_tunnel(self):
        try:
            from core.tunnel import stop_all_tunnels
            stop_all_tunnels()
        except Exception:
            pass
        self._refresh_tunnel_status()

    def _test_microphone(self):
        idx_val = self.mic_combo.currentData()
        try:
            idx = None if idx_val in (None, "", "default") else int(idx_val)
        except Exception:
            idx = None
        self.mic_test_btn.setEnabled(False)
        self.mic_status.setText("Слушаю 4 секунды — скажите: «Джарвис, проверка связи»…")
        threading.Thread(target=self._mic_worker, args=(idx,), daemon=True).start()

    def _mic_worker(self, idx):
        try:
            import speech_recognition as sr
            mic = sr.Microphone(device_index=idx)
            rec = sr.Recognizer()
            with mic as source:
                rec.adjust_for_ambient_noise(source, duration=0.4)
                try:
                    audio = rec.listen(source, timeout=4.0, phrase_time_limit=5.0)
                except sr.WaitTimeoutError:
                    self.mic_test_result.emit(False, "Тишина: микрофон не услышал голос (проверьте устройство и разрешение)")
                    return
            raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
            try:
                import audioop
                peak = audioop.max(raw, 2)
            except Exception:
                peak = 1
            if peak < 80:
                self.mic_test_result.emit(False, f"Очень тихий сигнал (уровень {peak}) — микрофон молчит или не тот выбран")
                return
            text = ""
            vr = getattr(self.brain, "voice_recognizer", None)
            if vr is not None and getattr(vr, "vosk_model", None) is not None:
                try:
                    text = vr._recognize_vosk(audio) or ""
                except Exception:
                    text = ""
            if text:
                self.mic_test_result.emit(True, f"Услышано: «{text}» (уровень {peak})")
            else:
                self.mic_test_result.emit(True, f"Звук есть (уровень {peak}), но речь не распознана — говорите ближе/чётче")
        except Exception as e:
            self.mic_test_result.emit(False, f"Ошибка микрофона: {e}")

    def _on_mic_result(self, ok: bool, message: str):
        self.mic_test_btn.setEnabled(True)
        self.mic_status.setText(message)

    @staticmethod
    def _gpu_info_text() -> str:
        try:
            from ai import hardware_profile as hp
            vram = hp.detect_vram_gb() or {}
            name = vram.get("gpu_name") or vram.get("vendor") or "не обнаружена"
            gb = vram.get("vram_gb")
            if gb:
                return f"Обнаружено: {name}, {gb:.1f} ГБ VRAM. Снимите «Только CPU», чтобы использовать GPU (n_gpu_layers=auto)."
            return f"Видеокарта: {name}. Для CPU-режима оставьте «Только CPU»."
        except Exception:
            return ""

    def _on_model_preset_changed(self, _idx):
        data = self.model_preset.currentData()
        if data:
            self.model_path.setText(f"models/llm/{data}")

    def _check_model(self):
        path_text = self.model_path.text().strip()
        if not path_text:
            self.model_status.setText("Укажите путь к GGUF-модели или выберите пресет.")
            return
        self.model_check_btn.setEnabled(False)
        self.model_status.setText("Проверяю модель (наличие и SHA256)…")
        threading.Thread(target=self._model_check_worker, args=(path_text,), daemon=True).start()

    def _model_check_worker(self, path_text):
        try:
            from pathlib import Path
            from core.model_manager import verify_model_sha256
            roots = []
            try:
                from core.paths import app_home, bundle_root
                roots.append(app_home())
                b = bundle_root()
                if b is not None:
                    roots.extend([b, b / "_internal"])
            except Exception:
                pass
            try:
                if getattr(sys, "frozen", False):
                    exe = Path(sys.executable).resolve().parent
                    roots.extend([exe, exe / "_internal"])
            except Exception:
                pass
            roots.append(Path.cwd())
            cand = Path(path_text)
            found = None
            if cand.is_absolute() and cand.is_file():
                found = cand
            else:
                for r in roots:
                    try:
                        p = r / path_text
                        if p.is_file():
                            found = p
                            break
                    except Exception:
                        continue
            if found is None:
                self.model_check_result.emit(False, f"Файл модели не найден: {path_text}")
                return
            res = verify_model_sha256(str(found))
            status = res.get("status")
            ok = status in ("ok", "no_checksum")
            msg = (
                f"{res.get('message', '')}\nФайл: {found}\n"
                f"Размер: {res.get('size_mb', '?')} МБ"
            )
            self.model_check_result.emit(ok, msg)
        except Exception as e:
            self.model_check_result.emit(False, f"Ошибка проверки модели: {e}")

    def _on_model_check_result(self, ok, msg):
        self.model_check_btn.setEnabled(True)
        self.model_status.setText(msg)

    def _download_selected_model(self):
        data = self.model_preset.currentData()
        if not data:
            QMessageBox.information(self, "Модель", "Выберите пресет модели в списке.")
            return
        self.model_download_btn.setEnabled(False)
        self.model_check_btn.setEnabled(False)
        self.model_status.setText(f"Скачиваю {data}…")
        threading.Thread(target=self._model_download_worker, args=(data,), daemon=True).start()

    def _model_download_worker(self, file_name):
        try:
            from core.model_manager import MODEL_PRESETS, download_model
            key = next((p["key"] for p in MODEL_PRESETS if p["file"] == file_name), None)
            if not key:
                raise RuntimeError("Пресет не найден")
            res = download_model(
                key,
                progress_cb=lambda s: self.model_download_progress.emit(str(s)),
            )
            if res.get("status") == "ok":
                rel = res.get("relative_path") or f"models/llm/{file_name}"
                self.model_download_result.emit(True, f"Модель скачана: {rel}\n{res.get('message', '')}")
            else:
                self.model_download_result.emit(False, res.get("message", "Ошибка загрузки"))
        except Exception as e:
            self.model_download_result.emit(False, f"Ошибка загрузки модели: {e}")

    def _on_model_download_progress(self, text):
        self.model_status.setText(f"Загрузка модели: {text}")

    def _on_model_download_result(self, ok, msg):
        self.model_download_btn.setEnabled(True)
        self.model_check_btn.setEnabled(True)
        self.model_status.setText(msg)
        if ok:
            rel = msg.splitlines()[0].replace("Модель скачана:", "").strip()
            if rel:
                self.model_path.setText(rel)
            try:
                cfg = self.brain.config
                cfg.set("ai.llama_cpp.model_path", rel)
                cfg.save()
                from core.settings_hooks import apply_runtime_settings
                apply_runtime_settings(self.brain)
            except Exception:
                pass

    def _download_vosk_large(self):
        self.vosk_btn.setEnabled(False)
        self.vosk_status.setText("Скачиваю модель Vosk 0.42…")
        threading.Thread(target=self._vosk_download_worker, daemon=True).start()

    def _vosk_download_worker(self):
        try:
            from core.model_manager import download_vosk_large
            res = download_vosk_large(
                progress_cb=lambda s: self.vosk_download_progress.emit(str(s)),
            )
            if res.get("status") == "ok":
                rel = res.get("relative_path") or "models/vosk/vosk-model-ru-0.42"
                try:
                    cfg = self.brain.config
                    cfg.set("voice.vosk.model_path", rel)
                    cfg.save()
                except Exception:
                    pass
                self.vosk_download_result.emit(True, res.get("message", "Модель Vosk установлена"))
            else:
                self.vosk_download_result.emit(False, res.get("message", "Ошибка загрузки Vosk"))
        except Exception as e:
            self.vosk_download_result.emit(False, f"Ошибка загрузки Vosk: {e}")

    def _on_vosk_download_result(self, ok, msg):
        self.vosk_btn.setEnabled(True)
        self.vosk_status.setText(msg)

    def _test_services(self):
        vals = {}
        for k, (edit, _secret, _label) in self.key_fields.items():
            vals[k] = edit.text().strip()
        city = self.weather_city.text().strip() or "Москва"
        self.services_test_btn.setEnabled(False)
        self.services_status.setText("Проверяю сервисы (погода, новости, Home Assistant)…")
        threading.Thread(target=self._services_worker, args=(vals, city), daemon=True).start()

    def _on_services_result(self, text):
        self.services_test_btn.setEnabled(True)
        self.services_status.setText(text)

    def _services_worker(self, vals, city):
        lines = []
        saved_env = {}
        keys = ["OPENWEATHER_API_KEY", "NEWS_API_KEY", "HOME_ASSISTANT_URL", "HOME_ASSISTANT_TOKEN"]
        try:
            for k in keys:
                saved_env[k] = os.environ.get(k)
                os.environ[k] = vals.get(k, "")
            # Погода
            try:
                wm = getattr(self.brain, "weather_module", None)
                if wm is not None:
                    wm.cache = {}
                    res = wm.get_weather(city)
                    if res.get("status") == "ok":
                        lines.append(
                            f"Погода: OK — {res.get('city')}, {res.get('temperature')}°C, "
                            f"{res.get('description')} ({res.get('source', '?')})"
                        )
                    else:
                        lines.append(f"Погода: ошибка — {res.get('message')}")
                else:
                    lines.append("Погода: модуль не загружен")
            except Exception as e:
                lines.append(f"Погода: ошибка — {e}")
            # Новости
            try:
                from modules.news import NewsModule
                nm = NewsModule(self.brain)
                res = nm.get_top_headlines(page_size=2)
                if res.get("status") == "ok":
                    lines.append(f"Новости: OK — {res.get('total', len(res.get('articles', [])))} шт. ({res.get('source', '?')})")
                else:
                    lines.append(f"Новости: ошибка — {res.get('message')}")
            except Exception as e:
                lines.append(f"Новости: ошибка — {e}")
            # Home Assistant
            url = vals.get("HOME_ASSISTANT_URL", "").strip().rstrip("/")
            token = vals.get("HOME_ASSISTANT_TOKEN", "").strip()
            if url and token:
                try:
                    import requests
                    r = requests.get(f"{url}/api/states", headers={"Authorization": f"Bearer {token}"}, timeout=6)
                    if r.status_code == 200:
                        lines.append(f"Home Assistant: OK — устройств: {len(r.json())}")
                    else:
                        lines.append(f"Home Assistant: ошибка HTTP {r.status_code}")
                except Exception as e:
                    lines.append(f"Home Assistant: ошибка — {e}")
            else:
                lines.append("Home Assistant: не настроен (необязательно)")
        finally:
            for k, v in saved_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        text = "\n".join(lines) or "Проверка завершена"
        self.services_test_result.emit(text)

    def _collect_diagnostics(self):
        try:
            from core.diagnostics import create_diagnostics_zip
            res = create_diagnostics_zip(self.brain)
            if res.get("status") == "ok":
                QMessageBox.information(
                    self, "Диагностика",
                    f"Архив диагностики создан:\n{res.get('path')}\n\n"
                    "Он не содержит значений API-ключей и токенов."
                )
            else:
                QMessageBox.warning(self, "Диагностика", res.get("message", "Ошибка"))
        except Exception as e:
            QMessageBox.warning(self, "Диагностика", f"Не удалось собрать диагностику: {e}")

    def _check_updates(self):
        self.upd_btn.setEnabled(False)
        self.update_status.setText("Проверяю обновления…")
        threading.Thread(target=self._update_worker, daemon=True).start()

    def _update_worker(self):
        try:
            from core import updater
            res = updater.apply_update(verbose=False)
            status = res.get("status")
            if status == "updated":
                msg = (
                    f"Загружено обновлений: {len(res.get('downloaded', []))} "
                    f"(проверено SHA: {res.get('verified', 0)}). Перезапустите JARVIS."
                )
            elif status == "up-to-date":
                msg = "Обновлений нет — у вас последняя версия."
            elif status == "disabled":
                msg = "Автообновление отключено (JARVIS_AUTO_UPDATE=0)."
            elif status == "offline":
                msg = "Нет связи с GitHub для проверки обновлений."
            else:
                failed = res.get("failed") or []
                msg = f"Статус: {status}" + (f"; ошибок: {len(failed)}" if failed else "")
            self.update_check_result.emit(msg)
        except Exception as e:
            self.update_check_result.emit(f"Ошибка проверки обновлений: {e}")

    def _on_update_check_result(self, msg):
        self.upd_btn.setEnabled(True)
        self.update_status.setText(msg)

    def _reset_overlay(self):
        res = QMessageBox.question(
            self, "Сброс автообновления",
            "Удалить скачанные overlay-обновления и вернуться к встроенной версии?\n"
            "Изменения применятся после перезапуска JARVIS.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if res != QMessageBox.Yes:
            return
        try:
            from core import updater
            updater.reset_overlay()
            self.update_status.setText("Overlay сброшен. Перезапустите JARVIS.")
        except Exception as e:
            self.update_status.setText(f"Не удалось сбросить overlay: {e}")

    def _preview_voice(self):
        try:
            self._apply_voice_choice()
            sp = getattr(self.brain, "voice_speaker", None)
            if sp is not None:
                sp.speak("Слушаю, Сэр. Настройки голоса применены.")
        except Exception as e:
            self.mic_status.setText(f"Не удалось переключить голос: {e}")

    def _apply_voice_choice(self):
        sp = getattr(self.brain, "voice_speaker", None)
        if sp is None:
            return
        engine = self.tts_engine.currentData() or "silero"
        if engine == "silero":
            spk = self.silero_speaker.currentData() or "aidar"
            res = sp.set_voice(f"silero:{spk}")
        else:
            name = self.piper_voice.currentData()
            if not name:
                try:
                    voices = sp.available_voices() if hasattr(sp, "available_voices") else []
                except Exception:
                    voices = []
                if voices:
                    name = voices[0].name
            if name:
                res = sp.set_voice(f"piper:{name}")
            else:
                if getattr(sp, "engine_name", None) != "piper":
                    raise RuntimeError("Голоса Piper не найдены в models/tts")
                res = {"status": "ok"}
        if isinstance(res, dict) and res.get("status") == "error":
            raise RuntimeError(res.get("message", "ошибка"))

    def _open_devices(self):
        try:
            from ui.devices_dialog import DevicesDialog
            dlg = DevicesDialog(self.brain, self)
            dlg.exec_()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _open_qr(self):
        try:
            from ui.qr_dialog import QRDialog
            if getattr(self, "_qr_dialog", None) is not None:
                self._qr_dialog.refresh()
                self._qr_dialog.show()
                self._qr_dialog.raise_()
                return
            self._qr_dialog = QRDialog(self.brain, self)
            self._qr_dialog.show()
            self._qr_dialog.raise_()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _open_logs(self):
        try:
            from core.paths import app_home
            p = app_home() / "logs"
            p.mkdir(parents=True, exist_ok=True)
            self._open_path(p)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _open_config(self):
        try:
            from core.paths import _resolve_config_path
            self._open_path(_resolve_config_path("config.json"))
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    @staticmethod
    def _open_path(path):
        if os.name == "nt":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def _read_env(self):
        values = {}
        try:
            if self.env_path is not None and self.env_path.is_file():
                for line in self.env_path.read_text(encoding="utf-8", errors="replace").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    values[k] = v
        except Exception:
            pass
        return values

    def _sync_text(self, src: QLineEdit, dst: QLineEdit):
        if getattr(self, "_syncing_openai", False):
            return
        self._syncing_openai = True
        try:
            if src.text() != dst.text():
                dst.setText(src.text())
        finally:
            self._syncing_openai = False

    def _toggle_keys_visibility(self, checked: bool):
        for edit, secret, _label in getattr(self, "key_fields", {}).values():
            if secret:
                edit.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
        try:
            self.ai_api_key.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
        except Exception:
            pass

    @staticmethod
    def _env_quote(value: str) -> str:
        value = str(value or "")
        if value == "":
            return ""
        if any(ch in value for ch in " #\"'\n\r"):
            return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
        return value

    def _save_env(self):
        new_vals = {}
        for key, (edit, _secret, _label) in getattr(self, "key_fields", {}).items():
            new_vals[key] = edit.text().strip()
        error = None
        if self.env_path is not None:
            existing_lines = []
            written = set()
            try:
                if self.env_path.is_file():
                    for line in self.env_path.read_text(encoding="utf-8", errors="replace").splitlines():
                        stripped = line.strip()
                        if stripped and not stripped.startswith("#") and "=" in stripped:
                            k = stripped.split("=", 1)[0].strip()
                            if k in new_vals:
                                if k not in written:
                                    existing_lines.append(f"{k}={self._env_quote(new_vals[k])}")
                                    written.add(k)
                                continue
                        existing_lines.append(line)
            except Exception:
                existing_lines = []
            for k, v in new_vals.items():
                if k not in written:
                    existing_lines.append(f"{k}={self._env_quote(v)}")
            try:
                self.env_path.parent.mkdir(parents=True, exist_ok=True)
                self.env_path.write_text("\n".join(existing_lines).rstrip() + "\n", encoding="utf-8")
            except Exception as e:
                error = e
        # Применить в текущем процессе (даже если запись .env не удалась)
        for k, v in new_vals.items():
            if v:
                os.environ[k] = v
            else:
                os.environ.pop(k, None)
        if error is not None:
            raise RuntimeError(f"Не удалось сохранить .env: {error}")

    def _save(self):
        cfg = self.brain.config
        try:
            th_text = self.n_threads.text().strip() or "auto"
            if th_text.lower() == "auto":
                th_value = "auto"
            else:
                try:
                    th_value = int(th_text)
                except ValueError:
                    QMessageBox.warning(self, "Настройки", "Потоки CPU: введите число или auto.")
                    return
                if th_value < 1 or th_value > 256:
                    QMessageBox.warning(self, "Настройки", "Потоки CPU должны быть от 1 до 256.")
                    return

            mic_val = self.mic_combo.currentData()
            mic_index = None
            if mic_val not in (None, "", "default"):
                try:
                    mic_index = int(mic_val)
                except (TypeError, ValueError):
                    mic_index = None

            # Голос (ошибка Silero не мешает сохранить остальные настройки)
            try:
                self._apply_voice_choice()
            except Exception as e:
                QMessageBox.warning(self, "Голос", f"Не удалось применить голос: {e}")

            voice_prompt = self.voice_prompt.toPlainText().strip()
            ai_prompt = self.ai_prompt.toPlainText().strip()
            provider = self.ai_provider.currentData() or "local"
            model = self.ai_model.text().strip() or "gpt-4o-mini"

            cfg.set("voice.wake_word", self.wake_word.text().strip() or "джарвис")
            cfg.set("voice.prompt", voice_prompt)
            cfg.set("voice.microphone_index", mic_index if mic_index is not None else "default")
            cfg.set("voice.energy_threshold", int(self.energy_threshold.value()))
            cfg.set("weather.city", self.weather_city.text().strip() or "Москва")

            engine = self.tts_engine.currentData() or "silero"
            cfg.set("tts.primary_engine", engine)
            if engine == "silero":
                cfg.set("tts.silero.speaker", self.silero_speaker.currentData() or "aidar")
            else:
                pname = self.piper_voice.currentData()
                if pname:
                    cfg.set("tts.piper.model_path", f"models/tts/{pname}")

            # Микрофон: переключить работающий распознаватель
            vr = getattr(self.brain, "voice_recognizer", None)
            if vr is not None and hasattr(vr, "set_microphone"):
                res = vr.set_microphone(mic_index)
                if isinstance(res, dict) and res.get("status") == "error":
                    QMessageBox.warning(self, "Микрофон", res.get("message", "не удалось переключить микрофон"))
            if vr is not None and hasattr(vr, "apply_audio_config"):
                try:
                    vr.apply_audio_config()
                except Exception:
                    pass

            # ИИ-модуль
            cfg.set("ai.provider", provider)
            cfg.set("ai.model", model)
            cfg.set("ai.system_prompt", ai_prompt)
            cfg.set("ai.api_key", "")
            cfg.set("ai.llama_cpp.model_path", self.model_path.text().strip())
            cfg.set("ai.llama_cpp.cpu_only", bool(self.cpu_only.isChecked()))
            cfg.set("ai.llama_cpp.n_gpu_layers", 0 if self.cpu_only.isChecked() else "auto")
            cfg.set("ai.llama_cpp.lazy_load", bool(self.lazy_load.isChecked()))
            cfg.set("ai.llama_cpp.n_ctx", int(self.n_ctx.value()))
            cfg.set("ai.llama_cpp.n_threads", th_value)
            cfg.set("ai.llama_cpp.max_tokens", int(self.max_tokens.value()))
            cfg.set("ai.llama_cpp.temperature", float(self.temperature.value()))

            # Подключение/безопасность
            cfg.set("mobile.server_mode", bool(self.server_mode.isChecked()))
            cfg.set("mobile.auto_tunnel", bool(self.auto_tunnel.isChecked()))
            cfg.set("mobile.require_approval", bool(self.require_approval.isChecked()))
            cfg.set("updater.auto_restart", bool(self.auto_restart.isChecked()))
            cfg.save()

            env_error = None
            try:
                self._save_env()
            except Exception as e:
                env_error = e

            # Применить настройки к работающим модулям (промпты/ключи/провайдер/сервисы)
            try:
                from core.settings_hooks import apply_runtime_settings
                apply_runtime_settings(self.brain)
            except Exception as e:
                if env_error is None:
                    env_error = e

            self._set_autostart(bool(self.autostart.isChecked()))
            self._refresh_tunnel_status()
            if env_error is not None:
                QMessageBox.warning(
                    self, "Настройки",
                    f"Настройки сохранены, но не всё применилось:\n{env_error}"
                )
            elif provider == "openai" and not os.environ.get("OPENAI_API_KEY", "").strip():
                QMessageBox.information(
                    self, "Настройки",
                    "Настройки сохранены.\nПровайдер OpenAI выбран, но API-ключ не указан — "
                    "облачные запросы не будут работать, пока ключ не добавлен."
                )
            else:
                QMessageBox.information(self, "Настройки", "Настройки сохранены.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка сохранения", str(e))
