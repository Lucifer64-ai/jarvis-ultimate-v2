# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# Assets (иконки и ресурсы) — опциональны
import os
# SPECPATH — уже каталог, в котором лежит spec-файл (build/); не берём dirname ещё раз
SPEC_DIR = os.path.abspath(SPECPATH)
ROOT_DIR = os.path.abspath(os.path.join(SPEC_DIR, '..'))
assets_dir = os.path.join(ROOT_DIR, 'assets')

# Все data-файлы для включения в сборку
datas = []
binaries = []

# Нативные DLL пакетов, которые PyInstaller не собирает автоматически:
# - llama_cpp/lib/*.dll (иначе frozen-приложение падает с WinError 3 на add_dll_directory)
# - vosk/*.dll (libvosk.dll и зависимости лежат прямо в пакете)
def _add_pkg_binaries(pkg_name, rel_subdir=''):
    try:
        import importlib.util as _ilu
        _spec = _ilu.find_spec(pkg_name)
        if not _spec or not _spec.origin:
            return
        _base = os.path.dirname(os.path.abspath(_spec.origin))
        src_dir = os.path.join(_base, rel_subdir) if rel_subdir else _base
        dest_dir = f"{pkg_name}/{rel_subdir}".replace("\\", "/").strip("/") if rel_subdir else pkg_name
        if os.path.isdir(src_dir):
            for _name in os.listdir(src_dir):
                if _name.lower().endswith((".dll", ".pyd", ".so", ".dylib")):
                    binaries.append((os.path.join(src_dir, _name), dest_dir))
    except Exception:
        pass

_add_pkg_binaries('llama_cpp', 'lib')
_add_pkg_binaries('vosk', '')

# scipy 1.17 динамически импортирует подмодули array_api_compat — собираем все
_extra_hidden = []
try:
    from PyInstaller.utils.hooks import collect_submodules as _collect_submodules
    _extra_hidden += _collect_submodules('scipy._lib.array_api_compat')
except Exception:
    pass

def _add_data(src, dst):
    """Добавить data-файл/папку только если он существует."""
    src_path = os.path.normpath(os.path.join(SPEC_DIR, src))
    if os.path.exists(src_path):
        datas.append((src_path, dst))

_add_data('../config.json', '.')
_add_data('../.env.example', '.')
_add_data('../requirements.txt', '.')
_add_data('../README.md', '.')
_add_data('../core', 'core')
_add_data('../hud', 'hud')
_add_data('../modules', 'modules')
_add_data('../voice', 'voice')
_add_data('../ui', 'ui')
_add_data('../automation', 'automation')
_add_data('../ai', 'ai')
_add_data('../smart_home', 'smart_home')
_add_data('../mobile', 'mobile')
_add_data('../agents', 'agents')
_add_data('../scripts', 'scripts')
_add_data('../plugins', 'plugins')
_add_data('../hardware', 'hardware')
_add_data('../data', 'data')
_add_data('../assets', 'assets')
_add_data('../models', 'models')
_add_data('../tools', 'tools')

# Данные пакета piper-tts (espeak-ng-data) для оффлайн-синтеза речи
try:
    from PyInstaller.utils.hooks import collect_data_files
    for _pkg in ('piper_tts',):
        try:
            datas.extend(collect_data_files(_pkg))
        except Exception:
            pass
except Exception:
    pass

# Иконка — создаем если нет
icon_path = os.path.join(assets_dir, 'jarvis.ico')
if not os.path.isfile(icon_path):
    # Создаем простую иконку если нет
    try:
        from PIL import Image, ImageDraw
        os.makedirs(assets_dir, exist_ok=True)
        img = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        # Рисуем простую иконку JARVIS
        draw.ellipse([16, 16, 240, 240], outline=(0, 200, 255), width=8)
        draw.ellipse([48, 48, 208, 208], outline=(0, 255, 255), width=4)
        draw.ellipse([96, 96, 160, 160], fill=(0, 255, 255, 200))
        draw.ellipse([112, 112, 144, 144], fill=(255, 255, 255))
        img.save(icon_path, format='ICO', sizes=[(16,16), (32,32), (48,48), (64,64), (128,128), (256,256)])
    except Exception:
        icon_path = None

a = Analysis(
    ['../main.py'],
    pathex=[ROOT_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=_extra_hidden + [
        'core.tunnel',
        # Core audio / TTS
        'pyttsx3',
        'speech_recognition',
        'pyttsx3.drivers',
        'pyttsx3.drivers.sapi5',
        'piper',
        'piper_tts',
        'piper_tts.__main__',
        'onnxruntime',
        'llama_cpp',
        'llama_cpp.llama_chat_format',
        'vosk',
        'pyaudio',
        # System monitoring
        'psutil',
        'cpuinfo',
        # Windows-specific
        'win32gui',
        'win32con',
        'win32api',
        'win32security',
        'win32process',
        'win32event',
        'win32file',
        'pywintypes',
        'pycaw',
        'comtypes',
        'comtypes.gen',
        'send2trash',
        'win10toast',
        'win10toast.win10toast',
        'win10toast_click',
        'plyer.platforms.win.notification',
        # UI
        'pystray',
        'PIL',
        'PIL.Image',
        'PIL.ImageDraw',
        'PIL.ImageGrab',
        'PIL.ImageTk',
        'PIL._tkinter_finder',
        'plyer',
        'plyer.platforms.win',
        'tkinter',
        'tkinter.ttk',
        'tkinter.messagebox',
        'tkinter.filedialog',
        'tkinter.colorchooser',
        # AI & ML
        'openai',
        'sklearn',
        'sklearn.svm',
        'sklearn.pipeline',
        'sklearn.feature_extraction',
        'sklearn.preprocessing',
        'sklearn.model_selection',
        'joblib',
        'numpy',
        'scipy',
        'scipy._cyutility',
        'scipy._lib._ccallback',
        'scipy._lib._ccallback_c',
        'scipy.sparse',
        'scipy.special',
        # Network & Smart Home
        'aiohttp',
        'websockets',
        'requests',
        'paho.mqtt.client',
        # Environment
        'dotenv',
        'python_dotenv',
        # QR-code
        'qrcode',
        'qrcode.image.pil',
        'qrcode.image.svg',
        # Computer Vision
        'cv2',
        'pytesseract',
        # Audio
        'sounddevice',
        'soundfile',
        'pygame',
        'pygame._sdl2',
        # File Organizer
        'watchdog',
        'watchdog.observers',
        'watchdog.events',
        'watchdog.observers.api',
        # Face Recognition
        'face_recognition',
        'face_recognition_models',
        'dlib',
        # HTTP / SSL
        'urllib3',
        'certifi',
        'charset_normalizer',
        'idna',
        # JARVIS modules
        'core',
        'core.brain',
        'core.config',
        'core.settings_hooks',
        'core.model_manager',
        'core.diagnostics',
        'core.firewall',
        'core.server_manager',
        'core.software_manager',
        'core.restart',
        'ui.global_hotkey',
        'core.websocket_server',
        'core.task_store',
        'core.qr_connection',
        'core.event_bus',
        'core.plugin_manager',
        'modules',
        'modules.app_analyzer',
        'modules.app_launcher',
        'modules.avatar_3d',
        'modules.clean_desktop',
        'modules.currency',
        'modules.desktop_control',
        'modules.face_recognition',
        'modules.file_organizer',
        'modules.files',
        'modules.hardware',
        'modules.hud',
        'modules.keyboard_lighting',
        'modules.macro_automation',
        'modules.mouse_control',
        'modules.network',
        'modules.network_manager',
        'modules.news',
        'modules.power',
        'modules.process_manager',
        'modules.processes',
        'modules.proactive_assistant',
        'modules.registry',
        'modules.screen_analyzer',
        'modules.smart_home',
        'modules.system_control',
        'modules.system_monitor',
        'modules.system',
        'modules.toast_notifications',
        'modules.user_memory',
        'modules.voice_personality',
        'modules.wake_word_service',
        'modules.weather',
        'modules.windows',
        'modules.windows_integration',
        'ai',
        'ai.vision',
        'ai.game_agent',
        'ai.hardware_profile',
        'ai.jarvis_persona',
        'ai.pixel_eyes',
        'ai.wake_word',
        'ai.browser_automation',
        'ai.hybrid_intent',
        'ai.confirmation_shell',
        'ai.subagent_orchestration',
        'ai.streaming_tts',
        'ai.live_dashboard',
        'ai.plugin_ecosystem',
        'ai.learning_manager',
        'ai.context_manager',
        'ai.chatgpt_integration',
        'ai.ollama_integration',
        'ai.local_llm',
        'ai.llm_router',
        'ai.ml_engine',
        'ai.adaptive_ml',
        'ai.pattern_recognizer',
        'ai.optimization_agents',
        'ai.alias_system',
        'ai.chatgpt',
        'ai.user_profile',
        'ai.voice_enhancer',
        'ui',
        'ui.main_window',
        'ui.chat_window',
        'ui.qr_dialog',
        'ui.devices_dialog',
        'ui.settings_dialog',
        'voice.silero_tts',
        'voice.tts_utils',
        'torch.package',
        'torch.package.PackageImporter',
        'ui.jarvis_hologram',
        'ui.holographic_hud',
        'ui.hud',
        'ui.tray',
        'ui.settings_window',
        'ui.notifications',
        'ui.env_editor',
        'hud',
        'hud.jarvis_hud',
        'hud.holographic_ui',
        'voice',
        'voice.recognizer',
        'voice.speaker',
        'voice.listener',
        'voice.commands',
        'voice.command_processor',
        'automation',
        'automation.macros',
        'automation.scheduler',
        'automation.triggers',
        'smart_home',
        'smart_home.home_assistant',
        'smart_home.devices',
        'smart_home.scenes',
        'smart_home.sensors',
        'mobile',
        'mobile.websocket',
        'mobile.server',
        'mobile.auth',
        'agents',
        'agents.agent_manager',
        'agents.base_agent',
        'agents.rag_system',
        'agents.data_connectors',
        'agents.document_processor',
        'agents.ai_service',
        'agents.programmer',
        'agents.web_developer',
        'agents.designer',
        'agents.data_analyst',
        'agents.devops',
        'agents.file_saver',
        'hardware',
        'hardware.hardware_manager',
        'hardware.servo_controller',
        'hardware.sensor_manager',
        'hardware.led_controller',
        'hardware.holographic_display',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Подготовка аргументов для EXE
# NOTE: version='version_info.txt' отключён, т.к. PyInstaller 6.x имеет баг в
# utils/win32/versioninfo.py: StringFileInfo.__repr__ использует '%'-форматирование
# с кортежем kids, что вызывает TypeError при >1 StringTable (EN + RU).
# Версию можно добавить постфактум через rcedit или патч versioninfo.py.
# ВАЖНО: в PyInstaller 6 PYZ и списки scripts/binaries передаются в EXE()
# ТОЛЬКО позиционными аргументами. Раньше здесь были kwargs pyz=/scripts=/binaries=,
# которые PyInstaller молча игнорировал: в PKG не попадали ни PYZ, ни main.py,
# exe получался пустой оболочкой 0.3 МБ и запускался без какого-либо кода.
exe_kwargs = dict(
    exclude_binaries=True,
    name='JARVIS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
if icon_path:
    exe_kwargs['icon'] = icon_path

exe = EXE(pyz, a.scripts, [], **exe_kwargs)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='JARVIS',
    distpath=os.path.join(ROOT_DIR, 'dist'),
)
