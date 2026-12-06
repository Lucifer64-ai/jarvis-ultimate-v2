# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# Assets (иконки и ресурсы) — опциональны
import os
SPEC_DIR = os.path.dirname(os.path.abspath(SPECPATH))
ROOT_DIR = os.path.abspath(os.path.join(SPEC_DIR, '..'))
assets_dir = os.path.join(ROOT_DIR, 'assets')

# Все data-файлы для включения в сборку
datas = []

def _add_data(src, dst):
    """Добавить data-файл/папку только если он существует."""
    src_path = os.path.normpath(os.path.join(ROOT_DIR, src))
    if os.path.exists(src_path):
        datas.append((src, dst))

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
if os.path.isdir(assets_dir):
    _add_data('../assets', 'assets')

# Иконка — только если файл существует
icon_path = os.path.join(assets_dir, 'jarvis.ico') if os.path.isdir(assets_dir) else None
if icon_path and not os.path.isfile(icon_path):
    icon_path = None

a = Analysis(
    ['../main.py'],
    pathex=[ROOT_DIR],
    binaries=[],
    datas=datas,
    distpath=os.path.join(ROOT_DIR, 'dist'),
    hiddenimports=[
        # Core audio / TTS
        'pyttsx3',
        'speech_recognition',
        # System monitoring
        'psutil',
        'cpuinfo',
        # Windows-specific
        'win32gui',
        'win32con',
        'win32api',
        'win32security',
        'pywintypes',
        'pycaw',
        'comtypes',
        'send2trash',
        'win10toast',
        # UI
        'pystray',
        'PIL',
        'PIL.Image',
        'PIL.ImageDraw',
        'PIL.ImageGrab',
        'plyer',
        'tkinter',
        'tkinter.ttk',
        'tkinter.messagebox',
        # AI & ML
        'openai',
        'sklearn',
        'sklearn.svm',
        'sklearn.pipeline',
        'sklearn.feature_extraction',
        'joblib',
        'numpy',
        'scipy',
        # Network & Smart Home
        'aiohttp',
        'websockets',
        'requests',
        'paho.mqtt.client',
        # Environment
        'dotenv',
        # QR-code
        'qrcode',
        'qrcode.image.pil',
        # Computer Vision
        'cv2',
        'pytesseract',
        # Audio
        'sounddevice',
        'pygame',
        # File Organizer
        'watchdog',
        'watchdog.observers',
        'watchdog.events',
        # Face Recognition
        'face_recognition',
        # HTTP / SSL
        'urllib3',
        'certifi',
        'charset_normalizer',
        'idna',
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

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='JARVIS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_path,
    version='version_info.txt',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='JARVIS',
    distpath=os.path.join(ROOT_DIR, 'dist'),
)
