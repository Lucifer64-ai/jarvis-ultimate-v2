"""
Централизованное управление конфигурациями JARVIS
"""

import os
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv не установлен — работаем без .env
    def load_dotenv(*args, **kwargs):
        return False


def _project_root() -> Path:
    """Корень проекта (в PyInstaller — каталог exe или _MEIPASS)."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        if (exe_dir / "config.json").exists():
            return exe_dir
        return Path(getattr(sys, "_MEIPASS", exe_dir))
    return Path(__file__).resolve().parent.parent


def _resolve_config_path(config_file: str) -> Path:
    """Найти config.json: явный путь -> корень проекта -> CWD -> code/JSON.

    Для frozen-сборки: сначала конфиг рядом с exe (его можно править после
    установки и он не read-only), затем бандл _MEIPASS.
    """
    candidate = Path(config_file)
    if candidate.is_absolute():
        return candidate
    fallbacks = []
    if getattr(sys, "frozen", False):
        # В установленном приложении сначала — конфиг в рабочем каталоге (пишется),
        # затем рядом с exe, затем встроенный в _MEIPASS.
        fallbacks.append(Path.cwd() / config_file)
        exe_dir = Path(sys.executable).resolve().parent
        fallbacks.append(exe_dir / config_file)
        fallbacks.append(Path(getattr(sys, "_MEIPASS", exe_dir)) / config_file)
    root = _project_root()
    fallbacks.extend([
        root / config_file,
        candidate,
        root / "code" / "JSON" / candidate.name,
    ])
    for fallback in fallbacks:
        if fallback.exists():
            return fallback
    # Наилучший путь для новых файлов: рядом с exe в frozen-режиме
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / config_file
    return candidate


def _load_env_files(config_path: Optional[Path] = None) -> None:
    """Загрузить .env из рабочего каталога приложения, рядом с конфигом и в корне проекта.

    В установленной сборке окно настроек сохраняет ключи в
    ``%LOCALAPPDATA%\\JARVIS Ultimate\\.env``, поэтому недостаточно
    полагаться на автопоиск python-dotenv рядом с модулем/в cwd.
    """
    candidates = []
    try:
        from core.paths import app_home
        candidates.append(app_home() / ".env")
    except Exception:
        pass
    try:
        if config_path is not None:
            candidates.append(Path(config_path).resolve().parent / ".env")
    except Exception:
        pass
    try:
        candidates.append(Path.cwd() / ".env")
    except Exception:
        pass
    try:
        candidates.append(_project_root() / ".env")
    except Exception:
        pass

    seen = set()
    for candidate in candidates:
        try:
            if not candidate.is_file():
                continue
            resolved = str(candidate.resolve())
            if resolved in seen:
                continue
            seen.add(resolved)
            load_dotenv(dotenv_path=resolved, override=False)
        except Exception:
            continue


class Config:
    """Менеджер конфигурации с поддержкой .env файлов."""

    def __init__(self, config_file: str = "config.json"):
        self.config_file = _resolve_config_path(config_file)
        _load_env_files(self.config_file)
        self.config = self._load_config()

    def _load_config(self) -> dict:
        if self.config_file.exists():
            with open(self.config_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def get(self, key: str, default: Any = None) -> Any:
        value = self.config
        for part in key.split("."):
            if not isinstance(value, dict) or part not in value:
                return default
            value = value[part]
        return value

    def set(self, key: str, value: Any) -> None:
        target = self.config
        parts = key.split(".")
        for part in parts[:-1]:
            if not isinstance(target.get(part), dict):
                target[part] = {}
            target = target[part]
        target[parts[-1]] = value

    def save(self) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

    def validate(self) -> dict:
        required = {
            "OPENAI_API_KEY": "OpenAI",
        }
        missing = [
            label for key, label in required.items()
            if not self.get_env(key)
        ]
        return {
            "status": "ok" if not missing else "warning",
            "missing": missing,
            "message": "Все обязательные настройки доступны" if not missing
            else f"Не настроены интеграции: {', '.join(missing)}",
        }

    def backup(self, destination: Optional[str] = None) -> dict:
        backup_dir = Path(destination or "backups")
        backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = backup_dir / f"jarvis-config-{timestamp}.json"
        shutil.copy2(self.config_file, backup_path)
        return {"status": "ok", "path": str(backup_path)}

    def restore(self, backup_path: str) -> dict:
        source = Path(backup_path)
        if not source.is_file():
            return {"status": "error", "message": "Файл резервной копии не найден"}
        shutil.copy2(source, self.config_file)
        self.config = self._load_config()
        return {"status": "ok", "message": "Конфигурация восстановлена"}

    def get_env(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return os.getenv(key, default)

    def get_env_int(self, key: str, default: int = 0) -> int:
        value = os.getenv(key)
        if value is None:
            return default
        try:
            return int(value)
        except ValueError:
            return default

    def get_env_bool(self, key: str, default: bool = False) -> bool:
        value = os.getenv(key)
        if value is None:
            return default
        return value.lower() in ("true", "1", "yes", "on")

    @property
    def openai_api_key(self) -> Optional[str]:
        return self.get_env("OPENAI_API_KEY")

    @property
    def openai_model(self) -> str:
        return self.get_env("OPENAI_MODEL", "gpt-4")

    @property
    def openai_max_tokens(self) -> int:
        return self.get_env_int("OPENAI_MAX_TOKENS", 500)

    @property
    def openai_temperature(self) -> float:
        value = self.get_env("OPENAI_TEMPERATURE")
        if value is None:
            return 0.7
        try:
            return float(value)
        except ValueError:
            return 0.7

    @property
    def home_assistant_url(self) -> Optional[str]:
        return self.get_env("HOME_ASSISTANT_URL")

    @property
    def home_assistant_token(self) -> Optional[str]:
        return self.get_env("HOME_ASSISTANT_TOKEN")

    @property
    def mobile_api_host(self) -> str:
        return self.get_env("MOBILE_API_HOST", self.get("mobile.host", "0.0.0.0"))

    @property
    def mobile_api_port(self) -> int:
        return self.get_env_int("MOBILE_API_PORT", int(self.get("mobile.port", 8080)))

    @property
    def mobile_api_secret(self) -> Optional[str]:
        return self.get_env("MOBILE_API_SECRET", self.get("mobile.secret"))

    @property
    def websocket_port(self) -> int:
        return self.get_env_int("WEBSOCKET_PORT", 8765)

    @property
    def websocket_tls_enabled(self) -> bool:
        return self.get_env_bool("WEBSOCKET_TLS_ENABLED", False)

    @property
    def websocket_tls_cert(self) -> Optional[str]:
        return self.get_env("WEBSOCKET_TLS_CERT")

    @property
    def websocket_tls_key(self) -> Optional[str]:
        return self.get_env("WEBSOCKET_TLS_KEY")

    @property
    def log_level(self) -> str:
        return self.get_env("LOG_LEVEL", "INFO")

    @property
    def log_file(self) -> str:
        return self.get_env("LOG_FILE", "jarvis.log")

    def save_config(self):
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

    def update(self, key: str, value: Any):
        self.config[key] = value
        self.save_config()
