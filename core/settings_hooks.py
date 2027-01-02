"""Хуки применения настроек из окна SettingsDialog к работающим модулям.

Единая точка «подвязки»: после сохранения config.json/.env настройки должны
сразу попадать в LLM-роутер, промпты, API-ключи сервисов, Vision/Streaming TTS
и модуль умного дома без перезапуска приложения.
"""

import os
from typing import Dict


def _read_env(brain, key: str) -> str:
    """Значение ключа из окружения/.env (обновляется SettingsDialog на лету)."""
    value = os.environ.get(key)
    if value is None:
        try:
            value = brain.config.get_env(key)
        except Exception:
            value = None
    return str(value or "").strip()


def apply_runtime_settings(brain) -> Dict:
    """Синхронизировать работающие модули с текущими config.json и переменными окружения."""
    cfg = getattr(brain, "config", None)

    # 1. LLM: провайдер, модель, промпты (ИИ + голосовой модуль), параметры llama.cpp
    router = getattr(brain, "llm_router", None)
    if router is not None:
        try:
            refresh = getattr(router, "refresh_config", None)
            if callable(refresh):
                refresh()
            else:
                # Совместимость с упрощёнными/тестовыми роутерами
                provider = "local"
                try:
                    provider = str(cfg.get("ai.provider", "local") or "local").strip().lower()
                except Exception:
                    pass
                mode_map = {
                    "local": "local",
                    "openai": "openai",
                    "ollama": "ollama",
                    "auto": "auto",
                    "llama_cpp": "llama_cpp",
                }
                router.mode = mode_map.get(provider, "local")
                for name in ("openai", "ollama", "llama_cpp"):
                    mod = getattr(router, name, None)
                    if mod is None:
                        continue
                    mod_refresh = getattr(mod, "refresh_config", None)
                    if callable(mod_refresh):
                        try:
                            mod_refresh()
                        except Exception:
                            pass
        except Exception:
            pass

    # 2. Ключ OpenAI для Vision и опционального Streaming TTS
    openai_key = _read_env(brain, "OPENAI_API_KEY")
    if not openai_key:
        try:
            openai_key = str(cfg.get("ai.api_key", "") or "").strip()
        except Exception:
            openai_key = ""
    if openai_key in ("your_api_key_here", "your_openai_api_key_here"):
        openai_key = ""

    vision = getattr(brain, "vision", None)
    if vision is not None:
        try:
            vision.api_key = openai_key
            if cfg is not None:
                model = str(cfg.get("ai.vision_model", "") or "").strip()
                if model:
                    vision.model = model
        except Exception:
            pass

    streaming_tts = getattr(brain, "streaming_tts", None)
    if streaming_tts is not None:
        try:
            streaming_tts.api_key = openai_key
        except Exception:
            pass

    # 3. Ключи сервисов: погода и новости
    for attr_name, env_key in (
        ("weather_module", "OPENWEATHER_API_KEY"),
        ("news_module", "NEWS_API_KEY"),
    ):
        mod = getattr(brain, attr_name, None)
        if mod is not None:
            try:
                mod.api_key = _read_env(brain, env_key)
            except Exception:
                pass

    # 4. Умный дом: Home Assistant URL/Token из .env
    smart_home = getattr(brain, "smart_home", None)
    if smart_home is not None:
        reload_cfg = getattr(smart_home, "reload_config", None)
        if callable(reload_cfg):
            try:
                reload_cfg()
            except Exception:
                pass

    # 5. Режим ПК-сервера: применить настройки автозапуска туннеля
    server_mgr = getattr(brain, "server_manager", None)
    if (server_mgr is None
            and getattr(brain, "logger", None) is not None
            and getattr(brain, "config", None) is not None):
        try:
            from core.server_manager import get_server_manager
            server_mgr = get_server_manager(brain)
            brain.server_manager = server_mgr
        except Exception:
            server_mgr = None
    if server_mgr is not None and hasattr(server_mgr, "apply_config"):
        try:
            server_mgr.apply_config()
        except Exception:
            pass

    return {"status": "ok"}
