"""Сбор диагностического архива JARVIS (логи, версия, состояние — без секретов)."""

import json
import os
import platform
import sys
import time
import zipfile
from pathlib import Path
from typing import Optional


def _redact(obj):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            low = str(k).lower()
            if any(s in low for s in ("key", "token", "secret", "password", "passwd")):
                out[k] = "***" if v else ""
            else:
                out[k] = _redact(v)
        return out
    if isinstance(obj, list):
        return [_redact(v) for v in obj]
    return obj


def create_diagnostics_zip(brain=None) -> dict:
    """Создать zip с логами и состоянием приложения. Возвращает {'status','path'}."""
    try:
        from core.paths import app_home
        home = app_home()
    except Exception:
        home = Path.cwd()
    out_dir = home / "diagnostics"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    zip_path = out_dir / f"jarvis_diag_{stamp}.zip"
    try:
        from core import __version__ as version
    except Exception:
        version = "unknown"

    info = {
        "version": version,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "platform": platform.platform(),
        "python": sys.version,
        "frozen": bool(getattr(sys, "frozen", False)),
        "executable": sys.executable,
        "cwd": os.getcwd(),
        "app_home": str(home),
    }
    if brain is not None:
        try:
            cfg = getattr(brain, "config", None)
            if cfg is not None:
                info["config_file"] = str(cfg.config_file)
                info["config"] = _redact(cfg.config)
        except Exception:
            pass
        try:
            from core import updater
            info["updater"] = updater.update_summary()
        except Exception:
            pass
        try:
            from core.tunnel import get_tunnel_manager
            info["tunnel"] = get_tunnel_manager(brain).state()
        except Exception:
            pass
        try:
            vr = getattr(brain, "voice_recognizer", None)
            if vr is not None and hasattr(vr, "list_microphones"):
                info["microphones"] = [{"index": i, "name": n} for i, n in vr.list_microphones()]
            lr = getattr(brain, "llm_router", None)
            lc = getattr(lr, "llama_cpp", None) if lr else None
            if lc is not None:
                mp = Path(getattr(lc, "model_path", "") or "")
                info["llm_model"] = {
                    "path": str(mp),
                    "exists": mp.is_file(),
                    "size_mb": round(mp.stat().st_size / (1024 * 1024), 1) if mp.is_file() else 0,
                    "installed": bool(getattr(lc, "llama_installed", False)),
                }
        except Exception:
            pass
        try:
            from ai import hardware_profile as hp
            info["hardware"] = {
                "vram": hp.detect_vram_gb(),
                "ram_gb": hp.detect_ram_gb(),
            }
        except Exception:
            pass

    env_names = []
    try:
        env_file = home / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if s and not s.startswith("#") and "=" in s:
                    env_names.append(s.split("=", 1)[0].strip())
    except Exception:
        pass
    info["env_keys_present"] = sorted(set(env_names))

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("system_info.json", json.dumps(info, ensure_ascii=False, indent=2))
        for log_name in ("jarvis.log", "crash.log", "startup.log", "faulthandler.log", "crash.txt"):
            p = home / "logs" / log_name
            if p.is_file():
                try:
                    # ограничиваем размер каждого лога 5 МБ
                    data = p.read_bytes()
                    zf.writestr(f"logs/{log_name}", data[-5 * 1024 * 1024:])
                except Exception:
                    pass
        try:
            cfg = getattr(brain, "config", None) if brain is not None else None
            if cfg is not None and Path(cfg.config_file).is_file():
                safe_cfg = _redact(cfg.config)
                zf.writestr("config.redacted.json", json.dumps(safe_cfg, ensure_ascii=False, indent=2))
        except Exception:
            pass
    return {"status": "ok", "path": str(zip_path), "message": f"Диагностика сохранена: {zip_path}"}
