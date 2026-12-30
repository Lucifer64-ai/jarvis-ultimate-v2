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

    def __init__(self, brain, parent=None):
        super().__init__(parent)
        self.brain = brain
        self.setWindowTitle("JARVIS — Настройки")
        self.resize(680, 580)
        self.setStyleSheet("""
            QDialog { background-color: #06101c; color: #e6f4ff; }
            QLabel { color: #e6f4ff; }
            QTabWidget::pane { border: 1px solid #0e4d6e; border-radius: 6px; }
            QTabBar::tab { background: #0a1a2b; color: #bfe9ff; padding: 8px 14px; }
            QTabBar::tab:selected { background: #0b5d86; color: #ffffff; }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
                background-color: #0a1a2b; color: #e6f4ff;
                border: 1px solid #0e4d6e; border-radius: 4px; padding: 4px;
            }
            QCheckBox { color: #bfe9ff; }
            QPushButton {
                background-color: #0b73b5; color: #ffffff; border: none;
                border-radius: 6px; padding: 7px 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1192df; }
            QPushButton:disabled { background-color: #1c3a50; color: #7a9bb3; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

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
        self.mic_test_btn = QPushButton("🎤 Проверить микрофон (4 сек)")
        self.mic_test_btn.clicked.connect(self._test_microphone)
        self.voice_test_btn = QPushButton("🔊 Прослушать голос")
        self.voice_test_btn.clicked.connect(self._preview_voice)
        mic_row.addWidget(self.mic_test_btn)
        mic_row.addWidget(self.voice_test_btn)
        vf.addRow("", mic_row)

        self.mic_status = QLabel("")
        self.mic_status.setWordWrap(True)
        self.mic_status.setStyleSheet("color:#9fdcff; font-size:12px;")
        vf.addRow("", self.mic_status)
        self.mic_test_result.connect(self._on_mic_result)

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

        self.cpu_only = QCheckBox("Только CPU (видеокарта остаётся свободной)")
        self.cpu_only.setChecked(bool(self._cfg("ai.llama_cpp.cpu_only", True)))
        af.addRow("", self.cpu_only)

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
        ai_hint.setStyleSheet("color:#6fa8c9; font-size:11px;")
        af.addRow("", ai_hint)
        self.ai_api_key.textChanged.connect(lambda _t: self._sync_text(self.ai_api_key, self.voice_api_key))
        self.voice_api_key.textChanged.connect(lambda _t: self._sync_text(self.voice_api_key, self.ai_api_key))
        tabs.addTab(ai_tab, "ИИ-модуль")

        # ---------------- Подключение и безопасность ----------------
        conn_tab = QWidget()
        cf = QVBoxLayout(conn_tab)
        cf.setSpacing(8)

        self.require_approval = QCheckBox(
            "Steam Guard: подтверждать на ПК подключение каждого нового устройства"
        )
        self.require_approval.setChecked(bool(self._cfg("mobile.require_approval", True)))
        cf.addWidget(self.require_approval)

        conn_note = QLabel(
            "Доверенные устройства подключаются повторно без подтверждения. "
            "Пароль/код подтверждения приходит на телефон и показывается на ПК."
        )
        conn_note.setWordWrap(True)
        conn_note.setStyleSheet("color:#6fa8c9; font-size:11px;")
        cf.addWidget(conn_note)

        row_conn = QHBoxLayout()
        self.devices_btn = QPushButton("🛡 Безопасность / Устройства")
        self.devices_btn.clicked.connect(self._open_devices)
        self.qr_btn = QPushButton("📱 QR для телефона")
        self.qr_btn.clicked.connect(self._open_qr)
        row_conn.addWidget(self.devices_btn)
        row_conn.addWidget(self.qr_btn)
        cf.addLayout(row_conn)

        self.tunnel_status = QLabel("")
        self.tunnel_status.setWordWrap(True)
        self.tunnel_status.setStyleSheet("color:#9fdcff; font-size:12px;")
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
        firewall_note.setStyleSheet("color:#6fa8c9; font-size:11px;")
        cf.addWidget(firewall_note)

        self.fw_btn = QPushButton("🛡 Разрешить JARVIS в брандмауэре Windows (нужен UAC)")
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

        service_defs = [
            ("OPENWEATHER_API_KEY", "OpenWeather API Key (погода)", True),
            ("NEWS_API_KEY", "NewsAPI Key (новости)", True),
            ("HOME_ASSISTANT_URL", "Home Assistant URL", False),
            ("HOME_ASSISTANT_TOKEN", "Home Assistant Token", True),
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
            "Все API-ключи необязательны: локальный ИИ (Qwen2.5), голос Silero и "
            "распознавание Vosk работают офлайн без ключей и интернета.\n"
            "Ключи сохраняются в файл .env рядом с конфигом приложения."
        )
        keys_note.setWordWrap(True)
        keys_note.setStyleSheet("color:#6fa8c9; font-size:11px;")
        apif.addRow("", keys_note)

        if self.env_path is not None:
            env_label = QLabel(f"Файл: {self.env_path}")
            env_label.setWordWrap(True)
            env_label.setStyleSheet("color:#6fa8c9; font-size:11px;")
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

        row_sys = QHBoxLayout()
        self.logs_btn = QPushButton("📂 Открыть папку логов")
        self.logs_btn.clicked.connect(self._open_logs)
        self.cfg_btn = QPushButton("📄 Открыть config.json")
        self.cfg_btn.clicked.connect(self._open_config)
        row_sys.addWidget(self.logs_btn)
        row_sys.addWidget(self.cfg_btn)
        sf.addLayout(row_sys)

        try:
            from core.paths import app_home
            self.paths_label = QLabel(f"Рабочий каталог: {app_home()}")
        except Exception:
            self.paths_label = QLabel("")
        self.paths_label.setWordWrap(True)
        self.paths_label.setStyleSheet("color:#6fa8c9; font-size:11px;")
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

            # ИИ-модуль
            cfg.set("ai.provider", provider)
            cfg.set("ai.model", model)
            cfg.set("ai.system_prompt", ai_prompt)
            cfg.set("ai.api_key", "")
            cfg.set("ai.llama_cpp.model_path", self.model_path.text().strip())
            cfg.set("ai.llama_cpp.cpu_only", bool(self.cpu_only.isChecked()))
            cfg.set("ai.llama_cpp.lazy_load", bool(self.lazy_load.isChecked()))
            cfg.set("ai.llama_cpp.n_ctx", int(self.n_ctx.value()))
            cfg.set("ai.llama_cpp.n_threads", th_value)
            cfg.set("ai.llama_cpp.max_tokens", int(self.max_tokens.value()))
            cfg.set("ai.llama_cpp.temperature", float(self.temperature.value()))

            # Подключение/безопасность
            cfg.set("mobile.require_approval", bool(self.require_approval.isChecked()))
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
