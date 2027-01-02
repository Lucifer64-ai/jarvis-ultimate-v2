"""
#JARVIS Ultimate - Полнофункциональный AI-ассистент
"""

import sys
import time
import threading
import asyncio
import os

_FAULTHANDLER_FILE = None


def _log_dirs():
    """Каталоги логов: пользовательский и (в frozen-сборке) рядом с exe."""
    dirs = []
    base = os.environ.get("JARVIS_HOME")
    if not base:
        if os.name == "nt":
            base = os.path.join(
                os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                "JARVIS Ultimate",
            )
        else:
            base = os.path.join(os.path.expanduser("~"), ".local", "share", "jarvis-ultimate")
    dirs.append(os.path.join(base, "logs"))
    if getattr(sys, "frozen", False):
        try:
            dirs.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "logs"))
        except Exception:
            pass
    return dirs


def _append_log(filename: str, text: str) -> None:
    """Дописать строку в лог во всех каталогах логов (ошибки игнорируются)."""
    for logs in _log_dirs():
        try:
            os.makedirs(logs, exist_ok=True)
            with open(os.path.join(logs, filename), "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except Exception:
            pass


def _log_stage(message: str) -> None:
    """Отметка этапа запуска в logs/startup.log (видна даже при падении)."""
    try:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        _append_log("startup.log", f"[{stamp}] {message}")
    except Exception:
        pass


def _install_early_crash_handler():
    """Ранний обработчик ошибок: пишет traceback в logs/crash.log до любых импортов.

    В оконной сборке (console=False) stderr некуда выводить, поэтому любые
    исключения и аварийные падения на старте должны попадать в файл.
    """
    def _hook(exc_type, exc_value, exc_tb):
        import traceback
        tb = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        _append_log("crash.log", f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Необработанная ошибка:\n{tb}")
        try:
            sys.__excepthook__(exc_type, exc_value, exc_tb)
        except Exception:
            pass

    sys.excepthook = _hook

    # Ошибки в фоновых потоках (агенты, распознавание, TTS, updater) — тоже в crash.log
    try:
        import threading as _threading
        _orig_thread_hook = getattr(_threading, "excepthook", None)

        def _thread_hook(args):
            try:
                tb = "".join(traceback.format_exception(
                    args.exc_type, args.exc_value, args.exc_traceback
                ))
                tname = getattr(getattr(args, "thread", None), "name", "?")
                _append_log("crash.log", f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Поток {tname}:\n{tb}")
            except Exception:
                pass
            if callable(_orig_thread_hook):
                try:
                    _orig_thread_hook(args)
                except Exception:
                    pass

        _threading.excepthook = _thread_hook
    except Exception:
        pass

    # Необработанные исключения в __del__/финализаторах
    try:
        _orig_unraisable = getattr(sys, "unraisablehook", None)

        def _unraisable_hook(unraisable):
            try:
                tb = "".join(traceback.format_exception(
                    unraisable.exc_type, unraisable.exc_value, unraisable.exc_traceback
                )) if getattr(unraisable, "exc_traceback", None) is not None else str(
                    getattr(unraisable, "exc_value", unraisable)
                )
                _append_log("crash.log", f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Unraisable:\n{tb}")
            except Exception:
                pass
            if callable(_orig_unraisable):
                try:
                    _orig_unraisable(unraisable)
                except Exception:
                    pass

        sys.unraisablehook = _unraisable_hook
    except Exception:
        pass

    # Аварийные падения на уровне native-кода (access violation, abort и т.п.)
    try:
        import faulthandler
        global _FAULTHANDLER_FILE
        for logs in _log_dirs():
            try:
                os.makedirs(logs, exist_ok=True)
                fh = open(os.path.join(logs, "faulthandler.log"), "a", encoding="utf-8")
                _FAULTHANDLER_FILE = fh
                faulthandler.enable(file=fh, all_threads=True)
                break
            except Exception:
                continue
    except Exception:
        pass

    # След запуска в logs/startup.log (рядом с exe и в пользовательском каталоге)
    try:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        info = f"[{stamp}] start exe={sys.executable!r} argv={sys.argv!r} cwd={os.getcwd()!r}"
        _append_log("startup.log", info)
    except Exception:
        pass


_install_early_crash_handler()

# Автообновление: если есть скачанный overlay из GitHub — ставим его
# в начало sys.path до импортов core.*, чтобы подхватились обновлённые модули.
try:
    from core.updater import install_overlay_path, start_background_check
    install_overlay_path()
except Exception:
    start_background_check = None  # type: ignore

# Настройка пути для импорта модулей PyInstaller
try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    def load_dotenv(*args, **kwargs):
        return False

try:
    from core.brain import JarvisBrain
except Exception:
    import traceback
    _tb = traceback.format_exc()
    _append_log("crash.log", "[import core.brain]\n" + _tb)
    _log_stage("FATAL: import core.brain failed")
    raise

try:
    from core.websocket_server import create_websocket_server
    _WEBSOCKET_AVAILABLE = True
except Exception as _e:
    create_websocket_server = None
    _WEBSOCKET_AVAILABLE = False
    _append_log("crash.log", f"[import core.websocket_server] {_e!r}")

try:
    from core.qr_connection import create_qr_connection_manager
    _QR_AVAILABLE = True
except Exception as _e:
    create_qr_connection_manager = None
    _QR_AVAILABLE = False
    _append_log("crash.log", f"[import core.qr_connection] {_e!r}")

_log_stage("module imports completed")

# Диагностика проблемных импортов в frozen-сборке (включается JARVIS_DIAG=1)
if os.environ.get("JARVIS_DIAG"):
    try:
        from scipy._lib._ccallback import LowLevelCallable  # noqa: F401
        _log_stage("diag: scipy._lib._ccallback ok")
    except Exception:
        import traceback as _tbmod
        _append_log("crash.log", "diag scipy._lib._ccallback failed:\n" + _tbmod.format_exc())
        _log_stage("diag: scipy._lib._ccallback failed")


def _run_llm_smoke(brain) -> bool:
    """Диагностическая загрузка локальной GGUF-модели (JARVIS_SMOKE_LLM=1, для CI)."""
    try:
        router = getattr(brain, "llm_router", None)
        lc = getattr(router, "llama_cpp", None) if router is not None else None
        if lc is None:
            _log_stage("llm smoke: llama_cpp module missing")
            return False
        _log_stage(f"llm smoke: loading {getattr(lc, 'model_path', '')}")
        try:
            lc.n_ctx = min(int(getattr(lc, "n_ctx", 2048) or 2048), 2048)
        except Exception:
            pass
        try:
            lc.max_tokens = 8
        except Exception:
            pass
        result = lc.chat("Ответь одним словом: ок")
        ok = (isinstance(result, dict) and result.get("status") == "ok"
              and bool(str(result.get("message", "")).strip()))
        _log_stage(f"llm smoke: {'ok' if ok else 'fail'} {str(result)[:200]}")
        return ok
    except Exception as e:
        _log_stage(f"llm smoke: error {e!r}")
        return False


def _openai_api_key(brain) -> str:
    """Ключ OpenAI: .env (Config.openai_api_key) -> окружение -> config.json."""
    try:
        return (
            brain.config.openai_api_key
            or brain.config.get_env("OPENAI_API_KEY")
            or brain.config.get("ai.api_key", "")
            or ""
        )
    except Exception:
        return ""


def _gui_available() -> bool:
    """Можно ли запускать Qt GUI (есть ли дисплей/платформа)."""
    if os.environ.get("QT_QPA_PLATFORM"):
        return os.environ["QT_QPA_PLATFORM"] != ""
    if os.name == "nt" or sys.platform == "darwin":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


_SINGLE_INSTANCE_HANDLE = None


def _acquire_single_instance() -> bool:
    """Не дать запустить второй экземпляр JARVIS (он создаёт вторую трей-иконку и слушает микрофон)."""
    global _SINGLE_INSTANCE_HANDLE
    if os.name != "nt":
        return True
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        handle = kernel32.CreateMutexW(None, False, "Local\\JARVIS_Ultimate_SingleInstance")
        if not handle:
            return True
        ERROR_ALREADY_EXISTS = 183
        if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            try:
                kernel32.CloseHandle(handle)
            except Exception:
                pass
            return False
        _SINGLE_INSTANCE_HANDLE = handle
        return True
    except Exception:
        return True


def enable_windows_autostart():
    """Включить автозапуск JARVIS при включении ПК (Windows)."""
    if os.name != "nt":
        return
    try:
        import winreg
        key = winreg.HKEY_CURRENT_USER
        sub_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        
        # Сначала проверяем, не включён ли уже автозапуск
        try:
            with winreg.OpenKey(key, sub_key, 0, winreg.KEY_READ) as reg_key:
                winreg.QueryValueEx(reg_key, "JARVIS")
                # Автозапуск уже включён
                return
        except FileNotFoundError:
            pass  # Значения нет, продолжаем
        
        exe_path = os.path.abspath(sys.argv[0])
        # Если это скрипт, добавляем python и путь к main.py
        if exe_path.endswith(".py"):
            exe_path = f'"{sys.executable}" "{exe_path}"'
        else:
            exe_path = f'"{exe_path}"'

        with winreg.OpenKey(key, sub_key, 0, winreg.KEY_SET_VALUE) as reg_key:
            winreg.SetValueEx(reg_key, "JARVIS", 0, winreg.REG_SZ, exe_path)
        print("✅ Автозапуск JARVIS при включении ПК включён")
    except Exception as e:
        print(f"⚠️ Не удалось включить автозапуск: {e}")


def main():
    """Главная функция запуска JARVIS."""
    _log_stage("main() entered")
    try:
        _rdelay = float(os.environ.get("JARVIS_RESTART_DELAY", "0") or 0)
        if _rdelay > 0:
            time.sleep(min(_rdelay, 15.0))
            os.environ.pop("JARVIS_RESTART_DELAY", None)
    except Exception:
        pass
    if not _acquire_single_instance():
        _log_stage("second instance detected — exiting")
        try:
            import ctypes
            from ctypes import wintypes as _wt
            user32 = ctypes.windll.user32
            user32.MessageBoxW.argtypes = [_wt.HWND, _wt.LPCWSTR, _wt.LPCWSTR, _wt.UINT]
            user32.MessageBoxW.restype = ctypes.c_int
            user32.MessageBoxW(
                0,
                "JARVIS уже запущен.\nИконка J.A.R.V.I.S. находится в системном трее (справа внизу).",
                "JARVIS Ultimate",
                0x40,
            )
        except Exception as e:
            print(f"JARVIS уже запущен: {e}")
        return
    try:
        from core import __version__ as _app_ver
    except Exception:
        _app_ver = "2.1.0"
    print("=" * 50)
    print(f"  JARVIS Ultimate v{_app_ver}")
    print("  AI Assistant with Learning Capabilities")
    print("=" * 50)
    print()

    # В установленном exe (Program Files) писать в каталог установки нельзя —
    # переключаемся на пользовательский рабочий каталог (LOCALAPPDATA\JARVIS Ultimate).
    try:
        from core.paths import prepare_home
        prepare_home(verbose=True)
        _log_stage(f"prepare_home ok: cwd={os.getcwd()}")
    except Exception as e:
        print(f"⚠️ Не удалось подготовить рабочий каталог: {e}")
        _log_stage(f"prepare_home failed: {e!r}")

    # Инициализация JARVIS
    _log_stage("creating JarvisBrain...")
    try:
        brain = JarvisBrain()
        _log_stage("JarvisBrain initialized")
    except Exception:
        import traceback
        tb = traceback.format_exc()
        print(f"\n❌ Критическая ошибка инициализации: {tb}")
        _append_log("crash.log", f"[JarvisBrain init]\n{tb}")
        _log_stage("FATAL: JarvisBrain init failed")
        sys.exit(1)

    # Диагностика загрузки локальной LLM по запросу CI (обычный запуск не затронут)
    if os.environ.get("JARVIS_SMOKE_LLM") == "1":
        try:
            _run_llm_smoke(brain)
        except Exception as _e:
            _log_stage(f"llm smoke: error {_e!r}")

    # Автообновление из GitHub: проверка/докачка новых файлов + авто-перезапуск
    try:
        if start_background_check:
            def _on_update_applied(res):
                _log_stage(
                    f"github auto-update downloaded: {len(res.get('downloaded', []))} files, "
                    f"failed: {len(res.get('failed', []))}"
                )
                try:
                    brain._notify_ui_status(
                        f"Загружено обновление с GitHub ({len(res.get('downloaded', []))} файл(ов)). "
                        "Перезапускаю JARVIS…"
                    )
                except Exception:
                    pass
                try:
                    auto_restart = bool(brain.config.get("updater.auto_restart", True))
                except Exception:
                    auto_restart = True
                if not auto_restart:
                    return

                def _restart_later():
                    time.sleep(2.0)
                    try:
                        from core.restart import restart_self
                        restart_self(delay=2.5)
                    except Exception:
                        pass
                    try:
                        handler = getattr(brain, "_quit_handler", None)
                        if callable(handler):
                            handler()
                        else:
                            brain.running = False
                    except Exception:
                        pass

                threading.Thread(target=_restart_later, daemon=True, name="jarvis-auto-restart").start()

            try:
                _interval = int(brain.config.get("updater.check_interval_sec", 300) or 300)
            except Exception:
                _interval = 300
            start_background_check(interval_sec=_interval, on_updated=_on_update_applied)
    except Exception:
        pass

    try:

        # Инициализация QR-подключения
        if _QR_AVAILABLE:
            try:
                brain.qr_connection = create_qr_connection_manager(brain)
            except Exception as e:
                print(f"⚠️ QR-подключение не инициализировано: {e}")
        else:
            print("⚠️ QR-подключение пропущено (модуль qrcode не установлен)")

        # Запуск WebSocket сервера в отдельном потоке
        def start_websocket_server():
            """Запуск WebSocket сервера в отдельном потоке."""
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            ws_server = create_websocket_server(brain)
            brain.ws_server = ws_server
            loop.run_until_complete(ws_server.start())

        if _WEBSOCKET_AVAILABLE:
            ws_thread = threading.Thread(target=start_websocket_server, daemon=True)
            ws_thread.start()
            print("✅ WebSocket сервер запущен (порт 8765)")
            print("📱 Мобильное приложение может подключиться через QR-код")
        else:
            print("⚠️ WebSocket сервер пропущен (модуль websockets не установлен)")

        # Запуск мобильного HTTP/WS API (задачи, push-уведомления, команды)
        try:
            if brain.config.get("mobile.enabled", True):
                from mobile.server import MobileServer
                mobile_server = MobileServer(brain)
                mobile_server.start_async()
                print(f"✅ Mobile API запущен (порт {brain.config.mobile_api_port})")
        except Exception as e:
            print(f"⚠️ Mobile API не запущен: {e}")

        # Режим ПК-сервера: автозапуск интернет-туннеля (LAN + доступ из любой сети)
        try:
            from core.server_manager import get_server_manager
            brain.server_manager = get_server_manager(brain)
            if brain.server_manager.start_background(delay=3.0):
                print("✅ Режим сервера JARVIS: автозапуск интернет-туннеля")
            else:
                print("ℹ️ Режим сервера: интернет-туннель отключён (только LAN)")
        except Exception as e:
            print(f"⚠️ Режим сервера не запущен: {e}")

        # Инициализация новых модулей (ленивые импорты —Some модули требуют Windows-специфичных библиотек)
        print("\n🚀 Инициализация новых модулей...")

        # Vision Module
        try:
            from ai.vision import VisionModule
            brain.vision = VisionModule(api_key=_openai_api_key(brain))
            print("✅ Vision Module инициализирован")
        except Exception as e:
            print(f"⚠️ Vision Module не инициализирован: {e}")

        # Pixel Eyes
        try:
            from ai.pixel_eyes import PixelEyes
            brain.pixel_eyes = PixelEyes()
            print("✅ Pixel Eyes инициализирован")
        except Exception as e:
            print(f"⚠️ Pixel Eyes не инициализирован: {e}")

        # Wake Word Detector
        try:
            from ai.wake_word import WakeWordDetector
            brain.wake_word_detector = WakeWordDetector()
            print("✅ Wake Word Detector инициализирован")
        except Exception as e:
            print(f"⚠️ Wake Word Detector не инициализирован: {e}")

        # Browser Automation
        try:
            from ai.browser_automation import BrowserAutomation
            brain.browser = BrowserAutomation()
            print("✅ Browser Automation инициализирован")
        except Exception as e:
            print(f"⚠️ Browser Automation не инициализирован: {e}")

        # Hybrid Intent System
        try:
            from ai.hybrid_intent import HybridIntentSystem
            brain.hybrid_intent = HybridIntentSystem(ai_fallback=brain.process_command)
            print("✅ Hybrid Intent System инициализирован")
        except Exception as e:
            print(f"⚠️ Hybrid Intent System не инициализирован: {e}")

        # Confirmation Shell
        try:
            from ai.confirmation_shell import ConfirmationShell
            brain.confirmation_shell = ConfirmationShell()
            print("✅ Confirmation Shell инициализирован")
        except Exception as e:
            print(f"⚠️ Confirmation Shell не инициализирован: {e}")

        # Sub-Agent Orchestration
        try:
            from ai.subagent_orchestration import SubAgentOrchestrator
            brain.orchestrator = SubAgentOrchestrator()
            print("✅ Sub-Agent Orchestration инициализирован")
        except Exception as e:
            print(f"⚠️ Sub-Agent Orchestration не инициализирован: {e}")

        # Streaming TTS
        try:
            from ai.streaming_tts import StreamingTTS
            brain.streaming_tts = StreamingTTS(api_key=_openai_api_key(brain))
            print("✅ Streaming TTS инициализирован")
        except Exception as e:
            print(f"⚠️ Streaming TTS не инициализирован: {e}")

        # Live Dashboard
        try:
            from ai.live_dashboard import LiveDashboard
            brain.dashboard = LiveDashboard()
            # Запуск Dashboard в отдельном потоке
            dashboard_thread = threading.Thread(target=brain.dashboard.start, daemon=True)
            dashboard_thread.start()
            print("✅ Live Dashboard запущен (порт 8000)")
        except Exception as e:
            print(f"⚠️ Live Dashboard не инициализирован: {e}")

        # Plugin Ecosystem
        try:
            from ai.plugin_ecosystem import PluginEcosystem
            brain.plugins = PluginEcosystem()
            print("✅ Plugin Ecosystem инициализирован")
        except Exception as e:
            print(f"⚠️ Plugin Ecosystem не инициализирован: {e}")

        # === Новые модули JARVIS ===
        # Proactive Assistant (утренний доклад, напоминания, системные алерты)
        try:
            if brain.proactive_assistant:
                brain.proactive_assistant.start()
                print("✅ Proactive Assistant запущен")
        except Exception as e:
            print(f"⚠️ Proactive Assistant не запущен: {e}")

        # System Monitor (CPU, RAM, диск, температура, сеть)
        try:
            if brain.system_monitor:
                brain.system_monitor.start()
                print("✅ System Monitor запущен")
        except Exception as e:
            print(f"⚠️ System Monitor не запущен: {e}")

        # Holographic HUD (полноэкранный overlay)
        # ВНИМАНИЕ: Tkinter HUD требует главный поток и блокирует выполнение.
        # Не запускаем автоматически при включённом Qt GUI.
        # Для запуска используйте: brain.holographic_hud.start() в отдельном процессе.
        try:
            if brain.holographic_hud and not brain.gui_enabled:
                brain.holographic_hud.start()
                print("✅ Holographic HUD запущен")
            elif brain.holographic_hud:
                print("⏭️ Holographic HUD пропущен (Qt GUI использует главный поток)")
        except Exception as e:
            print(f"⚠️ Holographic HUD не запущен: {e}")

        # Face Recognition (пробуждение по лицу)
        try:
            if brain.face_recognition and brain.face_recognition.enabled:
                brain.face_recognition.start()
                print("✅ Face Recognition запущен")
        except Exception as e:
            print(f"⚠️ Face Recognition не запущен: {e}")

        # File Organizer (наблюдение за папкой загрузок)
        try:
            if brain.file_organizer and brain.file_organizer.auto_organize:
                brain.file_organizer.start_watching()
                print("✅ File Organizer запущен (авто-организация)")
        except Exception as e:
            print(f"⚠️ File Organizer не запущен: {e}")

        # Smart Home (Home Assistant / MQTT)
        try:
            if brain.smart_home and brain.smart_home.enabled:
                print("✅ Smart Home инициализирован")
        except Exception as e:
            print(f"⚠️ Smart Home не инициализирован: {e}")

        # Macro Automation, User Memory — не требуют фонового запуска
        try:
            if brain.macro_automation:
                print("✅ Macro Automation инициализирован")
        except Exception as e:
            print(f"⚠️ Macro Automation не инициализирован: {e}")

        try:
            if brain.user_memory:
                print("✅ User Memory инициализирован")
        except Exception as e:
            print(f"⚠️ User Memory не инициализирован: {e}")

        # System Control (полное управление компьютером)
        try:
            if brain.system_control:
                print("✅ System Control инициализирован")
        except Exception as e:
            print(f"⚠️ System Control не инициализирован: {e}")

        # Запуск основного цикла
        _log_stage("calling brain.start()")
        brain.start()
        _log_stage("brain.start() done")

        # Запуск графического интерфейса JARVIS (живое окно с анимациями)
        if brain.gui_enabled and not _gui_available():
            print("⏭️ GUI недоступен (нет дисплея), запуск в консольном режиме")
        if brain.gui_enabled and _gui_available():
            try:
                _log_stage("importing ui.main_window")
                from ui.main_window import run_interface
                # GUI запускается в основном потоке (Qt требует это)
                print("\n🖥️ Запуск графического интерфейса JARVIS...")
                _log_stage("starting GUI run_interface")

                # Запускаем GUI (блокирует основной поток, как и должно быть для Qt)
                run_interface(brain)
                _log_stage("GUI run_interface returned")

            except ImportError as e:
                print(f"⚠️ MainWindow недоступен: {e}")
                print("   Проверьте установку PyQt5: pip install PyQt5")
                # Fallback: консольный цикл с чтением команд
                print("\nJARVIS запущен в консольном режиме. Готов к работе.")
                print("Введите команду и нажмите Enter. Нажмите Ctrl+C для завершения.\n")
                while brain.running:
                    try:
                        text = input("> ").strip()
                    except (EOFError, KeyboardInterrupt):
                        break
                    if not text:
                        continue
                    if text.lower() in ("выход", "exit", "quit", "стоп"):
                        break
                    try:
                        result = brain.process_command(text)
                        msg = result.get("message", "") if isinstance(result, dict) else str(result)
                        print(f"JARVIS: {msg}")
                        if hasattr(brain, "speak"):
                            brain.speak(msg)
                    except Exception as e:
                        print(f"Ошибка выполнения команды: {e}")
                brain.stop()
            except Exception as e:
                print(f"⚠️ Ошибка запуска GUI: {e}")
                import traceback
                tb = traceback.format_exc()
                traceback.print_exc()
                _append_log("crash.log", f"[GUI]\n{tb}")
                _log_stage(f"FATAL: GUI error: {e!r}")
        else:
            print("\nJARVIS запущен в консольном режиме. Готов к работе.")
            print("Введите команду и нажмите Enter. Нажмите Ctrl+C для завершения.\n")
            while brain.running:
                try:
                    text = input("> ").strip()
                except (EOFError, KeyboardInterrupt):
                    break
                if not text:
                    continue
                if text.lower() in ("выход", "exit", "quit", "стоп"):
                    break
                try:
                    result = brain.process_command(text)
                    msg = result.get("message", "") if isinstance(result, dict) else str(result)
                    print(f"JARVIS: {msg}")
                    if hasattr(brain, "speak"):
                        brain.speak(msg)
                except Exception as e:
                    print(f"Ошибка выполнения команды: {e}")
            brain.stop()

    except KeyboardInterrupt:
        print("\n\nПолучен сигнал завершения...")
        brain.stop()
        print("JARVIS остановлен.")
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        import traceback
        tb = traceback.format_exc()
        traceback.print_exc()
        # В оконной сборке (console=False) stderr никуда не виден — пишем в лог
        _append_log("crash.log", f"[main]\n{tb}")
        _log_stage(f"FATAL: {e!r}")
        try:
            brain.stop()
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
