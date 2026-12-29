# JARVIS Ultimate - Windows Build Instructions

## Prerequisites (Windows)

1. **Python 3.10+** - https://python.org
2. **Inno Setup 6+** - https://jrsoftware.org/isdl.php (required for installer)
3. **UPX** (optional, for executable compression) - https://upx.github.io/
4. **Git** - https://git-scm.com/

## Quick Build (Recommended)

```cmd
# 1. Clone repository
git clone https://github.com/Lucifer64-ai/jarvis-ultimate-v2.git
cd jarvis-ultimate-v2

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Build everything (exe + installer)
python build.py
```

**Output:**
- Executable: `dist\JARVIS\JARVIS.exe`
- Installer: `installer\output\JARVIS_Ultimate_Setup_2.0.0.exe`

---

## Build Options

```cmd
# Only build executable (skip installer)
python build.py --only-exe

# Only build installer (requires existing exe)
python build.py --only-installer

# Debug build (console window visible)
python build.py --debug

# Skip installer creation
python build.py --skip-installer

# Don't clean before build
python build.py --no-clean
```

---

## Legacy Build Scripts

### Batch Script (build.bat)
```cmd
cd build
build.bat
```
Builds only the executable to `dist\JARVIS\JARVIS.exe`

### PowerShell Script (build.ps1)
```powershell
cd build
.\build.ps1
```
Same as batch but with colored output

### Installer Only (build_installer.bat)
```cmd
cd installer
build_installer.bat
```
Creates installer from existing `dist\JARVIS` folder

---

## What Gets Included

### Executable (PyInstaller)
- All Python modules: `core`, `modules`, `ai`, `voice`, `ui`, `automation`, `smart_home`, `mobile`, `agents`, `hardware`, `scripts`
- Configuration: `config.json`, `.env.example`, `README.md`
- Assets: `assets\jarvis.ico` (bundled static J.A.R.V.I.S. icon)
- Version info: `build\version_info.txt`
- Hidden imports for all dependencies

### Installer (Inno Setup)
- Offline self-contained setup: includes `JARVIS.exe`, `_internal\` (PyInstaller runtime), `config.json`, `.env.example`, `README.md`
- Does not download anything at install time
- Creates directories: `data`, `logs`, `plugins`, `models`, `backups`
- Start Menu shortcuts + installer icon from `assets\jarvis.ico`
- Preserves existing `config.json` on reinstall (`onlyifdoesntexist`)
- Installed app runs without Python on the machine
- Start Menu shortcuts
- Optional Desktop shortcut
- Optional Quick Launch shortcut (Windows 7 and below)
- Optional Auto-start registry entry
- Optional Clean Desktop mode setting
- Uninstaller with confirmation dialog
- Russian and English languages

---

## Troubleshooting

### PyInstaller fails
```cmd
# Reinstall PyInstaller
pip install --upgrade pyinstaller

# Clear cache
python build.py --clean
```

### Inno Setup not found
- Install Inno Setup 6+ from https://jrsoftware.org/isdl.php
- Ensure `iscc.exe` is in PATH or in default location

### Missing modules in executable
- Check `build/jarvis.spec` hiddenimports
- Add missing imports to hiddenimports list

### Icon not showing
- Ensure `assets/jarvis.ico` exists (bundled in the repository)

### UPX compression fails
```cmd
# Install UPX
# Windows: download from https://upx.github.io/ and add to PATH
# Or disable in build/jarvis.spec: upx=False
```

---

## File Structure After Build

```
jarvis-ultimate/
├── dist/
│   └── JARVIS/
│       ├── JARVIS.exe           # Main executable
│       ├── config.json          # Configuration
│       ├── .env                 # Environment (copy from .env.example)
│       ├── README.md            # Documentation
│       ├── _internal/           # PyInstaller bundled libraries
│       ├── data/                # User data (created at runtime)
│       ├── logs/                # Log files (created at runtime)
│       ├── plugins/             # Plugin directory
│       ├── models/              # ML models directory
│       └── backups/             # Backup directory
├── installer/
│   ├── output/
│   │   └── JARVIS_Ultimate_Setup_2.0.0.exe  # Windows installer
│   ├── package/                 # Staging area (created during build)
│   ├── jarvis_installer.iss     # Inno Setup script
│   ├── install_notes.txt        # Pre-install info
│   └── build_installer.bat      # Legacy installer builder
└── build/
    ├── jarvis.spec              # PyInstaller spec
    └── version_info.txt         # Version resource
```

---

## Distribution

The installer (`JARVIS_Ultimate_Setup_2.0.0.exe`) is a standalone Windows installer that:
- Requires admin rights (for Program Files installation)
- Installs to `%ProgramFiles%\JARVIS Ultimate\`
- Creates Start Menu entries
- Optionally creates desktop shortcut
- Optionally registers auto-start
- Includes uninstaller

Users just need to:
1. Run the installer
2. Configure `.env` with API keys
3. Launch from Start Menu or Desktop

---

## Version Information

Current version: **2.0.0**
- App ID: `{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}`
- Publisher: Lucifer64-ai
- Architecture: x64 only
- Compression: LZMA2 Ultra64

To update version, edit:
- `config.json` → `"version": "x.y.z"`
- `installer/jarvis_installer.iss` → `#define MyAppVersion "x.y.z"`
- `build/version_info.txt` → `filevers=(x, y, z, 0)`