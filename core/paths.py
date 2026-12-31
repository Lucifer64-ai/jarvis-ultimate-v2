"""
JARVIS Paths — выбор записываемого рабочего каталога для данных.

В установленном приложении (Program Files) писать рядом с exe нельзя,
поэтому рабочий каталог (data/, logs/, plugins/, models/) переносится
в пользовательскую папку:
  Windows: %LOCALAPPDATA%\\JARVIS Ultimate
  Linux/macOS: ~/.local/share/jarvis-ultimate
Можно переопределить переменной JARVIS_HOME.
"""

import os
import shutil
import sys
from pathlib import Path
from typing import Optional


def app_home() -> Path:
    """Каталог для изменяемых данных приложения."""
    env = os.environ.get("JARVIS_HOME")
    if env:
        return Path(env).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(base) / "JARVIS Ultimate"
    return Path.home() / ".local" / "share" / "jarvis-ultimate"


def bundle_root() -> Optional[Path]:
    """Каталог, где лежат встроенные данные (модели/конфиг) в frozen-сборке."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return None


def _is_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except Exception:
        return False


def prepare_home(verbose: bool = True) -> Path:
    """Создать рабочий каталог и переключиться в него (chdir).

    Копирует встроенные config.json/.env.example, если их нет,
    и создаёт подкаталоги data/logs/plugins/models.
    """
    home = app_home()
    try:
        home.mkdir(parents=True, exist_ok=True)
    except Exception:
        # последний шанс — текущая папка
        home = Path.cwd()

    for sub in ("data", "logs", "plugins", "models"):
        try:
            (home / sub).mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    # Скопировать встроенный конфиг в пользовательский каталог при первом запуске
    bundle = bundle_root()
    if bundle is not None:
        for name in ("config.json", ".env.example", "README.md"):
            src = bundle / name
            dst = home / name
            if src.is_file() and not dst.exists():
                try:
                    shutil.copy2(src, dst)
                except Exception:
                    pass

    # Миграция устаревших значений в пользовательском config.json
    try:
        import json as _json
        cfg_path = home / "config.json"
        if cfg_path.is_file():
            cfg = _json.loads(cfg_path.read_text(encoding="utf-8"))
            changed = False
            try:
                tts = cfg.setdefault("tts", {})
                if tts.get("primary_engine") == "piper":
                    tts["primary_engine"] = "silero"
                    changed = True
                if tts.get("fallback_engine") == "pyttsx3":
                    tts["fallback_engine"] = "piper"
                    changed = True
                sil = tts.setdefault("silero", {})
                defaults = {
                    "enabled": True,
                    "model_path": "models/tts/silero/v5_6_ru.pt",
                    "speaker": "aidar",
                    "sample_rate": 48000,
                }
                for k, v in defaults.items():
                    if k not in sil:
                        sil[k] = v
                        changed = True
                piper = tts.setdefault("piper", {})
                if piper.get("length_scale") == 1.06:
                    piper["length_scale"] = 1.0
                    changed = True
                if piper.get("pitch") in (None, 0.86):
                    piper["pitch"] = 1.0
                    changed = True
            except Exception:
                pass
            try:
                vosk_path = str(cfg.get("voice", {}).get("vosk", {}).get("model_path", "") or "")
                if "vosk-model-ru-0.42" in vosk_path:
                    cfg["voice"]["vosk"]["model_path"] = "models/vosk/vosk-model-small-ru-0.22"
                    changed = True
            except Exception:
                pass
            # Миграция пути GGUF: после обновления сборки в старом config.json
            # может остаться имя отсутствующей модели — подставляем встроенную.
            try:
                llama_cfg = cfg.setdefault("ai", {}).setdefault("llama_cpp", {})
                raw_model = str(llama_cfg.get("model_path", "") or "").strip()
                bundle = bundle_root()
                roots = [home, Path.cwd()]
                if bundle is not None:
                    roots.append(bundle)
                try:
                    if getattr(sys, "frozen", False):
                        exe_dir = Path(sys.executable).resolve().parent
                        roots.extend([exe_dir, exe_dir / "_internal"])
                except Exception:
                    pass
                model_exists = False
                if raw_model:
                    try:
                        if Path(raw_model).is_absolute():
                            model_exists = Path(raw_model).is_file()
                        else:
                            for root in roots:
                                try:
                                    if (root / raw_model).is_file():
                                        model_exists = True
                                        break
                                except Exception:
                                    continue
                    except Exception:
                        model_exists = False
                if not model_exists:
                    # Сначала ищем актуальную модель во встроенной сборке
                    gguf_roots = []
                    if bundle is not None:
                        gguf_roots.extend([
                            bundle / "models" / "llm",
                            bundle / "_internal" / "models" / "llm",
                        ])
                    gguf_roots.extend([home / "models" / "llm", Path.cwd() / "models" / "llm"])
                    try:
                        if getattr(sys, "frozen", False):
                            exe_dir = Path(sys.executable).resolve().parent
                            gguf_roots.extend([
                                exe_dir / "models" / "llm",
                                exe_dir / "_internal" / "models" / "llm",
                            ])
                    except Exception:
                        pass
                    found_model = None
                    for root in gguf_roots:
                        try:
                            files = sorted(root.glob("*.gguf"))
                            if files:
                                found_model = files[0]
                                break
                        except Exception:
                            continue
                    if found_model is not None:
                        llama_cfg["model_path"] = f"models/llm/{found_model.name}"
                        changed = True
            except Exception:
                pass
            if changed:
                cfg_path.write_text(_json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    if verbose:
        print(f"📁 Рабочий каталог JARVIS: {home}")
    try:
        os.chdir(home)
    except Exception:
        pass
    return home


def log_stage(message: str) -> None:
    """Записать этап запуска в logs/startup.log (пользовательский каталог и рядом с exe)."""
    import time
    dirs = [app_home() / "logs"]
    try:
        import sys as _sys
        if getattr(_sys, "frozen", False):
            dirs.append(Path(_sys.executable).resolve().parent / "logs")
    except Exception:
        pass
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    for d in dirs:
        try:
            d.mkdir(parents=True, exist_ok=True)
            with open(d / "startup.log", "a", encoding="utf-8") as f:
                f.write(f"[{stamp}] {message}\n")
        except Exception:
            pass
