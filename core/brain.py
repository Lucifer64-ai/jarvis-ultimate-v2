"""JARVIS Brain - Главный контроллер и обработка команд"""

import logging
import re
import time
from typing import Dict, Optional
from pathlib import Path

from core.config import Config
from core.event_bus import EventBus
from core.plugin_manager import PluginManager
from agents.agent_manager import AgentManager
from agents.file_saver import get_file_saver

try:
    from ai.jarvis_persona import phrase as _jarvis_phrase, greeting_by_hour as _jarvis_greeting
except Exception:  # pragma: no cover
    def _jarvis_phrase(key: str, **kwargs) -> str:
        return ""

    def _jarvis_greeting(hour: int) -> str:
        return "Добрый день, Сэр."


class JarvisBrain:
    """Главный контроллер и обработка команд JARVIS."""

    def __init__(self):
        self.logger = self._setup_logging()
        self.logger.info("Инициализация JARVIS Brain...")
        self.config = Config()
        self.event_bus = EventBus()
        self.plugin_manager = PluginManager(self)
        self.agent_manager = AgentManager()
        self.file_saver = get_file_saver()

        # Модули
        self.learning_manager = None
        self.windows_integration = None
        self.toast_notifications = None
        self.wake_word_service = None
        self.clean_desktop = None
        self.app_launcher = None
        self.hud = None
        self.weather_module = None
        self.currency_module = None
        self.news_module = None

        # Новые модули
        self.voice_recognizer = None
        self.command_processor = None
        self.process_manager = None
        self.network_manager = None
        self.ml_engine = None
        self.llm_router = None

        # Проактивный ассистент
        self.proactive_assistant = None
        self.system_monitor = None
        self.smart_home = None
        self.macro_automation = None
        self.file_organizer = None
        self.face_recognition = None
        self.user_memory = None
        self.holographic_hud = None

        # AI агенты/обучение
        self.game_agent = None
        self.vision = None

        # Мобильное подключение / задачи
        self.ws_server = None
        try:
            from core.task_store import get_task_store
            self.task_store = get_task_store()
        except Exception:
            self.task_store = None

        # Voice Personality
        self.voice_personality = None

        self.modules = {}
        self.running = False
        self.pending_destructive_action = None
        self.quiet_mode = False
        self._speaking_until = 0.0
        self._recent_spoken = []
        self._ui_status_callbacks = []
        self._quit_handler = None
        self.gui_enabled = self.config.get("ui.hud_enabled", True)
        self.logger.info("JARVIS Brain инициализирован")
        self._init_modules()
        self._init_voice()

    def _setup_logging(self):
        logger = logging.getLogger("JARVIS")
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(fmt)
            logger.addHandler(handler)
        logger.propagate = False
        # В оконной сборке stderr не виден — дублируем лог в logs/jarvis.log:
        # в пользовательский каталог и рядом с exe (чтобы логи было легко найти).
        try:
            import os
            import sys
            from pathlib import Path as _Path
            base = os.environ.get("JARVIS_HOME")
            if not base:
                base = (
                    str(_Path(os.environ.get("LOCALAPPDATA") or _Path.home()) / "JARVIS Ultimate")
                    if os.name == "nt"
                    else str(_Path.home() / ".local" / "share" / "jarvis-ultimate")
                )
            log_dirs = [_Path(base) / "logs"]
            if getattr(sys, "frozen", False):
                try:
                    log_dirs.append(_Path(sys.executable).resolve().parent / "logs")
                except Exception:
                    pass
            for logs_dir in log_dirs:
                try:
                    logs_dir.mkdir(parents=True, exist_ok=True)
                    log_file = str(logs_dir / "jarvis.log")
                    if not any(getattr(h, "baseFilename", None) == log_file for h in logger.handlers):
                        from logging.handlers import RotatingFileHandler
                        fh = RotatingFileHandler(
                            log_file, maxBytes=10 * 1024 * 1024, backupCount=3, encoding="utf-8"
                        )
                        fh.setFormatter(fmt)
                        logger.addHandler(fh)
                except Exception:
                    pass
        except Exception:
            pass
        return logger

    def _write_audit_log(self, action: str, command: str, result: Dict) -> None:
        """Записывает подтвержденные и отмененные опасные действия."""
        try:
            import json
            from datetime import datetime

            data_dir = Path("data")
            data_dir.mkdir(parents=True, exist_ok=True)
            entry = {
                "timestamp": datetime.now().isoformat(),
                "action": action,
                "command": command,
                "status": result.get("status", "ok") if isinstance(result, dict) else "ok",
            }
            with open(data_dir / "actions.log", "a", encoding="utf-8") as audit_file:
                audit_file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            self.logger.error(f"Не удалось записать аудит действия: {e}")

    def _init_modules(self):
        """Инициализация всех модулей системы."""
        # Windows интеграция
        try:
            from modules.windows_integration import WindowsIntegration
            self.windows_integration = WindowsIntegration(self)
            self.logger.info("Модуль Windows интеграции загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки Windows интеграции: {e}")
            self.windows_integration = None

        # Toast уведомления
        try:
            from modules.toast_notifications import ToastNotifications
            self.toast_notifications = ToastNotifications(self)
            self.logger.info("Модуль уведомлений загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля уведомлений: {e}")
            self.toast_notifications = None

        # Wake word сервис
        try:
            from modules.wake_word_service import WakeWordService
            self.wake_word_service = WakeWordService(self)
            self.logger.info("Модуль Wake word загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля wake word: {e}")
            self.wake_word_service = None

        # Clean Desktop
        try:
            from modules.clean_desktop import CleanDesktop
            self.clean_desktop = CleanDesktop(self)
            self.logger.info("Модуль Clean Desktop загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Clean Desktop: {e}")
            self.clean_desktop = None

        # App Launcher
        try:
            from modules.app_launcher import AppLauncher
            self.app_launcher = AppLauncher(self)
            self.logger.info("Модуль App Launcher загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля App Launcher: {e}")
            self.app_launcher = None

        # Process Manager
        try:
            from modules.process_manager import ProcessManager
            self.process_manager = ProcessManager(self)
            self.logger.info("Модуль Process Manager загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Process Manager: {e}")
            self.process_manager = None

        # Network Manager
        try:
            from modules.network_manager import NetworkManager
            self.network_manager = NetworkManager(self)
            self.logger.info("Модуль Network Manager загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Network Manager: {e}")
            self.network_manager = None

        # Mouse Control (управление мышкой)
        try:
            from modules.mouse_control import MouseControl
            self.mouse_control = MouseControl(self)
            self.logger.info("Модуль Mouse Control загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Mouse Control: {e}")
            self.mouse_control = None

        # Screen Analyzer (анализ экрана)
        try:
            from modules.screen_analyzer import ScreenAnalyzer
            self.screen_analyzer = ScreenAnalyzer(self)
            self.logger.info("Модуль Screen Analyzer загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Screen Analyzer: {e}")
            self.screen_analyzer = None

        # ML Engine (адаптивное обучение)
        try:
            from ai.adaptive_ml import AdaptiveMLEngine
            self.ml_engine = AdaptiveMLEngine(self)
            self.logger.info("Модуль ML Engine загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля ML Engine: {e}")
            self.ml_engine = None

        # Weather / Currency / News модули
        try:
            from modules.weather import WeatherModule
            self.weather_module = WeatherModule(self)
            self.logger.info("Модуль погоды загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля погоды: {e}")
            self.weather_module = None

        try:
            from modules.currency import CurrencyModule
            self.currency_module = CurrencyModule(self)
            self.logger.info("Модуль валют загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля валют: {e}")
            self.currency_module = None

        try:
            from modules.news import NewsModule
            self.news_module = NewsModule(self)
            self.logger.info("Модуль новостей загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля новостей: {e}")
            self.news_module = None


        # Инициализация LLM Router (OpenAI + Ollama)
        try:
            from ai.llm_router import LLMRouter
            self.llm_router = LLMRouter(self)
            self.logger.info("Модуль LLM Router загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки LLM Router: {e}")
            self.llm_router = None

        # Инициализация HUD (PyQt QWidget нельзя создавать до QApplication)
        try:
            from PyQt5.QtWidgets import QApplication as _QApplication
            if _QApplication.instance() is None:
                self.hud = None
                self.logger.info("HUD: QApplication ещё не создан, HUD будет создан в GUI-потоке")
            else:
                from hud.jarvis_hud import JarvisHUD
                self.hud = JarvisHUD(self)
                self.logger.info("Модуль HUD загружен")
        except ImportError:
            self.hud = None
        except Exception as e:
            self.logger.error(f"Ошибка загрузки HUD: {e}")
            self.hud = None

        # Voice Personality
        try:
            from modules.voice_personality import VoicePersonality
            self.voice_personality = VoicePersonality(self)
            self.logger.info("Модуль Voice Personality загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Voice Personality: {e}")
            self.voice_personality = None

        # Proactive Assistant
        try:
            from modules.proactive_assistant import ProactiveAssistant
            self.proactive_assistant = ProactiveAssistant(self)
            self.logger.info("Модуль Proactive Assistant загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Proactive Assistant: {e}")
            self.proactive_assistant = None

        # System Monitor
        try:
            from modules.system_monitor import SystemMonitor
            self.system_monitor = SystemMonitor(self)
            self.logger.info("Модуль System Monitor загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля System Monitor: {e}")
            self.system_monitor = None

        # Smart Home
        try:
            from modules.smart_home import SmartHome
            self.smart_home = SmartHome(self)
            self.logger.info("Модуль Smart Home загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Smart Home: {e}")
            self.smart_home = None

        # Macro Automation
        try:
            from modules.macro_automation import MacroAutomation
            self.macro_automation = MacroAutomation(self)
            self.logger.info("Модуль Macro Automation загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Macro Automation: {e}")
            self.macro_automation = None

        # File Organizer
        try:
            from modules.file_organizer import FileOrganizer
            self.file_organizer = FileOrganizer(self)
            self.logger.info("Модуль File Organizer загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля File Organizer: {e}")
            self.file_organizer = None

        # Face Recognition
        try:
            from modules.face_recognition import FaceRecognition
            self.face_recognition = FaceRecognition(self)
            self.logger.info("Модуль Face Recognition загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Face Recognition: {e}")
            self.face_recognition = None

        # User Memory
        try:
            from modules.user_memory import UserMemory
            self.user_memory = UserMemory(self)
            self.logger.info("Модуль User Memory загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля User Memory: {e}")
            self.user_memory = None

        # Holographic HUD
        try:
            from ui.holographic_hud import HolographicHUD
            self.holographic_hud = HolographicHUD(self)
            self.logger.info("Модуль Holographic HUD загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Holographic HUD: {e}")
            self.holographic_hud = None

        # System Control (полное управление компьютером)
        try:
            from modules.system_control import SystemControlModule
            self.system_control = SystemControlModule(self)
            self.logger.info("Модуль System Control загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля System Control: {e}")
            self.system_control = None

        # Desktop Control (громкость, сворачивание окон, горячие клавиши)
        try:
            from modules.desktop_control import DesktopControlModule
            self.desktop_control = DesktopControlModule(self)
            self.logger.info("Модуль Desktop Control загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Desktop Control: {e}")
            self.desktop_control = None

        # System Module (питание/блокировка через голосовые команды)
        try:
            from modules.system import SystemModule
            self.system_module = SystemModule(self)
            self.logger.info("Модуль System загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля System: {e}")
            self.system_module = None

        # Vision Module (анализ экрана через мультимодальную модель)
        try:
            from ai.vision import VisionModule
            api_key = (
                self.config.openai_api_key
                or self.config.get_env("OPENAI_API_KEY")
                or self.config.get("ai.api_key", "")
                or ""
            )
            self.vision = VisionModule(
                api_key=api_key,
                model=self.config.get("ai.vision_model", "gpt-4o-mini"),
            )
            self.logger.info("Модуль Vision загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля Vision: {e}")
            self.vision = None

        # AI Game / Desktop Agent (следит за экраном, управляет мышью/клавиатурой)
        try:
            from ai.game_agent import GameAgent
            self.game_agent = GameAgent(self)
            self.logger.info("Модуль AI Game Agent загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки AI Game Agent: {e}")
            self.game_agent = None

        # Learning Manager (координация обучающихся модулей)
        try:
            from ai.learning_manager import LearningManager
            self.learning_manager = LearningManager(self)
            self.logger.info("Модуль Learning Manager загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки Learning Manager: {e}")
            self.learning_manager = None

        # Реестр модулей для voice/commands.py и статуса
        self.modules = {
            "system": self.system_module,
            "desktop_control": self.desktop_control,
            "network": self.network_manager,
            "process": self.process_manager,
            "app_launcher": self.app_launcher,
            "clean_desktop": self.clean_desktop,
            "smart_home": self.smart_home,
        }

    def _init_voice(self):
        """Инициализация голосовых модулей."""
        # Voice Speaker (синтез речи)
        try:
            from voice.speaker import VoiceSpeaker
            self.voice_speaker = VoiceSpeaker(self)
            self.logger.info("Модуль синтеза речи загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля синтеза речи: {e}")
            self.voice_speaker = None

        # Voice Recognizer (распознавание речи)
        try:
            from voice.recognizer import VoiceRecognizer
            self.voice_recognizer = VoiceRecognizer(self)
            self.logger.info("Модуль распознавания речи загружен")
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля распознавания речи: {e}")
            self.voice_recognizer = None

        # Command Processor (обработка команд)
        try:
            from voice.command_processor import CommandProcessor
            self.command_processor = CommandProcessor(self)
            self.logger.info("Модуль обработки команд загружен")

            # Подключаем callbacks
            if self.voice_recognizer:
                self.voice_recognizer.on_speech_detected = self._on_speech_detected
                self.voice_recognizer.on_command_recognized = self._on_command_recognized
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модуля обработки команд: {e}")
            self.command_processor = None

    def _on_speech_detected(self, text: str):
        """Callback при обнаружении речи."""
        self.logger.info(f"Обнаружена речь: {text}")
        if self.toast_notifications:
            self.toast_notifications.show_toast("JARVIS", f"Слышу: {text[:50]}...")

    def _on_command_recognized(self, text: str, result: Dict):
        """Callback при распознавании команды."""
        self.logger.info(f"Команда распознана: {text} -> {result}")
        message = result.get("message") if isinstance(result, dict) else ""
        if message:
            self.speak(message)
        # Уведомить UI (чат), если окно открыто/свёрнуто в трей
        for cb in list(getattr(self, "_ui_message_callbacks", []) or []):
            try:
                cb(text, message or "")
            except Exception:
                pass

    @staticmethod
    def _normalize_speech_text(text: str) -> str:
        import re as _re
        s = str(text or "").lower().replace("ё", "е")
        s = _re.sub(r"[^a-zа-я0-9\s]", " ", s)
        return " ".join(s.split())

    def _note_spoken(self, text: str) -> None:
        """Запомнить озвученную фразу, чтобы распознать её эхо с микрофона."""
        norm = self._normalize_speech_text(text)
        if not norm:
            return
        now = time.time()
        recent = [x for x in (getattr(self, "_recent_spoken", []) or []) if now - x[0] < 15.0]
        recent.append((now, norm))
        self._recent_spoken = recent[-10:]
        self._speaking_until = max(getattr(self, "_speaking_until", 0.0), now + max(2.0, len(norm) / 10.0))

    def _mark_spoken_finished(self, text: str) -> None:
        """Отметить фактическое окончание озвучки (эхо-окно считается от него)."""
        norm = self._normalize_speech_text(text)
        now = time.time()
        try:
            recent = list(getattr(self, "_recent_spoken", []) or [])
            for i in range(len(recent) - 1, -1, -1):
                if recent[i][1] == norm:
                    recent[i] = (now, norm)
                    self._recent_spoken = recent
                    break
        except Exception:
            pass
        self._speaking_until = max(getattr(self, "_speaking_until", 0.0), now + 1.0)

    def is_tts_echo(self, text: str) -> bool:
        """Похожа ли распознанная фраза на только что озвученную JARVIS (эхо)."""
        norm = self._normalize_speech_text(text)
        if not norm:
            return False
        words = norm.split()
        if len(words) < 2:
            # Односложные ответы («подтвердить», «да») не считаем эхом —
            # иначе JARVIS не мог бы подтвердить опасное действие голосом.
            return False
        now = time.time()
        for ts, spoken in (getattr(self, "_recent_spoken", []) or []):
            if now - ts > 3.0:
                continue
            if norm in spoken:
                return True
            if len(words) >= 4:
                w = set(words)
                sp = set(spoken.split())
                if w and len(w & sp) / len(w) >= 0.85:
                    return True
        return False

    def register_status_callback(self, callback):
        """UI-колбэк для системных статусов (загрузка модели, уведомления)."""
        try:
            if not hasattr(self, "_ui_status_callbacks") or self._ui_status_callbacks is None:
                self._ui_status_callbacks = []
            if callback not in self._ui_status_callbacks:
                self._ui_status_callbacks.append(callback)
        except Exception:
            pass

    def _notify_ui_status(self, text: str):
        for cb in list(getattr(self, "_ui_status_callbacks", []) or []):
            try:
                cb(str(text))
            except Exception:
                pass

    def register_quit_handler(self, handler):
        """UI-обработчик корректного завершения приложения по команде «закройся»."""
        self._quit_handler = handler

    def register_device_approval_handler(self, handler):
        """Зарегистрировать UI-обработчик подтверждения нового устройства (Steam Guard-стиль)."""
        self._device_approval_handler = handler

    def request_device_approval(self, device_name: str, code: str, info: str = "") -> bool:
        """Запросить у пользователя подтверждение подключения нового устройства."""
        handler = getattr(self, "_device_approval_handler", None)
        if handler is None:
            try:
                self.logger.warning("Запрос подтверждения устройства, но окно JARVIS не запущено")
            except Exception:
                pass
            return False
        try:
            return bool(handler(device_name, code, info))
        except Exception as e:
            try:
                self.logger.error(f"Ошибка подтверждения устройства: {e}")
            except Exception:
                pass
            return False

    def speak(self, text: str):
        """Озвучить ответ J.A.R.V.I.S. (если голос включён в конфиге)."""
        if not text:
            return
        if not self.config.get("voice.enabled", True):
            return
        speaker = getattr(self, "voice_speaker", None)
        if speaker is None:
            return
        try:
            self._note_spoken(str(text))
            speaker.speak(str(text))
        except Exception as e:
            self.logger.debug(f"Озвучка недоступна: {e}")

    def execute_action(self, action: str) -> Dict:
        """Выполнение действия по имени (для CommandProcessor)."""
        self.logger.info(f"Выполнение действия: {action}")

        parts = action.split(".")
        if len(parts) != 2:
            return {"status": "error", "message": f"Неверный формат действия: {action}"}

        module_name, method_name = parts

        # Маршрутизация к модулям
        if module_name == "system":
            for candidate in (
                getattr(self, "system_control", None),
                getattr(self, "system_module", None),
                getattr(self, "windows_integration", None),
            ):
                if candidate:
                    method = getattr(candidate, method_name, None)
                    if callable(method):
                        return method()
            return {"status": "error", "message": "Модуль system недоступен"}

        elif module_name == "desktop":
            for candidate in (
                getattr(self, "desktop_control", None),
                self.clean_desktop,
            ):
                if candidate:
                    method = getattr(candidate, method_name, None)
                    if callable(method):
                        return method()
            return {"status": "error", "message": "Модуль desktop недоступен"}

        elif module_name == "voice":
            if self.voice_recognizer:
                method = getattr(self.voice_recognizer, method_name, None)
                if method:
                    return method()
            return {"status": "error", "message": "Модуль voice недоступен"}

        elif module_name == "info":
            if method_name == "get_time":
                from datetime import datetime
                now = datetime.now()
                return {"status": "ok", "message": f"Сейчас {now.strftime('%H:%M')}"}
            elif method_name == "get_date":
                from datetime import datetime
                now = datetime.now()
                return {"status": "ok", "message": f"Сегодня {now.strftime('%d.%m.%Y')}"}
            elif method_name == "get_weather":
                if self.weather_module:
                    return self.weather_module.get_weather("Москва")
                return {"status": "error", "message": "Модуль погоды недоступен"}
            return {"status": "error", "message": f"Неизвестное действие: {action}"}

        elif module_name == "app":
            if self.app_launcher:
                if method_name == "open_notepad":
                    return self._launch_app_with_report("блокнот")
                elif method_name == "open_calculator":
                    return self._launch_app_with_report("калькулятор")
                elif method_name == "open_browser":
                    return self._launch_app_with_report("браузер")
            return {"status": "error", "message": "Модуль app недоступен"}

        elif module_name == "process":
            if self.process_manager:
                method = getattr(self.process_manager, method_name, None)
                if method:
                    return method()
            return {"status": "error", "message": "Модуль process недоступен"}

        elif module_name == "network":
            if self.network_manager:
                method = getattr(self.network_manager, method_name, None)
                if method:
                    return method()
            return {"status": "error", "message": "Модуль network недоступен"}

        elif module_name == "sysctrl":
            if self.system_control:
                method = getattr(self.system_control, method_name, None)
                if method:
                    return method()
            return {"status": "error", "message": "Модуль sysctrl недоступен"}

        return {"status": "error", "message": f"Неизвестный модуль: {module_name}"}

    def _handle_agent_voice_command(self, text: str) -> Dict:
        """Обработка голосовых команд для управления агентами."""
        text_lower = text.lower()

        # Команда: список агентов
        if any(phrase in text_lower for phrase in ["какие агенты", "список агентов", "покажи агентов"]):
            agents = self.agent_manager.list_agents()
            agent_list = "\n".join([f"• {a['name']}: {a['description']}" for a in agents])
            return {
                "status": "success",
                "message": f"Активные агенты:\n{agent_list}",
                "type": "agent_list"
            }

        # Команда: история задач
        elif any(phrase in text_lower for phrase in ["история задач", "что делали агенты", "последние задачи"]):
            history = self.agent_manager.get_task_history()[:10]
            if not history:
                return {
                    "status": "success",
                    "message": "История задач пуста",
                    "type": "task_history"
                }

            task_list = "\n".join([
                f"• {h['timestamp'][:16]} - {h['agent']}: {h['task'][:50]}"
                for h in history
            ])
            return {
                "status": "success",
                "message": f"Последние задачи:\n{task_list}",
                "type": "task_history"
            }

        # Команда: возможности агента
        elif any(phrase in text_lower for phrase in ["возможности агента", "что может агент"]):
            for agent_name in ["Web Developer", "Programmer", "Data Analyst", "Designer", "DevOps"]:
                if agent_name.lower() in text_lower:
                    agent = self.agent_manager.get_agent(agent_name)
                    if agent:
                        capabilities = "\n".join([f"• {cap}" for cap in agent.capabilities])
                        return {
                            "status": "success",
                            "message": f"Возможности {agent_name}:\n{capabilities}",
                            "type": "agent_capabilities"
                        }

            return {
                "status": "error",
                "message": "Укажите имя агента: Web Developer, Programmer, Data Analyst, Designer или DevOps"
            }

        # Команда: статус агента
        elif any(phrase in text_lower for phrase in ["статус агента", "состояние агента"]):
            for agent_name in ["Web Developer", "Programmer", "Data Analyst", "Designer", "DevOps"]:
                if agent_name.lower() in text_lower:
                    agent = self.agent_manager.get_agent(agent_name)
                    if agent:
                        status = agent.get_status()
                        return {
                            "status": "success",
                            "message": f"Статус {agent_name}:\n• Активен: {status['is_active']}\n• Задач выполнено: {status['tasks_completed']}",
                            "type": "agent_status"
                        }

            return {
                "status": "error",
                "message": "Укажите имя агента"
            }

        return {
            "status": "error",
            "message": "Неизвестная команда управления агентами"
        }

    def _handle_agent_task(self, text: str) -> Dict:
        """Делегирование задачи через систему агентов."""
        self.logger.info(f"Передача задачи агенту: {text}")

        try:
            result = self.agent_manager.execute_task(text)

            if result.get('status') == 'success':
                files = result.get('files', {})
                if files:
                    self.logger.info(f"Создано файлов: {len(files)}")
                    save_result = self.file_saver.save_files(
                        files,
                        project_name=text,
                        agent_name=result.get('agent')
                    )
                    if save_result.get("status") != "success":
                        return {
                            "status": "error",
                            "message": save_result.get(
                                "message", "Не удалось сохранить созданные файлы"
                            ),
                            "agent": result.get('agent', 'Unknown')
                        }

                if self.toast_notifications:
                    self.toast_notifications.show_toast(
                        "JARVIS Agent",
                        f"Задача выполнена: {result.get('message', 'успешно')}",
                        duration=5000
                    )

                return {
                    "status": "success",
                    "message": result.get('message', 'Задача выполнена'),
                    "agent": result.get('agent', 'Unknown'),
                    "files_created": len(files),
                    "project_dir": save_result.get("project_dir") if files else None
                }
            else:
                return {
                    "status": "error",
                    "message": result.get('message', 'Ошибка выполнения задачи')
                }

        except Exception as e:
            self.logger.error(f"Ошибка при обработке задачи агентом: {e}")
            return {
                "status": "error",
                "message": f"Ошибка: {str(e)}"
            }

    def process_command(self, text: str) -> Dict:
        """Обработка голосовой или текстовой команды."""
        self.logger.info(f"Получена команда: {text}")
        text_lower = text.lower().strip()

        if text_lower in ("подтвердить", "подтверждаю", "да"):
            if self.pending_destructive_action:
                action = self.pending_destructive_action
                self.pending_destructive_action = None
                result = self._handle_system_control_commands(action)
                self._write_audit_log("confirmed", action, result)
                return result or {"status": "error", "message": "Ожидаемое действие недоступно"}
            if self.game_agent and self.game_agent._pending_task:
                return self.game_agent.confirm_pending()
            return {"status": "error", "message": "Нет команды, ожидающей подтверждения"}

        if text_lower in ("отмена", "отменить", "нет"):
            if self.pending_destructive_action:
                self.pending_destructive_action = None
                self._write_audit_log("cancelled", text_lower, {"status": "ok"})
                return {"status": "ok", "message": "Опасное действие отменено"}
            if self.game_agent and self.game_agent._pending_task:
                return self.game_agent.cancel_pending()
            if self.game_agent and self.game_agent.running:
                return self.game_agent.stop()

        import threading as _threading
        _hud_ok = (self.hud is not None and _threading.current_thread() is _threading.main_thread())
        if _hud_ok:
            self.hud.set_status("PROCESSING")
            self.hud.set_voice_active(True)

        # Сохраняем запрос в TaskStore (постоянная история задач/запросов)
        task = None
        try:
            if getattr(self, "task_store", None) is not None:
                task = self.task_store.add(text, source="text", status="pending")
        except Exception:
            task = None

        result = self._process_command_inner(text, text_lower)
        if _hud_ok:
            self.hud.set_status("IDLE")
            self.hud.set_voice_active(False)

        # Обновляем задачу результатом
        try:
            if task and getattr(self, "task_store", None) is not None:
                status = result.get("status", "ok") if isinstance(result, dict) else "ok"
                self.task_store.update(
                    task["id"],
                    status=status,
                    message=(result.get("message") if isinstance(result, dict) else str(result)),
                    result=result if isinstance(result, dict) else {"value": str(result)},
                    meta={"task": text},
                )
        except Exception:
            pass

        # Обучение: фиксируем команду в истории для анализа паттернов
        try:
            lm = getattr(self, "learning_manager", None)
            if lm and getattr(lm, "user_profile", None):
                lm.user_profile.log_command(text)
                lm.user_profile.update_activity()
        except Exception as e:
            self.logger.debug(f"Не удалось записать команду в историю обучения: {e}")
        return result

    def _handle_tasks_command(self) -> Dict:
        """Показать последние сохранённые запросы/задачи."""
        store = getattr(self, "task_store", None)
        if store is None:
            return {"status": "error", "message": "Хранилище задач недоступно"}
        tasks = store.list(limit=10)
        if not tasks:
            return {"status": "ok", "message": "Журнал задач пуст, Сэр."}
        lines = []
        for t in tasks:
            status = t.get("status", "?")
            mark = "✓" if status == "ok" else ("✗" if status == "error" else "…")
            lines.append(f"{mark} {t.get('created_at', '')[:16].replace('T', ' ')} — {t.get('request', '')}")
        return {"status": "ok", "message": "Последние запросы, Сэр:\n" + "\n".join(lines),
                "tasks": tasks, "stats": store.stats()}

    def _try_early_app_launch(self, text_lower: str):
        """Если фраза — «запусти/открой <известное приложение>», запустить сразу
        (до делегирования агентам) и вернуть доклад на телефон."""
        if not getattr(self, "app_launcher", None):
            return None
        low = text_lower.strip()
        if not any(low.startswith(p) or f" {p} " in f" {low} " for p in ("запусти", "открой")):
            return None
        # Не перехватывать специальные команды
        for skip in ("env", "переменные окружения", "худа", "голограмм", "настройк", "терминал"):
            if skip in low:
                return None
        cleaned = self.app_launcher._clean_app_name(low)
        apps = getattr(self.app_launcher, "apps", {})
        if cleaned in apps or any(k in cleaned for k in apps if len(k) >= 3):
            return self._launch_app_with_report(low)
        # Автопоиск установленных приложений (меню Пуск / реестр) по имени
        try:
            if cleaned and hasattr(self.app_launcher, "can_launch"):
                if self.app_launcher.can_launch(cleaned):
                    return self._launch_app_with_report(low)
        except Exception:
            pass
        return None

    def _launch_app_with_report(self, text_lower: str) -> Dict:
        """Запустить приложение по команде и отправить доклад на телефон."""
        try:
            app_name = self.app_launcher._clean_app_name(text_lower) or text_lower.strip()
        except Exception:
            app_name = text_lower.strip()
        result = self.app_launcher.launch(text_lower)
        try:
            ok = isinstance(result, dict) and result.get("status") == "ok"
            if ok:
                msg = result.get("message") or f"Запущено: {app_name}"
                result["launch_report"] = {"app": app_name, "launched": True, "message": msg}
                self.notify_phone(
                    "J.A.R.V.I.S.",
                    f"Сэр, {app_name} запущено. {msg}".strip(),
                    kind="launch",
                    data={"app": app_name, "message": msg},
                )
            else:
                err = result.get("message", "не удалось запустить") if isinstance(result, dict) else str(result)
                self.notify_phone(
                    "J.A.R.V.I.S.",
                    f"Сэр, не удалось запустить «{app_name}»: {err}",
                    kind="error",
                    data={"app": app_name, "error": err},
                )
        except Exception as e:
            self.logger.debug(f"launch report fail: {e}")
        return result

    def notify_phone(self, title: str, message: str, kind: str = "info",
                     data: Optional[Dict] = None) -> Dict:
        """Отправить push-уведомление (доклад) на телефон, если он подключён."""
        ws = getattr(self, "ws_server", None)
        if ws is None:
            return {"status": "skipped", "reason": "websocket сервер не запущен"}
        try:
            return ws.push_notification(title, message, kind=kind, data=data or {})
        except Exception as e:
            self.logger.debug(f"notify_phone fail: {e}")
            return {"status": "error", "message": str(e)}

    def _handle_destructive_request(self, text: str, text_lower: str):
        """Если команда опасная — вернуть запрос подтверждения, иначе None."""
        destructive_phrases = (
            "выключи компьютер", "выключи пк", "заверши работу",
            "перезагрузи компьютер", "перезагрузи пк", "рестарт",
            "спящий режим", "гибернация", "выход из системы",
            "режим сна", "усни", "уснуть", "выключи экран",
            "заблокируй экран", "заблокируй компьютер",
            "убеди процесс", "закрой процесс", "уничтожь процесс",
            "удали файл",
        )
        if any(phrase in text_lower for phrase in destructive_phrases):
            self.pending_destructive_action = text_lower
            self._write_audit_log("confirmation_required", text_lower, {"status": "pending"})
            return {
                "status": "confirmation_required",
                "message": "Это опасное действие, Сэр. Скажите «подтвердить» для выполнения или «отмена».",
            }
        return None

    def _schedule_restart(self, delay: float = 1.5):
        def _do():
            import time as _t
            _t.sleep(max(0.2, float(delay)))
            try:
                from core.restart import restart_self
                restart_self(delay=2.5)
            except Exception:
                pass
            try:
                handler = getattr(self, "_quit_handler", None)
                if callable(handler):
                    handler()
                else:
                    self.running = False
            except Exception:
                pass
        import threading as _th
        _th.Thread(target=_do, daemon=True, name="jarvis-restart").start()

    def _handle_control_commands(self, text_lower: str):
        """Локальные команды управления самим JARVIS (без LLM)."""
        restart_phrases = (
            "перезапустись", "перезапусти джарвис", "перезапусти jarvis",
            "перезагрузи джарвис", "перезагрузи jarvis",
        )
        if text_lower.strip() in restart_phrases:
            self._notify_ui_status("Перезапускаю JARVIS…")
            self._schedule_restart(delay=1.0)
            return {"status": "ok", "message": "Перезапускаю JARVIS, Сэр."}
        quit_phrases = (
            "закройся", "закрыйся", "закрой джарвис", "закрой jarvis",
            "выключись", "выход jarvis", "выход джарвис",
            "заверши работу джарвис", "заверши работу jarvis",
            "закрой себя", "выключи джарвис",
        )
        if text_lower in quit_phrases or text_lower.startswith("закройся") or text_lower.startswith("закрыйся"):
            self._notify_ui_status("Завершаю работу, Сэр.")
            handler = getattr(self, "_quit_handler", None)
            if callable(handler):
                import threading as _th
                _th.Timer(1.0, handler).start()
            else:
                self.running = False
            return {"status": "ok", "message": "Завершаю работу, Сэр."}
        if any(p in text_lower for p in ("выключи микрофон", "отключи микрофон", "перестань слушать")):
            try:
                if self.voice_recognizer:
                    self.voice_recognizer.stop_listening()
            except Exception:
                pass
            return {"status": "ok", "message": "Микрофон выключен, Сэр. Для включения скажите «включи микрофон»."}
        if any(p in text_lower for p in ("включи микрофон", "начни слушать")):
            try:
                if self.voice_recognizer:
                    self.voice_recognizer.start_listening()
            except Exception:
                pass
            return {"status": "ok", "message": "Микрофон включён, Сэр."}
        return None

    def _handle_add_app_command(self, text: str) -> Dict:
        if not getattr(self, "app_launcher", None):
            return {"status": "error", "message": "Модуль запуска приложений недоступен"}
        raw = re.sub(
            r"^(джарвис[,\s]+)?(добавь|добавить)\s+приложение\s*",
            "", text.strip(), flags=re.IGNORECASE,
        ).strip()
        if not raw:
            return {"status": "error", "message": "Укажите название: «добавь приложение фотошоп»"}
        name, path = raw, ""
        for sep in (" путь ", " в ", " = ", " -> ", " — ", " - "):
            if sep in raw:
                name, path = raw.split(sep, 1)
                break
        if not path:
            m = re.search(r"\s+([A-Za-z]:\\.*|https?://\S+|/[^\s].*)$", raw)
            if m:
                path = m.group(1)
                name = raw[:m.start()]
        name = name.strip(" ,.!?\"'")
        path = path.strip(" ,.!?\"'").strip('"')
        if path:
            return self.app_launcher.add_app(name, path)
        if hasattr(self.app_launcher, "find_installed"):
            found = self.app_launcher.find_installed(name)
            if found:
                return self.app_launcher.add_app(name, found)
        return {
            "status": "error",
            "message": f"Не нашёл приложение «{name}». Скажите: добавь приложение {name} путь C:\\...\\app.exe",
        }

    def _handle_app_commands(self, text: str, text_lower: str):
        if not getattr(self, "app_launcher", None):
            return None
        if any(p in text_lower for p in (
            "просканируй рабочий стол", "сканируй рабочий стол",
            "просканировать рабочий стол", "рабочий стол запомни",
            "запомни все приложения", "запомни приложения",
            "сохрани приложения", "сохрани ярлыки",
        )):
            if hasattr(self.app_launcher, "scan_desktop_apps"):
                try:
                    return self.app_launcher.scan_desktop_apps()
                except Exception as e:
                    return {"status": "error", "message": f"Ошибка сканирования рабочего стола: {e}"}
        if any(p in text_lower for p in ("список приложений", "какие приложения", "доступные приложения")):
            return self.app_launcher.list_apps()
        if "добавь приложение" in text_lower or "добавить приложение" in text_lower:
            return self._handle_add_app_command(text)
        if any(p in text_lower for p in ("найди приложения", "обнови список приложений", "просканируй приложения")):
            if hasattr(self.app_launcher, "discover_installed_apps"):
                res = self.app_launcher.discover_installed_apps()
                return {"status": "ok", "message": res.get("message", "Список приложений обновлён")}
        m = re.match(r"^(закрой|закрыть|заверши)\s+(.+)$", text_lower.strip())
        if m:
            target = m.group(2).strip(" .!?")
            if any(w in target for w in ("компьютер", "пк", "сеанс", "систему", "windows", "jarvis", "джарвис")):
                return None
            if hasattr(self.app_launcher, "close_app"):
                res = self.app_launcher.close_app(target)
                if isinstance(res, dict) and res.get("status") != "not_found":
                    return res
        return None

    def _find_local_models(self):
        try:
            from core.model_manager import MODEL_PRESETS
        except Exception:
            MODEL_PRESETS = []
        roots = []
        try:
            from core.paths import app_home, bundle_root
            roots.append(app_home() / "models" / "llm")
            b = bundle_root()
            if b is not None:
                roots.extend([b / "models" / "llm", b / "_internal" / "models" / "llm"])
        except Exception:
            pass
        try:
            import sys as _sys
            if getattr(_sys, "frozen", False):
                exe = Path(_sys.executable).resolve().parent
                roots.extend([exe / "models" / "llm", exe / "_internal" / "models" / "llm"])
        except Exception:
            pass
        roots.extend([Path.cwd() / "models" / "llm", Path("models/llm")])
        by_file = {p["file"].lower(): p for p in MODEL_PRESETS}
        found = {}
        seen = set()
        for root in roots:
            try:
                if not root.is_dir():
                    continue
                for f in sorted(root.glob("*.gguf")):
                    key = str(f.resolve()).lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    preset = by_file.get(f.name.lower())
                    if preset:
                        found[f.name.lower()] = {
                            "key": preset["key"],
                            "title": preset["title"],
                            "file": f.name,
                            "path": str(f),
                        }
                    else:
                        found[f.name.lower()] = {
                            "key": f.stem,
                            "title": f.stem,
                            "file": f.name,
                            "path": str(f),
                        }
            except Exception:
                continue
        return list(found.values())

    def _switch_provider(self, provider: str):
        try:
            self.config.set("ai.provider", provider)
            self.config.save()
        except Exception:
            pass
        router = getattr(self, "llm_router", None)
        if router is not None and hasattr(router, "set_mode"):
            try:
                router.set_mode(provider if provider in ("local", "openai", "ollama", "auto") else "local")
            except Exception:
                pass
        try:
            from core.settings_hooks import apply_runtime_settings
            apply_runtime_settings(self)
        except Exception:
            pass

    def _set_local_model(self, model_info: Dict) -> Dict:
        try:
            self.config.set("ai.llama_cpp.model_path", f"models/llm/{model_info['file']}")
            self.config.save()
        except Exception:
            pass
        self._switch_provider("local")
        return {
            "status": "ok",
            "message": (
                f"Переключаюсь на локальную модель {model_info['title']}. "
                "Она загрузится при следующем запросе."
            ),
        }

    def _handle_software_commands(self, text: str, text_lower: str):
        """Автономные действия: покупки (только открытие магазина), установка ПО, загрузка, поиск."""
        sm = getattr(self, "software_manager", None)
        if sm is None:
            try:
                from core.software_manager import SoftwareManager
                sm = SoftwareManager(self)
                self.software_manager = sm
            except Exception:
                sm = None
        app_launcher = getattr(self, "app_launcher", None)
        if any(w in text_lower for w in ("купи ", "купить ", "оплати", "оформи заказ", "приобрести ")):
            game = ""
            m = re.search(
                r"(?:купи|купить|приобрести|оплати)\s+(?:игру|игра|подписку|программу|товар)?\s*(.*)",
                text.strip(), re.IGNORECASE,
            )
            if m:
                game = m.group(1).strip(" ,.!?")
            steam_ctx = any(w in text_lower for w in ("steam", "стим", "игр"))
            if steam_ctx and app_launcher is not None:
                try:
                    app_launcher.launch("steam")
                except Exception:
                    pass
            if game and app_launcher is not None and hasattr(app_launcher, "open_path"):
                from urllib.parse import quote
                if steam_ctx:
                    url = "https://store.steampowered.com/search/?term=" + quote(game)
                else:
                    url = "https://www.google.com/search?q=" + quote("купить " + game)
                try:
                    app_launcher.open_path(url)
                except Exception:
                    pass
            return {
                "status": "ok",
                "message": (
                    "Не могу самостоятельно оплачивать покупки: у меня нет доступа к вашим платёжным данным, "
                    "а подтверждение оплаты должно быть за вами. "
                    + (f"Открыл страницу «{game}» — завершите покупку вручную." if game else "Открыл магазин/поиск.")
                ),
            }
        m = re.match(
            r"^(?:джарвис[,\s]+)?(?:скачай|загрузи|установи|поставь|инсталлируй)\s+(.+)$",
            text.strip(), re.IGNORECASE,
        )
        if m:
            rest = m.group(1).strip(" .!?")
            rest = re.sub(r"^(?:и\s+)?(?:установи|поставь)\s+", "", rest, flags=re.IGNORECASE)
            rest = re.sub(r"^(?:программу|приложение|установщик|файл|игру)\s+", "", rest, flags=re.IGNORECASE)
            rest = rest.strip(" .!?\"'")
            if not rest:
                return {"status": "error", "message": "Что именно скачать или установить?"}
            low = rest.lower()
            m_url = re.search(r"(https?://\S+)", rest)
            if low.startswith(("http://", "https://")) or m_url:
                url = m_url.group(1) if m_url else rest
                if sm is None:
                    return {"status": "error", "message": "Менеджер загрузок недоступен"}
                return sm.download_url_async(url)
            if low in ("обновление", "обновления", "джарвис", "jarvis") or "обнов" in low:
                return None
            if sm is None:
                return {"status": "error", "message": "Менеджер программ недоступен"}
            return sm.install_async(rest)
        if any(p in text_lower for p in (
            "найди в интернете", "найди в гугле", "загугли", "поищи в интернете", "поиск в интернете",
        )):
            from urllib.parse import quote
            q = re.sub(
                r"^(?:джарвис[,\s]+)?(?:найди в интернете|найди в гугле|загугли|поищи в интернете|поиск в интернете)\s*",
                "", text.strip(), flags=re.IGNORECASE,
            ).strip()
            if not q:
                return {"status": "error", "message": "Что найти в интернете?"}
            url = "https://www.google.com/search?q=" + quote(q)
            if app_launcher is not None and hasattr(app_launcher, "open_path"):
                try:
                    app_launcher.open_path(url)
                    return {"status": "ok", "message": f"Открыл поиск в интернете: {q}"}
                except Exception:
                    pass
            return {"status": "error", "message": "Не удалось открыть браузер"}
        return None

    def _handle_model_switch_command(self, text: str, text_lower: str):
        triggers = (
            "переключись", "переключи", "смени модель", "сменить модель",
            "поменяй модель", "выбери модель", "смени провайдер",
        )
        if not any(t in text_lower for t in triggers):
            return None
        if any(w in text_lower for w in ("окно", "микрофон", "громкост", "песн", "трек", "язык")):
            return None
        models = self._find_local_models()
        if any(w in text_lower for w in ("ollama", "оллам")):
            self._switch_provider("ollama")
            return {"status": "ok", "message": "Переключил ИИ на Ollama."}
        if any(w in text_lower for w in (
            "openai", "опен", "облак", "gemini", "гемини", "гмини", "джимини", "gpt",
        )):
            model_name = None
            if any(w in text_lower for w in ("gemini", "гемини", "гмини", "джимини")):
                model_name = "gemini-helium"
            m = re.search(r"(gpt-[a-z0-9.\-]+|gemini-[a-z0-9.\-]+)", text_lower)
            if m:
                model_name = m.group(1)
            if model_name:
                try:
                    self.config.set("ai.model", model_name)
                    self.config.save()
                except Exception:
                    pass
            self._switch_provider("openai")
            try:
                current_model = self.config.get("ai.model", model_name or "")
            except Exception:
                current_model = model_name or ""
            msg = f"Переключил ИИ на OpenAI-совместимый API, модель: {current_model}."
            try:
                base = str(self.config.get_env("OPENAI_BASE_URL") or "")
            except Exception:
                base = ""
            if not base and any(w in text_lower for w in ("gemini", "гемини", "гмини", "джимини")):
                msg += (
                    " Укажите Base URL Gemini в Настройках → ИИ-модуль: "
                    "https://generativelanguage.googleapis.com/v1beta/openai/"
                )
            return {"status": "ok", "message": msg}
        if "авто" in text_lower or "auto" in text_lower:
            self._switch_provider("auto")
            return {"status": "ok", "message": "Переключил ИИ в автоматический режим (локальная модель, затем OpenAI)."}
        # Локальные пресеты по размеру/имени
        wanted = None
        for token, key in (
            ("0.5b", "qwen2.5-0.5b"), ("0,5b", "qwen2.5-0.5b"), ("0.5 b", "qwen2.5-0.5b"),
            ("1.5b", "qwen2.5-1.5b"), ("1,5b", "qwen2.5-1.5b"), ("1.5 b", "qwen2.5-1.5b"),
            ("7b", "qwen2.5-7b"), ("7 b", "qwen2.5-7b"),
            ("14b", "qwen2.5-14b"), ("14 b", "qwen2.5-14b"),
            ("32b", "qwen2.5-32b"), ("32 b", "qwen2.5-32b"),
        ):
            if token in text_lower:
                wanted = key
                break
        if wanted:
            for m in models:
                if m["key"] == wanted:
                    return self._set_local_model(m)
            return {
                "status": "error",
                "message": (
                    f"Локальная модель {wanted} не найдена на диске. "
                    "Скачайте её в Настройках → ИИ-модуль или скажите «переключись на локальную»."
                ),
            }
        # Точное имя файла/пресета в фразе
        for m in models:
            stem = m["file"].lower().replace(".gguf", "")
            if m["key"].lower() in text_lower or stem in text_lower:
                return self._set_local_model(m)
        if any(w in text_lower for w in ("другую модель", "следующую модель", "другой моделью", "с модели")):
            if len(models) <= 1:
                only = models[0]["title"] if models else "нет моделей"
                return {
                    "status": "error",
                    "message": f"Доступна только одна локальная модель ({only}). Скачайте другие в Настройках → ИИ-модуль.",
                }
            try:
                cur = Path(str(self.config.get("ai.llama_cpp.model_path", "") or "")).name.lower()
            except Exception:
                cur = ""
            idx = next((i for i, m in enumerate(models) if m["file"].lower() == cur), -1)
            return self._set_local_model(models[(idx + 1) % len(models)])
        if any(w in text_lower for w in ("локальн", "local", "llama", "лама", "офлайн")):
            self._switch_provider("local")
            try:
                cur = Path(str(self.config.get("ai.llama_cpp.model_path", "") or "")).name or "встроенная"
            except Exception:
                cur = "встроенная"
            return {"status": "ok", "message": f"Переключил ИИ на локальную модель ({cur})."}
        m = re.search(r"(?:модель|model)\s+([a-zA-Z0-9][a-zA-Z0-9._:/-]+)", text_lower)
        if m:
            name = m.group(1)
            for mod in models:
                if mod["file"].lower() == name.lower() or mod["key"].lower() == name.lower():
                    return self._set_local_model(mod)
            try:
                self.config.set("ai.model", name)
                self.config.save()
            except Exception:
                pass
            self._switch_provider("openai")
            return {"status": "ok", "message": f"Переключил модель OpenAI-совместимого API на {name}."}
        return {
            "status": "error",
            "message": (
                "Уточните переключение: «переключись на локальную», «на ollama», "
                "«на openai», «на gemini», «на модель 1.5b/7b/14b» или «на другую модель»."
            ),
        }

    def _handle_pc_control_commands(self, text: str, text_lower: str):
        dc = getattr(self, "desktop_control", None)
        app_launcher = getattr(self, "app_launcher", None)
        m = re.match(r"^(?:джарвис[,\s]+)?напечатай\s+(.+)$", text.strip(), re.IGNORECASE)
        if m and dc is not None and hasattr(dc, "type_text"):
            return dc.type_text(m.group(1).strip())
        m = re.match(r"^(?:джарвис[,\s]+)?нажми(?:\s+клавишу)?\s+(.+)$", text.strip(), re.IGNORECASE)
        if m and dc is not None:
            key = m.group(1).strip().lower()
            key_aliases = {
                "энтер": "enter", "ввод": "enter", "таб": "tab", "пробел": "space",
                "бэкспейс": "backspace", "удали": "delete", "удалить": "delete",
                "эскейп": "esc",
            }
            key = key_aliases.get(key, key)
            combo_map = {
                "альт таб": "alt_tab", "alt tab": "alt_tab",
                "диспетчер задач": "task_manager", "копировать": "copy",
                "вставить": "paste", "отменить": "undo", "выделить все": "select_all",
                "закрыть окно": "close_window", "свернуть окно": "minimize_window",
                "развернуть окно": "maximize_window",
            }
            if key in combo_map and hasattr(dc, "shortcut"):
                return dc.shortcut(combo_map[key])
            allowed_keys = {
                "enter", "tab", "space", "backspace", "delete", "esc",
                "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
                "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
            }
            if key in allowed_keys or len(key) == 1:
                if hasattr(dc, "press_key"):
                    return dc.press_key(key)
        if any(p in text_lower for p in ("переключи окно", "переключись на окно", "следующее окно")) and dc:
            return dc.shortcut("alt_tab")
        if text_lower.strip() in ("сверни окно", "свернуть окно") and dc:
            return dc.shortcut("minimize_window")
        if text_lower.strip() in ("разверни окно", "развернуть окно") and dc:
            return dc.shortcut("maximize_window")
        if text_lower.strip() in ("закрой окно", "закрыть окно") and dc:
            return dc.shortcut("close_window")
        m = re.match(
            r"^(?:джарвис[,\s]+)?(?:открой|запусти)\s+(?:файл|папку|путь|ссылку|сайт)\s+(.+)$",
            text.strip(), re.IGNORECASE,
        )
        if m and app_launcher is not None and hasattr(app_launcher, "open_path"):
            return app_launcher.open_path(m.group(1).strip())
        return None

    def _process_command_inner(self, text: str, text_lower: str) -> Dict:
        """Внутренняя обработка команды (без обновления статуса HUD)."""
        # Локальные команды управления JARVIS (закрытие, микрофон)
        control = self._handle_control_commands(text_lower)
        if control is not None:
            return control

        # Опасные действия требуют подтверждения ДО любых обработчиков
        # (CommandProcessor тоже умеет вызывать system.shutdown).
        confirmation = self._handle_destructive_request(text, text_lower)
        if confirmation is not None:
            return confirmation

        # Команды приложений (список/добавить/закрыть)
        app_cmd = self._handle_app_commands(text, text_lower)
        if app_cmd is not None:
            return app_cmd

        # Автономные действия (установка/загрузка/поиск/покупки) — до CommandProcessor/LLM
        sw_cmd = self._handle_software_commands(text, text_lower)
        if sw_cmd is not None:
            return sw_cmd

        # Управление ПК и переключение модели/провайдера (до CommandProcessor/LLM)
        pc_cmd = self._handle_pc_control_commands(text, text_lower)
        if pc_cmd is not None:
            return pc_cmd
        model_cmd = self._handle_model_switch_command(text, text_lower)
        if model_cmd is not None:
            return model_cmd

        # Сначала пробуем CommandProcessor (с ML)
        if self.command_processor:
            result = self.command_processor.process(text)
            if result.get("status") != "unknown":
                return result

        # === Автообновление из репозитория ===
        if text_lower.strip() in ("обновись", "обнови", "обновить") or any(w in text_lower for w in [
            "обнови джарвис", "обнови себя", "обновись", "проверь обновления", "обновление jarvis",
            "обновить джарвис", "автообновление", "update jarvis", "проверить обновления",
        ]):
            try:
                from core import updater as _upd
                res = _upd.apply_update(verbose=True)
                if res.get("status") == "updated":
                    n = len(res.get("downloaded", []))
                    auto = True
                    try:
                        auto = bool(self.config.get("updater.auto_restart", True))
                    except Exception:
                        pass
                    if auto:
                        self._notify_ui_status(
                            f"Обновление с GitHub загружено ({n} файл(ов)). Перезапускаю JARVIS…"
                        )
                        self._schedule_restart(delay=1.5)
                        return {"status": "ok",
                                "message": f"Обновление установлено ({n} файл(ов)), перезапускаю JARVIS…"}
                    return {"status": "ok",
                            "message": f"Обновление скачано ({n} файлов). "
                                       "Перезапустите JARVIS, чтобы применить."}
                if res.get("status") == "up-to-date":
                    return {"status": "ok", "message": "Обновлений нет — у вас последняя версия."}
                if res.get("status") == "offline":
                    return {"status": "error", "message": "Нет связи с GitHub для проверки обновлений."}
                if res.get("status") == "disabled":
                    return {"status": "ok", "message": "Автообновление отключено (JARVIS_AUTO_UPDATE=0)."}
                return {"status": "ok", "message": f"Статус обновления: {res.get('status')}"}
            except Exception as e:
                return {"status": "error", "message": f"Ошибка обновления: {e}"}

        # История запросов/задач (TaskStore)
        if any(p in text_lower for p in ["мои задачи", "список задач", "последние запросы",
                                          "что я просил", "история запросов", "журнал задач"]):
            return self._handle_tasks_command()

        # Обработка команд управления агентами
        if any(phrase in text_lower for phrase in ["какие агенты", "список агентов", "история задач", "возможности агента", "статус агента"]):
            return self._handle_agent_voice_command(text_lower)

        # === Ранний запуск программ: «Джарвис, запусти программу браузер» ===
        early_launch = self._try_early_app_launch(text_lower)
        if early_launch is not None:
            return early_launch

        # === Тихий/игровой режим (пауза фоновой нагрузки: LLM, HUD, мониторинг) ===
        if "макрос" not in text_lower and any(w in text_lower for w in [
            "тихий режим", "тихого режим", "тихом режим", "режим тишины", "не мешай",
            "пауза ии", "игровой профиль", "игровой режим", "режим игры",
            "режим экономии", "тихий профиль", "выключи тихий", "выйди из тихого",
            "выйди из игрового", "отключи игровой", "обычный режим", "статус тих",
            "статус игрового",
        ]):
            return self._handle_quiet_mode_command(text_lower)

        # === Локальный ИИ: статус/режим ===
        if any(w in text_lower for w in [
            "какой ии", "статус ии", "локальная модель", "какие модели ии",
            "режим ии", "переключи ии",
        ]):
            return self._handle_ai_status_command(text_lower)

        # === Обучение (LearningManager) ===
        if any(w in text_lower for w in [
            "статус обучения", "чему ты научился", "что ты умеешь изучать",
            "научись команде", "запомни команду", "запомни фразу", "алиас",
            "создай алиас", "анализ паттернов", "мои паттерны",
        ]):
            return self._handle_learning_command(text)

        # === AI Game / Desktop Agent (следит за экраном, управляет мышью/клавиатурой) ===
        if any(phrase in text_lower for phrase in [
            "играй", "сыграй", "поиграй", "агент:", "игровой агент", "гейм агент",
            "game agent", "управляй игрой", "управляй компьютером по",
            "следи за экраном и", "пройди игру", "останови игр",
            "останови ии-агент", "стоп ии-агент", "стоп игр", "хватит играть",
            "статус игры", "статус игрового агента", "статус ии-агента",
        ]):
            return self._handle_game_agent_command(text)

        # === Mouse Control (проверяем до agent keywords, т.к. "размер экрана" может пересекаться) ===
        if any(word in text_lower for word in ["курсор", "мышь", "клик", "прокрут", "scroll", "кликни", "кликай", "размер экрана", "разрешение"]):
            return self._handle_mouse_command(text_lower)

        # === Screen Analyzer (проверяем до agent keywords, т.к. "анализ экрана" пересекается с "анализ") ===
        if any(word in text_lower for word in ["скриншот", "снимок экрана", "анализ экрана", "распознай текст", "найди текст", "прочти текст", "что на экране", "цвет пикселя", "опиши экран", "что ты видишь", "вижн", "vision", "нейросеть"]):
            return self._handle_screen_command(text_lower)

        # Проверка ключевых слов для делегирования агентам
        agent_keywords = [
            "создай", "напиши", "разработай", "программ", "код",
            "сайт", "лендинг", "веб", "html", "css", "javascript", "react",
            "python", "sql", "скрипт", "функция", "класс", "алгоритм",
            "анализ", "данные", "статистика", "график", "визуализация", "отчет",
            "дизайн", "макет", "ui", "ux", "интерфейс", "стиль", "цвета", "svg", "графика", "иконка", "логотип", "оформление",
            "docker", "ci/cd", "развертывание", "деплой", "deploy", "автоматизация", "bash", "сервер", "nginx", "github actions", "инфраструктура"
        ]
        if any(keyword in text_lower for keyword in agent_keywords):
            return self._handle_agent_task(text_lower)

        # Стандартные команды (характер Джарвиса)
        import datetime as _dt
        if any(word in text_lower for word in ["привет", "здравствуй", "добрый день", "доброе утро", "добрый вечер", "хай"]):
            return {"status": "ok", "message": _jarvis_greeting(_dt.datetime.now().hour), "text": text}

        if any(word in text_lower for word in ["спасибо", "благодарю"]):
            return {"status": "ok", "message": _jarvis_phrase("thanks") or "Всегда к вашим услугам, Сэр."}

        if any(word in text_lower for word in ["пока", "до свидания", "прощай"]):
            return {"status": "ok", "message": _jarvis_phrase("farewell") or "Ухожу в режим ожидания, Сэр."}

        if any(word in text_lower for word in ["доложи обстановку", "доложи", "сводка", "сводку", "статус систем", "как системы"]):
            return self._handle_status_report_command()

        if any(word in text_lower for word in ["погода", "температура"]):
            return self._handle_weather_command(text_lower)

        if any(word in text_lower for word in ["курс валют", "доллар", "евро", "рубль"]):
            return self._handle_currency_command(text_lower)

        if any(word in text_lower for word in ["новости", "что нового"]):
            return self._handle_news_command(text_lower)

        # === Новые модули JARVIS (проверяем до общих команд) ===

        # Proactive Assistant — напоминания и утренний доклад
        if any(word in text_lower for word in ["напоминание", "напоминаний", "напомни", "утренний доклад", "доклад"]):
            if not self.proactive_assistant:
                return {"status": "error", "message": "Проактивный ассистент недоступен"}
            if "утренний доклад" in text_lower or "доклад" in text_lower:
                self.proactive_assistant._deliver_morning_report()
                return {"status": "ok", "message": "Утренний доклад подготовлен, Сэр."}
            if any(w in text_lower for w in ["список", "все"]):
                return self.proactive_assistant.list_reminders()
            if any(w in text_lower for w in ["очисть", "очистить", "удалить сработавшие"]):
                return self.proactive_assistant.clear_triggered()
            return {
                "status": "ok",
                "message": "Доступные команды: напомни <текст> в <время>, список напоминаний, утренний доклад"
            }

        # System Monitor — метрики системы
        if any(word in text_lower for word in ["статус системы", "метрики системы", "загрузка процессора", "оперативная память", "температура процессора", "батарея", "процессы системы"]):
            if not self.system_monitor:
                return {"status": "error", "message": "Мониторинг системы недоступен"}
            if "процессы" in text_lower:
                return self.system_monitor.get_processes()
            if "батарея" in text_lower:
                return self.system_monitor.get_battery_info()
            if "диск" in text_lower:
                return self.system_monitor.get_disk_info()
            return self.system_monitor.get_current_metrics()

        # Macro Automation — сценарии
        if any(word in text_lower for word in ["макрос", "запусти макрос", "рабочее окружение", "утренняя рутина", "режим концентрации"]):
            if not self.macro_automation:
                return {"status": "error", "message": "Макро-автоматизация недоступна"}
            if any(w in text_lower for w in ["список", "какие"]):
                return self.macro_automation.list_macros()
            macro_map = {
                "рабочее окружение": "work_environment",
                "игровой режим": "gaming_mode",
                "утренняя рутина": "morning_routine",
                "режим концентрации": "focus_mode",
                "завершение": "shutdown",
            }
            macro_id = None
            for key, mid in macro_map.items():
                if key in text_lower:
                    macro_id = mid
                    break
            if macro_id:
                return self.macro_automation.run_macro(macro_id)
            return {"status": "ok", "message": "Укажите макрос: рабочее окружение, игровой режим, утренняя рутина, режим концентрации"}

        # File Organizer — организация файлов
        if any(word in text_lower for word in ["организуй файлы", "сортируй загрузки", "организация файлов"]):
            if not self.file_organizer:
                return {"status": "error", "message": "Организатор файлов недоступен"}
            return self.file_organizer.organize_folder()

        # Smart Home — управление умным домом (более специфичные команды сначала)
        if any(word in text_lower for word in ["умный дом", "умного дома", "статус дома", "включи свет", "выключи свет", "включи лампу", "выключи лампу"]):
            if not self.smart_home:
                return {"status": "error", "message": "Умный дом недоступен"}
            if "статус" in text_lower:
                return self.smart_home.get_status()
            if any(w in text_lower for w in ["включи свет", "включи лампу"]):
                entity = "light.living_room"
                for word in text_lower.replace("включи ", "").replace("свет", "").replace("лампу", "").split():
                    if word.strip():
                        entity = f"light.{word.strip()}"
                        break
                return self.smart_home.turn_on(entity)
            if any(w in text_lower for w in ["выключи свет", "выключи лампу"]):
                entity = "light.living_room"
                for word in text_lower.replace("выключи ", "").replace("свет", "").replace("лампу", "").split():
                    if word.strip():
                        entity = f"light.{word.strip()}"
                        break
                return self.smart_home.turn_off(entity)
            return self.smart_home.get_devices()

        # Face Recognition — распознавание лиц
        if any(word in text_lower for word in ["лицо", "зарегистрируй лицо", "распознавание лица", "список лиц"]):
            if not self.face_recognition:
                return {"status": "error", "message": "Распознавание лиц недоступно"}
            if "список" in text_lower:
                return self.face_recognition.list_faces()
            return {
                "status": "ok",
                "message": "Команды лица: зарегистрируй лицо <имя>, список лиц, статус распознавания"
            }

        # User Memory — язык и предпочтения
        if any(word in text_lower for word in ["язык", "предпочтение", "запомни", "как меня зовут"]):
            if not self.user_memory:
                return {"status": "error", "message": "Память пользователя недоступна"}
            if "язык" in text_lower:
                if "английск" in text_lower or "en" in text_lower:
                    return self.user_memory.set_language("en")
                if "русск" in text_lower or "ru" in text_lower:
                    return self.user_memory.set_language("ru")
                return {
                    "status": "ok",
                    "message": f"Текущий язык: {self.user_memory.get_language()}. Доступны: ru, en"
                }
            return self.user_memory.list_preferences()

        # Holographic HUD (круговая голограмма J.A.R.V.I.S.)
        if any(word in text_lower for word in ["худа", "открой худа", "скрой худа", "голографический худа", "голограмм", "голограмма джарвис"]):
            if not self.holographic_hud:
                return {"status": "error", "message": "Holographic HUD недоступен"}
            if any(w in text_lower for w in ["скрой", "закрой", "останови", "выключи"]):
                self.holographic_hud.stop()
                return {"status": "ok", "message": "Голограмма J.A.R.V.I.S. скрыта"}
            if getattr(self.holographic_hud, "running", False):
                return {"status": "ok", "message": "Голограмма J.A.R.V.I.S. уже запущена"}
            import threading as _threading
            _threading.Thread(target=self.holographic_hud.start, daemon=True).start()
            return {"status": "ok", "message": "Голограмма J.A.R.V.I.S. запущена"}

        # === Редактор переменных окружения (.env.example) ===
        # Проверяется до "открой ...", иначе "открой env" уходит в app_launcher.
        if any(word in text_lower for word in ["env", "environment", "переменные окружения", "открой env", "редактор env"]):
            env_file = Path(".env.example")
            if not env_file.exists():
                return {"status": "error", "message": f"Файл {env_file} не найден"}

            # Проверяем доступность tkinter
            try:
                import tkinter as tk
                tkinter_available = True
            except ImportError:
                tkinter_available = False

            if not tkinter_available:
                return {"status": "error", "message": "tkinter недоступен. Откройте .env.example вручную."}

            # Запускаем редактор в отдельном потоке, чтобы не блокировать основной цикл
            import threading

            def _open_editor():
                from ui.env_editor import open_env_editor
                open_env_editor(str(env_file))

            editor_thread = threading.Thread(target=_open_editor, daemon=True)
            editor_thread.start()

            return {
                "status": "ok",
                "message": f"Открыт редактор {env_file.name}. Внесите изменения и нажмите Сохранить.",
                "env_file": str(env_file.resolve())
            }

        sysctrl_result = self._handle_system_control_commands(text_lower)
        if sysctrl_result is not None:
            return sysctrl_result

        if any(word in text_lower for word in ["запусти", "открой"]):
            if self.app_launcher:
                return self._launch_app_with_report(text_lower)
            return {"status": "error", "message": "Модуль запуска приложений недоступен"}

        if any(word in text_lower for word in ["убери", "очисти"]):
            if self.clean_desktop:
                return self.clean_desktop.enable_clean_mode()
            return {"status": "error", "message": "Модуль очистки рабочего стола недоступен"}

        # Автоматическая передача нераспознанных команд в ChatGPT
        if self.llm_router:
            self.logger.info("Команда не распознана локально, передаю в ChatGPT...")
            return self.llm_router.chat(text)

        return {"status": "ok", "message": "Команда не распознана", "text": text}

    def _handle_status_report_command(self) -> Dict:
        """Краткий доклад «как системы» в стиле Джарвиса."""
        import datetime as _dt
        parts = [_jarvis_greeting(_dt.datetime.now().hour)]
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("/" if __import__("os").name != "nt" else "C:\\").percent
            parts.append(f"Процессор {cpu:.0f}%, память {ram:.0f}%, диск {disk:.0f}%.")
            try:
                bat = psutil.sensors_battery()
                if bat is not None:
                    parts.append(f"Заряд батареи {bat.percent:.0f}%" + (" (питание подключено)." if bat.power_plugged else "."))
            except Exception:
                pass
        except Exception:
            pass
        try:
            router = getattr(self, "llm_router", None)
            if router is not None:
                st = router.get_status()
                model = st.get("llama_cpp_model") or "не загружена"
                parts.append(f"Локальный ИИ: {model}.")
        except Exception:
            pass
        if getattr(self, "quiet_mode", False):
            parts.append("Игровой режим включён.")
        parts.append(_jarvis_phrase("status_ok") or "Все системы в норме, Сэр.")
        return {"status": "ok", "message": " ".join(parts)}

    def _handle_quiet_mode_command(self, text: str) -> Dict:
        """Тихий/игровой режим: пауза фоновой нагрузки, чтобы не мешать играм."""
        if any(w in text for w in ["выключи", "выйди", "обычный режим", "отключи"]):
            return self.set_quiet_mode(False)
        if any(w in text for w in ["статус", "проверь"]):
            on = getattr(self, "quiet_mode", False)
            return {"status": "ok", "message": f"Тихий режим: {'включён' if on else 'выключен'}"}
        return self.set_quiet_mode(True)

    def set_quiet_mode(self, enabled: bool) -> Dict:
        """Игровой (экономичный) режим — JARVIS остаётся на связи, но «легче».

        В отличие от полного отключения:
        - LLM НЕ выгружается: работает с уменьшенными потоками/контекстом
          (или переключается на `gaming_mode.small_model_path`, если задана);
        - голосовое распознавание и HUD остаются доступны (можно общаться);
        - останавливаются только тяжёлые фоновые задачи (мониторинг, проактивные
          уведомления, ИИ-агент), если это включено в конфиге.
        Выход из режима возвращает обычный профиль.
        """
        cfg = self.config.get("gaming_mode", {}) or {}
        if enabled and getattr(self, "quiet_mode", False):
            return {"status": "ok", "message": "Игровой режим уже включён"}

        paused: list = []
        resumed: list = []
        router = getattr(self, "llm_router", None)
        llama = getattr(router, "llama_cpp", None) if router else None

        if enabled:
            self.quiet_mode = True
            # Агент (тяжёлый цикл скриншотов/кликов) — стоп
            try:
                if getattr(self, "game_agent", None) and self.game_agent.running:
                    self.game_agent.stop()
                    paused.append("game_agent")
            except Exception:
                pass
            # Мониторинг системы
            if cfg.get("pause_system_monitor", True):
                try:
                    if getattr(self, "system_monitor", None):
                        self.system_monitor.stop()
                        paused.append("system_monitor")
                except Exception:
                    pass
            # Проактивные уведомления/доклады
            if cfg.get("pause_proactive", True):
                try:
                    if getattr(self, "proactive_assistant", None):
                        self.proactive_assistant.stop()
                        paused.append("proactive_assistant")
                except Exception:
                    pass
            # Голос: по умолчанию НЕ отключаем, чтобы можно было говорить с Джарвисом
            if cfg.get("pause_voice", False):
                try:
                    if getattr(self, "voice_recognizer", None):
                        self.voice_recognizer.stop_listening()
                        paused.append("voice_recognizer")
                except Exception:
                    pass
            # HUD: по умолчанию оставляем (лёгкий), отключается явно
            if cfg.get("pause_hud", False):
                try:
                    if getattr(self, "holographic_hud", None):
                        self.holographic_hud.stop()
                        paused.append("holographic_hud")
                except Exception:
                    pass

            if llama is not None:
                if cfg.get("unload_llm", False):
                    # Явно выбран полный «тихий» режим — выгружаем модель
                    try:
                        llama.unload()
                        paused.append("llm")
                    except Exception:
                        pass
                elif hasattr(llama, "enter_reduced_mode"):
                    # Экономичный профиль: меньше потоков/контекст/модель поменьше
                    try:
                        profile = llama.enter_reduced_mode(cfg)
                        return {
                            "status": "ok",
                            "message": "Игровой режим включён: Джарвис работает в лёгком профиле"
                                       + (f" ({', '.join(paused)})" if paused else ""),
                            "paused": paused,
                            "llm": profile,
                        }
                    except Exception:
                        pass
            return {
                "status": "ok",
                "message": "Игровой режим включён: фоновая нагрузка снижена"
                           + (f" ({', '.join(paused)})" if paused else ""),
                "paused": paused,
            }

        # выключение
        self.quiet_mode = False
        if llama is not None and hasattr(llama, "exit_reduced_mode"):
            try:
                llama.exit_reduced_mode()
            except Exception:
                pass
        if cfg.get("pause_system_monitor", True):
            try:
                if getattr(self, "system_monitor", None):
                    self.system_monitor.start()
                    resumed.append("system_monitor")
            except Exception:
                pass
        if cfg.get("pause_proactive", True):
            try:
                if getattr(self, "proactive_assistant", None):
                    self.proactive_assistant.start()
                    resumed.append("proactive_assistant")
            except Exception:
                pass
        if cfg.get("pause_voice", False):
            try:
                if getattr(self, "voice_recognizer", None):
                    self.voice_recognizer.start_listening()
                    resumed.append("voice_recognizer")
            except Exception:
                pass
        return {
            "status": "ok",
            "message": "Обычный режим: фоновая нагрузка возобновлена"
                       + (f" ({', '.join(resumed)})" if resumed else ""),
            "resumed": resumed,
        }

    def _apply_quiet_threads(self, enabled: bool, cfg: dict):
        """Ограничить потоки LLM в тихом режиме (освободить ядра для игр)."""
        try:
            router = getattr(self, "llm_router", None)
            llama = getattr(router, "llama_cpp", None) if router else None
            if llama is None:
                return
            quiet_threads = cfg.get("n_threads", 6)
            if enabled:
                llama._saved_threads = getattr(llama, "n_threads", None)
                llama.n_threads = int(quiet_threads)
            else:
                saved = getattr(llama, "_saved_threads", None)
                if saved is not None:
                    llama.n_threads = saved
        except Exception:
            pass

    def _handle_ai_status_command(self, text: str) -> Dict:
        """Статус локального ИИ и переключение режима LLM."""
        router = getattr(self, "llm_router", None)
        if router is None:
            return {"status": "error", "message": "LLM-роутер недоступен"}
        if "переключи" in text or "режим ии" in text:
            if "лок" in text:
                return router.set_mode("local")
            if "ollama" in text:
                return router.set_mode("ollama")
            if "openai" in text:
                return router.set_mode("openai")
            if "авто" in text or "auto" in text:
                return router.set_mode("auto")
        status = router.get_status()
        llama = status.get("llama_cpp_available")
        model = status.get("llama_cpp_model") or "не загружена"
        layers = status.get("llama_cpp_gpu_layers")
        threads = status.get("llama_cpp_threads")
        tps = status.get("llama_cpp_tokens_per_sec")
        extras = []
        if status.get("llama_cpp_cpu_only"):
            extras.append("режим CPU (видеокарта свободна)")
        elif layers is not None:
            extras.append(f"слоёв на GPU: {layers}")
        if threads:
            extras.append(f"потоков: {threads}")
        if tps:
            extras.append(f"скорость: {tps} ток/с")
        extra = (", " + ", ".join(extras)) if extras else ""
        msg = (
            f"Локальный ИИ: {'готов' if llama else 'не загружен'}, модель: {model}{extra}. "
            f"Режим: {status.get('mode')}. "
            "Скажите «переключи ии на локальную/ollama/openai/авто» для смены режима."
        )
        return {"status": "ok", "message": msg, "details": status}

    def _handle_learning_command(self, text: str) -> Dict:
        """Команды обучения: статус, научить фразе, алиас, паттерны."""
        import re as _re

        if not getattr(self, "learning_manager", None):
            return {"status": "error", "message": "Менеджер обучения недоступен"}
        lm = self.learning_manager
        low = text.lower().strip()

        if any(w in low for w in ["статус обучения", "чему ты научился"]):
            return {"status": "ok", "message": "Статус обучения", "details": lm.get_learning_status()}

        if "анализ паттернов" in low or "мои паттерны" in low:
            suggestions = lm.analyze_patterns()
            return {"status": "ok", "message": f"Найдено паттернов: {len(suggestions)}", "suggestions": suggestions}

        # «создай алиас <алиас> = <команда>» / «запомни фразу <текст> как <категория>»
        m = _re.search(r"(?:алиас|создай алиас)\s+(.+?)\s*(?:=|->|это|как)\s+(.+)", text, _re.IGNORECASE)
        if m:
            return lm.create_alias(m.group(1).strip(), m.group(2).strip())

        m = _re.search(r"(?:научись команде|запомни команду|запомни фразу)\s+(.+?)\s*(?:=|->|это|как)\s+(.+)", text, _re.IGNORECASE)
        if m:
            return lm.learn_new_command(m.group(1).strip(), m.group(2).strip())

        return {
            "status": "ok",
            "message": "Скажите: «научись команде <фраза> = <категория>», «создай алиас <алиас> = <команда>», «статус обучения» или «анализ паттернов»",
        }

    def _handle_game_agent_command(self, text: str) -> Dict:
        """Команды AI-агента (игры/управление ПК по экрану)."""
        if not self.game_agent:
            return {"status": "error", "message": "AI-агент недоступен"}

        import re
        text_lower = text.lower().strip()
        # Управление запущенным агентом
        if any(w in text_lower for w in ["останови ии-агент", "останови игру", "хватит играть",
                                         "стоп ии-агент", "прекрати играть", "стоп игра",
                                         "останови агента"]):
            return self.game_agent.stop()
        if any(w in text_lower for w in ["статус игры", "статус игрового агента",
                                         "статус ии-агента", "агент статус"]):
            return self.game_agent.get_status()

        # Снять задачу: «играй в ...», «сыграй в ...», «агент: ...»
        task = re.sub(
            r"^(?:jarvis[,\s]+)?(?:пожалуйста[,\s]+)?"
            r"(?:играй|сыграй|поиграй|поиграй в|управляй игрой|гейм агент|game agent|агент:?)\s*",
            "", text_lower, flags=re.IGNORECASE,
        ).strip(" :,-")
        if not task:
            task = text_lower
        result = self.game_agent.run_task(task)
        return result

    def _handle_mouse_command(self, text: str) -> Dict:
        """Обработка команд управления мышкой."""
        if not self.mouse_control:
            return {"status": "error", "message": "Модуль управления мышкой недоступен"}

        # Перемещение в центр
        if any(w in text for w in ["центр", "center"]):
            return self.mouse_control.center_cursor()

        # Получение позиции
        if any(w in text for w in ["где курсор", "позиция курсора", "координаты"]):
            return self.mouse_control.get_position()

        # Размер экрана
        if any(w in text for w in ["размер экрана", "разрешение"]):
            return self.mouse_control.get_screen_size()

        # Прокрутка вверх
        if any(w in text for w in ["прокрути вверх", "scroll up", "колесо вверх"]):
            return self.mouse_control.scroll_up()

        # Прокрутка вниз
        if any(w in text for w in ["прокрути вниз", "scroll down", "колесо вниз"]):
            return self.mouse_control.scroll_down()

        # Клик (по умолчанию левый клик в текущей позиции)
        if any(w in text for w in ["клик", "click"]):
            if "прав" in text:
                return self.mouse_control.right_click()
            if "двойн" in text:
                return self.mouse_control.double_click()
            return self.mouse_control.click()

        # Помощь по мыши
        if any(w in text for w in ["помощь мышь", "что можешь мышь"]):
            return {
                "status": "ok",
                "message": "Управление мышкой: клик, правый клик, двойной клик, прокрутка вверх/вниз, перемести курсор в центр, где курсор, размер экрана"
            }

        return {"status": "error", "message": "Команда мыши не распознана. Попробуйте: клик, прокрути вверх, где курсор"}

    def _handle_screen_command(self, text: str) -> Dict:
        """Обработка команд анализа экрана."""
        # AI Vision: описание экрана (облако — только если есть ключ; иначе локально OCR)
        if any(w in text for w in ["опиши экран", "что ты видишь", "витьён", "vision", "нейросеть"]):
            vision = getattr(self, "vision", None)
            if vision and getattr(vision, "api_key", ""):
                description = vision.describe_screen()
                return {"status": "ok", "message": description, "vision": True}
            if self.screen_analyzer:
                local = self.screen_analyzer.analyze_screen()
                return {
                    "status": "ok",
                    "message": f"Локальный анализ экрана: {local.get('message', '')}\n{local.get('text', '')}".strip(),
                    "results": local,
                }
            return {"status": "error", "message": "Vision недоступен (нет ключа и локального анализатора)"}

        if not self.screen_analyzer:
            return {"status": "error", "message": "Модуль анализа экрана недоступен"}

        # Полный анализ экрана
        if any(w in text for w in ["анализ экрана", "что на экране", "проанализируй экран"]):
            return self.screen_analyzer.analyze_screen()

        # Скриншот
        if any(w in text for w in ["скриншот", "снимок экрана", "сделай скриншот"]):
            return self.screen_analyzer.capture_full_screen()

        # Распознать текст (OCR, при недоступности — Vision AI)
        if any(w in text for w in ["распознай текст", "прочти текст", "текст на экране"]):
            result = self.screen_analyzer.read_screen_text()
            if result.get("status") == "ok":
                return result
            vision = getattr(self, "vision", None)
            if vision:
                return {"status": "ok", "message": vision.read_text(), "vision": True}
            return result

        # Найти текст
        if "найди текст" in text or "найти текст" in text:
            target = text.replace("найди текст", "").replace("найти текст", "").strip() or "вход"
            return self.screen_analyzer.find_text_on_screen(target)

        # Клик по тексту
        if "кликни по тексту" in text or "клик по тексту" in text:
            target = text.replace("кликни по тексту", "").replace("клик по тексту", "").strip() or "вход"
            return self.screen_analyzer.click_on_text(target)

        # Цвет пикселя (требует координат, просто вернём инструкцию)
        if "цвет пикселя" in text:
            return {
                "status": "ok",
                "message": "Укажите координаты: цвет пикселя X Y (например: цвет пикселя 100 200)"
            }

        # Помощь по экрану
        if any(w in text for w in ["помощь экран", "что можешь экран"]):
            return {
                "status": "ok",
                "message": "Анализ экрана: скриншот, анализ экрана, распознай текст, найди текст <слово>, кликни по тексту <слово>, цвет пикселя X Y"
            }

        return {"status": "error", "message": "Команда экрана не распознана. Попробуйте: скриншот, анализ экрана, распознай текст"}

    def _handle_system_control_commands(self, text: str) -> Optional[Dict]:
        """Обработка команд System Control через единый интерфейс."""
        if not self.system_control:
            return None  # Модуль недоступен, не обрабатываем

        import re

        # Карта команд: (ключевые слова, метод, аргументы)
        commands = [
            # Питание
            (["выключи компьютер", "выключи пк", "заверши работу"], "shutdown", {}),
            (["перезагрузи компьютер", "перезагрузи пк", "рестарт"], "restart", {}),
            (["отмени выключение", "отмена выключения"], "cancel_shutdown", {}),
            (["заблокируй экран", "заблокируй компьютер", "лок"], "lock_screen", {}),
            (["спящий режим", "усни", "сон"], "sleep", {}),
            (["гибернация", "гибернацию"], "hibernate", {}),
            (["выход из системы", "выйти из системы", "logoff"], "logoff", {}),

            # Громкость
            (["громче", "увеличь громкость", "добавь звука"], "volume_up", {}),
            (["тише", "уменьши громкость", "убавь звук"], "volume_down", {}),
            (["выключи звук", "без звука", "мьют", "mute"], "mute", {"state": True}),
            (["включи звук", "анмьют"], "mute", {"state": False}),

            # Яркость
            (["яркость", "ярче", "тусклее"], "_handle_brightness", {"text": text}),

            # Монитор
            (["выключи монитор", "монитор выкл"], "set_display_power", {"state": "off"}),
            (["включи монитор", "монитор вкл"], "set_display_power", {"state": "on"}),

            # Процессы
            (["список процессов", "процессы", "что работает"], "list_processes", {"limit": 15}),
            (["убеди процесс", "закрой процесс", "уничтожь процесс"], "_handle_kill_process", {"text": text}),

            # Сеть
            (["мой ip", "публичный ip", "внешний ip"], "get_public_ip", {}),
            (["очисти dns", "сбрось dns", "flush dns"], "flush_dns", {}),
            (["пропингуй", "пинг"], "_handle_ping", {"text": text}),

            # Диски
            (["диски", "диск", "место на диске"], "list_drives", {}),

            # Батарея
            (["батарея", "заряд", "батарею"], "get_battery", {}),

            # Системная информация
            (["системная информация", "информация о системе", "спецификации"], "get_system_info", {}),

            # Окна
            (["список окон", "окна", "какие окна открыты"], "list_windows", {}),
            (["сверни все окна", "сверни все", "покажи рабочий стол"], "minimize_all", {}),

            # Автозапуск
            (["автозапуск выключи", "убери из автозапуска"], "autostart_disable", {}),
            (["статус автозапуска", "автозапуск статус"], "autostart_status", {}),
            (["автозапуск включи", "добавь в автозапуск"], "autostart_enable", {}),

            # Скриншот
            (["скриншот", "снимок экрана", "сделай скриншот"], "screenshot", {}),

            # Клавиатура/мышь
            (["нажми клавишу", "нажми кнопку"], "_handle_key_press", {"text": text}),
            (["горячие клавиши", "хоткей", "hotkey", "комбинация клавиш"], "_handle_hotkey", {"text": text}),
            (["введи текст", "напечатай", "набери"], "_handle_type_text", {"text": text}),

            # Реестр
            (["реестр прочитай", "прочитай реестр"], "_handle_registry", {"text": text}),

            # Wake on LAN
            (["разбуди компьютер", "wake on lan", "wol"], "_handle_wol", {"text": text}),
        ]

        for keywords, method_name, kwargs in commands:
            if any(kw in text for kw in keywords):
                method = getattr(self.system_control, method_name, None)
                if method:
                    return method(**kwargs)
                return {"status": "error", "message": f"Метод {method_name} не найден"}

        return None

    def _handle_brightness(self, text: str) -> Dict:
        """Обработка команд яркости."""
        import re
        match = re.search(r'(\d+)', text)
        if match:
            level = int(match.group(1))
            return self.system_control.set_brightness(level)
        if "ярче" in text or "увеличь" in text:
            return self.system_control.set_brightness(80)
        if "тусклее" in text or "уменьши" in text:
            return self.system_control.set_brightness(30)
        return self.system_control.get_brightness()

    def _handle_kill_process(self, text: str) -> Dict:
        """Обработка убийства процесса."""
        import re
        proc_name = ""
        for kw in ["убеди процесс", "закрой процесс", "уничтожь процесс"]:
            if kw in text:
                proc_name = text.replace(kw, "").strip()
                break
        if proc_name:
            return self.system_control.kill_process(proc_name)
        return {"status": "error", "message": "Укажите имя процесса"}

    def _handle_ping(self, text: str) -> Dict:
        """Обработка пинга."""
        import re
        match = re.search(r'(?:пропингуй|пинг)\s+(\S+)', text)
        host = match.group(1) if match else "google.com"
        return self.system_control.ping(host)

    def _handle_key_press(self, text: str) -> Dict:
        """Обработка нажатия клавиши."""
        import re
        match = re.search(r'нажми (?:клавишу|кнопку)\s+(\S+)', text)
        if match:
            return self.system_control.key_press(match.group(1))
        return {"status": "error", "message": "Укажите клавишу"}

    def _handle_hotkey(self, text: str) -> Dict:
        """Обработка горячих клавиш."""
        import re
        match = re.search(r'(?:хоткей|горячие клавиши|комбинация)\s+(.+)', text)
        if match:
            keys = [k.strip() for k in match.group(1).replace(' ', '').split('+')]
            return self.system_control.hotkey(*keys)
        return {"status": "error", "message": "Укажите комбинацию (например: ctrl+c)"}

    def _handle_type_text(self, text: str) -> Dict:
        """Обработка ввода текста."""
        import re
        match = re.search(r'(?:введи текст|напечатай|набери)\s+(.+)', text)
        if match:
            return self.system_control.type_text(match.group(1))
        return {"status": "error", "message": "Укажите текст для ввода"}

    def _handle_registry(self, text: str) -> Dict:
        """Обработка реестра."""
        return {"status": "error", "message": "Укажите: реестр прочитай HKCU путь имя"}

    def _handle_wol(self, text: str) -> Dict:
        """Обработка Wake on LAN."""
        import re
        match = re.search(r'(?:разбуди|wol)\s+([0-9a-fA-F:.-]+)', text)
        if match:
            return self.system_control.wake_on_lan(match.group(1))
        return {"status": "error", "message": "Укажите MAC адрес"}

    def _handle_weather_command(self, text: str) -> Dict:
        """Обработка команды погоды."""
        if not self.weather_module:
            return {"status": "error", "message": "Модуль погоды не загружен"}

        try:
            city = str(self.config.get("weather.city", "Москва") or "Москва")
        except Exception:
            city = "Москва"
        cities = ["москва", "санкт-петербург", "питер", "новосибирск", "екатеринбург", "казань", "нижний новгород"]

        for c in cities:
            if c in text.lower():
                city = c.capitalize()
                break

        res = self.weather_module.get_weather(city)
        if isinstance(res, dict) and res.get("status") == "ok" and not res.get("message"):
            try:
                res["message"] = self.weather_module.format_weather_message(res)
            except Exception:
                pass
        return res

    def _handle_currency_command(self, text: str) -> Dict:
        """Обработка команды курса валют."""
        if not self.currency_module:
            return {"status": "error", "message": "Модуль валют не загружен"}
        return self.currency_module.get_rates()

    def _handle_news_command(self, text: str) -> Dict:
        """Обработка команды новостей."""
        if not self.news_module:
            return {"status": "error", "message": "Модуль новостей не загружен"}
        res = self.news_module.get_news()
        if isinstance(res, dict) and res.get("status") == "ok" and not res.get("message"):
            try:
                res["message"] = self.news_module.format_news_message(res)
            except Exception:
                pass
        return res

    def start(self):
        """Запуск системы JARVIS."""
        self.logger.info("Запуск JARVIS...")
        self.running = True

        # Загрузка плагинов
        self.plugin_manager.load_plugins()

        # Загрузка агентов
        self.agent_manager.initialize_agents()

        # Запуск голосового распознавания
        if self.voice_recognizer:
            self.voice_recognizer.start_listening()

        self.logger.info("JARVIS запущен и готов к работе")

        # Приветствие Джарвиса при старте (голосом, если доступно)
        try:
            import datetime as _dt
            greeting = _jarvis_greeting(_dt.datetime.now().hour)
            if greeting and not getattr(self, "quiet_mode", False):
                self.speak(greeting)
        except Exception:
            pass

        if self.toast_notifications:
            self.toast_notifications.show_toast("JARVIS", "Система запущена")

    def stop(self):
        """Остановка системы JARVIS."""
        self.logger.info("Остановка JARVIS...")
        self.running = False

        # Остановка голосового распознавания
        if self.voice_recognizer:
            self.voice_recognizer.stop_listening()

        # Остановка интернет-туннеля удалённого доступа (cloudflared)
        try:
            from core.tunnel import stop_all_tunnels
            stop_all_tunnels()
        except Exception:
            pass

        if self.toast_notifications:
            self.toast_notifications.show_toast("JARVIS", "Система остановлена")

        self.logger.info("JARVIS остановлен")

    def get_status(self) -> Dict:
        """Получить статус системы."""
        return {
            "running": self.running,
            "modules_loaded": len(self.modules),
            "plugins_loaded": len(self.plugin_manager.loaded),
            "agents_active": self.agent_manager.get_active_count(),
            "voice_recognizer": self.voice_recognizer is not None,
            "command_processor": self.command_processor is not None,
            "process_manager": self.process_manager is not None,
            "network_manager": self.network_manager is not None,
            "ml_engine": self.ml_engine is not None
        }

    def initialize(self):
        """Публичная обёртка для инициализации модулей (совместимость с main.py)."""
        self._init_modules()
