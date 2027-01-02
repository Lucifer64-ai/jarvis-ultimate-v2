"""
JARVIS llama.cpp Integration
Локальная LLM через llama-cpp-python (GGUF модели, полностью оффлайн).
Не требует API ключей и интернета.
"""

import os
from pathlib import Path
from typing import Dict, List, Optional

from ai.jarvis_persona import build_system_prompt, build_configured_system_prompt, few_shot_messages

JARVIS_SYSTEM_PROMPT = build_system_prompt()


class LlamaCppIntegration:
    """Локальная LLM на базе llama-cpp-python (GGUF), оффлайн."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        ai_config = brain.config.get("ai", {}) or {}
        llama_config = ai_config.get("llama_cpp", {}) or {}
        try:
            voice_prompt = brain.config.get("voice.prompt", "")
        except Exception:
            voice_prompt = ""
        self.system_prompt = build_configured_system_prompt(ai_config, voice_prompt)
        self._custom_prompt = bool(str(ai_config.get("system_prompt", "") or "").strip())
        self.model_path = llama_config.get("model_path", "") or ""
        self.model_dir = Path(llama_config.get("model_dir") or "models/llm")
        self.max_ram_gb = llama_config.get("max_ram_gb")
        self.cpu_only = bool(llama_config.get("cpu_only", False))
        self.lazy_load = bool(llama_config.get("lazy_load", True))
        self.n_ctx = int(llama_config.get("n_ctx", 4096))
        self._n_threads_cfg = llama_config.get("n_threads", None)
        self._n_gpu_layers_cfg = llama_config.get("n_gpu_layers", 0)
        self.n_threads = self._n_threads_cfg
        self.n_gpu_layers = 0
        self.temperature = float(llama_config.get("temperature", 0.7))
        self.max_tokens = int(llama_config.get("max_tokens", 512))

        self.llama_installed = False
        self.is_available = False
        self.model = None
        self.model_name = None
        self.last_tokens_per_sec = None
        self.last_load_seconds = None
        self.last_error = None

        self.conversation_history: List[Dict] = []
        self.max_history = 20

        self._init()

    def _init(self):
        try:
            from llama_cpp import Llama  # noqa: F401
            self.llama_installed = True
            self.logger.info("llama-cpp-python найден")
        except ImportError:
            self.llama_installed = False
            self.logger.warning(
                "llama-cpp-python не установлен. Установите: pip install llama-cpp-python"
            )
            return

        path = self._resolve_model()
        if path:
            self.model_path = str(path)
            if self.lazy_load:
                # Не держим модель в RAM постоянно — грузим при первом запросе
                self.logger.info(
                    "Локальная LLM: %s (ленивая загрузка — при первом запросе)",
                    Path(self.model_path).name,
                )
            else:
                self._load_model(self.model_path)
        else:
            self.logger.info(
                "Локальная LLM: GGUF модель не найдена в %s (python scripts/setup_models.py)",
                self.model_dir,
            )

    def _search_roots(self) -> List[Path]:
        """Где искать модель: cwd, каталог exe, _internal и встроенные данные (_MEIPASS)."""
        roots = [Path.cwd(), self.model_dir]
        try:
            import sys
            if getattr(sys, "frozen", False):
                exe_dir = Path(sys.executable).resolve().parent
                roots.insert(1, exe_dir)
                internal = exe_dir / "_internal"
                if internal.is_dir():
                    roots.insert(2, internal)
                meipass = getattr(sys, "_MEIPASS", None)
                if meipass:
                    roots.insert(3, Path(meipass))
        except Exception:
            pass
        out = []
        seen = set()
        for root in roots:
            try:
                key = str(root.resolve())
            except Exception:
                key = str(root)
            if key not in seen:
                seen.add(key)
                out.append(root)
        return out

    def _resolve_model(self) -> Optional[Path]:
        candidates = []
        if self.model_path:
            p = Path(self.model_path)
            candidates.append(p)
            # относительный путь из config.json ищем и в корнях поиска
            if not p.is_absolute():
                for root in self._search_roots():
                    candidates.append(root / p)
        for c in candidates:
            try:
                if c.is_file():
                    return c
            except Exception:
                pass
        configured = str(self.model_path or "")
        for root in self._search_roots():
            try:
                files = sorted((root / "models" / "llm").glob("*.gguf"))
                if files:
                    if configured and Path(configured).name != files[0].name:
                        try:
                            self.logger.info(
                                "Локальная LLM: модель из config (%s) не найдена, использую встроенную %s",
                                configured, files[0],
                            )
                        except Exception:
                            pass
                    return files[0]
                files = sorted(root.glob("*.gguf"))
                if files:
                    return files[0]
            except Exception:
                continue
        return None

    def _autotune(self, model_path: str):
        """Подобрать потоки/слои GPU/контекст под железо, если не задано вручную."""
        if getattr(self, "_gaming_saved", None):
            # Экономичный профиль активен: не перетирать его настройки
            return
        try:
            from ai import hardware_profile as hp
        except Exception:
            return
        vram = hp.detect_vram_gb().get("vram_gb") or 0.0
        cpu = hp.detect_cpu_cores()

        if self.cpu_only:
            # Видеокарта остаётся полностью свободной: 0 слоёв на GPU
            self.n_gpu_layers = 0
        elif self.n_gpu_layers in ("auto", None) or self._n_gpu_layers_cfg == "auto":
            self.n_gpu_layers = hp.estimate_layers_for_model(model_path, vram)
        else:
            try:
                self.n_gpu_layers = int(self._n_gpu_layers_cfg)
            except Exception:
                self.n_gpu_layers = 0
        if self.n_threads in (None, "", "auto") or self._n_threads_cfg in (None, "auto"):
            self.n_threads = cpu["recommended_threads"]
        else:
            try:
                self.n_threads = int(self._n_threads_cfg)
            except Exception:
                self.n_threads = cpu["recommended_threads"]

    def _announce_load_start(self, model_path: str):
        if getattr(self, "_load_announced", False):
            return
        self._load_announced = True
        try:
            name = Path(model_path).name
            brain = getattr(self, "brain", None)
            if brain is not None:
                notify = getattr(brain, "_notify_ui_status", None)
                if callable(notify):
                    notify(f"Загружаю локальную модель {name} — это может занять 10–30 секунд…")
                if not getattr(brain, "quiet_mode", False) and os.environ.get("JARVIS_SMOKE_LLM") != "1":
                    speak = getattr(brain, "speak", None)
                    if callable(speak):
                        speak("Загружаю локальную модель, Сэр. Это может занять несколько секунд.")
        except Exception:
            pass

    def _load_model(self, model_path: str) -> bool:
        import time
        try:
            from llama_cpp import Llama

            self._announce_load_start(model_path)
            self._autotune(model_path)
            self.logger.info(
                "llama.cpp: загрузка %s (n_ctx=%s, n_gpu_layers=%s, n_threads=%s)",
                Path(model_path).name, self.n_ctx, self.n_gpu_layers, self.n_threads,
            )
            t0 = time.monotonic()
            self.model = Llama(
                model_path=model_path,
                n_ctx=self.n_ctx,
                n_gpu_layers=self.n_gpu_layers,
                n_threads=self.n_threads,
                verbose=False,
            )
            self.last_load_seconds = round(time.monotonic() - t0, 2)
            self.model_name = Path(model_path).name
            self.is_available = True
            self.last_error = None
            self.logger.info(f"llama.cpp модель загружена: {self.model_name}")
            try:
                brain = getattr(self, "brain", None)
                notify = getattr(brain, "_notify_ui_status", None)
                if callable(notify):
                    notify(f"Локальная модель {self.model_name} готова.")
            except Exception:
                pass
            return True
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"Ошибка загрузки модели: {e}")
            return False

    # ---------------------------------------------------- экономичный профиль
    def enter_reduced_mode(self, cfg: Optional[Dict] = None) -> Dict:
        """Экономичный (игровой) профиль: остаёмся на связи, но грузим меньше.

        - потоки уменьшаются (`n_threads`);
        - контекст сокращается (`n_ctx`), история — короче;
        - если задана `model_path` модели поменьше — переключаемся на неё;
        - модель НЕ выгружается (если `unload_llm` не true) — Джарвис продолжает
          отвечать, просто медленнее и «легче».
        """
        cfg = cfg or {}
        if not getattr(self, "_gaming_saved", None):
            self._gaming_saved = {
                "n_threads": self.n_threads,
                "n_ctx": self.n_ctx,
                "model_path": self.model_path,
                "max_history": getattr(self, "max_history", 20),
            }
        needs_reload = False

        threads = cfg.get("n_threads")
        if threads:
            try:
                self.n_threads = int(threads)
            except Exception:
                pass

        n_ctx = cfg.get("n_ctx")
        if n_ctx:
            try:
                self.n_ctx = int(n_ctx)
            except Exception:
                pass

        small_model = cfg.get("small_model_path") or cfg.get("small_model")
        if small_model:
            small = Path(small_model)
            if not small.is_absolute():
                small = self.model_dir / small_model
            if small.exists():
                if self.model is not None and Path(self.model_path) != small:
                    needs_reload = True
                self.model_path = str(small)

        if cfg.get("short_history"):
            self.max_history = int(cfg.get("short_history"))

        # Применяем смену контекста/модели: проще перезагрузить модель
        if self.model is not None and (needs_reload or n_ctx):
            old_path = self.model_path
            self.unload()
            self._load_model(old_path)
        return {
            "status": "ok",
            "message": "Экономичный профиль LLM включён",
            "n_threads": self.n_threads,
            "n_ctx": self.n_ctx,
            "model": Path(self.model_path).name if self.model_path else None,
        }

    def exit_reduced_mode(self) -> Dict:
        """Вернуть обычный профиль LLM."""
        saved = getattr(self, "_gaming_saved", None)
        if not saved:
            return {"status": "ok", "message": "Обычный профиль LLM"}
        cur = Path(self.model_path) if self.model_path else None
        old = saved.get("model_path")
        needs_reload = cur is not None and old and Path(old) != cur
        self.n_threads = saved.get("n_threads")
        self.n_ctx = saved.get("n_ctx")
        self.model_path = old or self.model_path
        if saved.get("max_history"):
            self.max_history = saved["max_history"]
        if needs_reload and self.model is not None:
            self.unload()
            self._load_model(self.model_path)
        self._gaming_saved = None
        return {
            "status": "ok",
            "message": "Обычный профиль LLM восстановлен",
            "n_threads": self.n_threads,
            "n_ctx": self.n_ctx,
            "model": Path(self.model_path).name if self.model_path else None,
        }

    def set_model(self, model_path: str) -> Dict:
        p = Path(model_path)
        if not p.exists():
            return {"status": "error", "message": f"Файл не найден: {model_path}"}
        if self._load_model(str(p)):
            return {"status": "ok", "message": f"Модель: {self.model_name}", "model": self.model_name}
        return {"status": "error", "message": f"Не удалось загрузить: {model_path}"}

    def is_ready(self) -> bool:
        if self.is_available and self.model is not None:
            return True
        # Модель может быть ещё не загружена (lazy или после смены настроек) —
        # считаем готовой, если файл модели доступен; chat() загрузит её сам.
        if self.llama_installed and self._model_file():
            return True
        return False

    def _model_file(self) -> Optional[Path]:
        if self.model_path:
            p = Path(self.model_path)
            if p.exists():
                return p
        return self._resolve_model()

    def ensure_loaded(self) -> bool:
        """Загрузить модель по требованию (для lazy-режима)."""
        if self.model is not None and self.is_available:
            return True
        path = self._model_file()
        if not path:
            return False
        self.model_path = str(path)
        return self._load_model(self.model_path)

    def unload(self) -> Dict:
        """Выгрузить модель из RAM (освобождает память)."""
        try:
            if self.model is not None:
                # освобождаем нативную память, если API позволяет
                close = getattr(self.model, "close", None)
                if callable(close):
                    try:
                        close()
                    except Exception:
                        pass
        finally:
            self.model = None
            self.is_available = False
        return {"status": "ok", "message": "Локальная LLM выгружена из памяти"}

    def _load_prompt_from_config(self) -> None:
        """Обновить системный промпт из config.json (промт ИИ + стиль голосового модуля)."""
        try:
            ai_config = self.brain.config.get("ai", {}) or {}
            voice_prompt = self.brain.config.get("voice.prompt", "")
        except Exception:
            ai_config, voice_prompt = {}, ""
        self.system_prompt = build_configured_system_prompt(ai_config, voice_prompt)
        self._custom_prompt = bool(str((ai_config or {}).get("system_prompt", "") or "").strip())

    def apply_settings(self) -> Dict:
        """Применить настройки ИИ-модуля на лету (без перезапуска приложения)."""
        try:
            ai_config = self.brain.config.get("ai", {}) or {}
            llama_config = ai_config.get("llama_cpp", {}) or {}
        except Exception as e:
            return {"status": "error", "message": str(e)}

        old_model_path = self.model_path
        old_n_ctx = self.n_ctx
        old_cpu_only = self.cpu_only
        old_threads_cfg = getattr(self, "_n_threads_cfg", None)
        old_gpu_cfg = getattr(self, "_n_gpu_layers_cfg", None)
        old_model_dir = self.model_dir

        self._load_prompt_from_config()
        if "model_path" in llama_config:
            self.model_path = llama_config.get("model_path") or ""
        if llama_config.get("model_dir"):
            self.model_dir = Path(llama_config.get("model_dir"))
        if "cpu_only" in llama_config:
            self.cpu_only = bool(llama_config.get("cpu_only"))
        if "lazy_load" in llama_config:
            self.lazy_load = bool(llama_config.get("lazy_load"))
        try:
            self.n_ctx = int(llama_config.get("n_ctx", self.n_ctx))
        except Exception:
            pass
        try:
            self.temperature = float(llama_config.get("temperature", self.temperature))
        except Exception:
            pass
        try:
            self.max_tokens = int(llama_config.get("max_tokens", self.max_tokens))
        except Exception:
            pass

        if "n_threads" in llama_config:
            th = llama_config.get("n_threads")
            if th != old_threads_cfg or self.model is None:
                self._n_threads_cfg = th
                if th in (None, "", "auto"):
                    self.n_threads = "auto"
                else:
                    try:
                        self.n_threads = int(th)
                    except Exception:
                        self.n_threads = "auto"
        if "n_gpu_layers" in llama_config:
            g = llama_config.get("n_gpu_layers")
            if g != old_gpu_cfg or self.model is None:
                self._n_gpu_layers_cfg = g
                if g in (None, "", "auto"):
                    self.n_gpu_layers = 0
                else:
                    try:
                        self.n_gpu_layers = int(g)
                    except Exception:
                        self.n_gpu_layers = 0

        load_changed = (
            old_model_path != self.model_path
            or old_n_ctx != self.n_ctx
            or old_cpu_only != self.cpu_only
            or old_threads_cfg != getattr(self, "_n_threads_cfg", None)
            or old_gpu_cfg != getattr(self, "_n_gpu_layers_cfg", None)
            or old_model_dir != self.model_dir
        )
        reloaded = False
        if self.model is not None and load_changed:
            # Путь/n_ctx/потоки задаются при загрузке — выгружаем модель;
            # следующий запрос поднимет её уже с новыми параметрами.
            self.unload()
            reloaded = True
        return {
            "status": "ok",
            "reloaded": reloaded,
            "model_path": self.model_path,
            "n_ctx": self.n_ctx,
            "cpu_only": self.cpu_only,
        }

    def refresh_config(self) -> Dict:
        return self.apply_settings()

    def _messages(self, message: str, context: str = "") -> List[Dict]:
        system_prompt = getattr(self, "system_prompt", None) or JARVIS_SYSTEM_PROMPT
        messages: List[Dict] = [{"role": "system", "content": system_prompt}]
        # Few-shot примеры стиля общения (когда нет длинной истории и не задан свой промпт)
        if not getattr(self, "_custom_prompt", False) and len(self.conversation_history) <= 2:
            messages.extend(few_shot_messages())
        if context:
            messages.append({"role": "system", "content": f"Контекст: {context}"})
        for m in self.conversation_history[-10:]:
            if m.get("role") in ("user", "assistant"):
                messages.append({"role": m["role"], "content": m.get("content", "")})
        messages.append({"role": "user", "content": message})
        return messages

    def chat(self, message: str, context: str = "") -> Dict:
        if not self.is_ready():
            detail = f" Причина: {self.last_error}" if getattr(self, "last_error", None) else ""
            return {
                "status": "error",
                "message": "Модель llama.cpp не загружена. Укажите model_path в конфиге "
                           "или запустите: python scripts/setup_models.py." + detail,
            }
        if self.model is None and not self.ensure_loaded():
            detail = f" Причина: {self.last_error}" if getattr(self, "last_error", None) else ""
            return {"status": "error", "message": "Не удалось загрузить локальную модель." + detail}
        try:
            self.conversation_history.append({"role": "user", "content": message})
            if len(self.conversation_history) > self.max_history:
                self.conversation_history = self.conversation_history[-self.max_history:]

            assistant_message = self._generate(message, context)
            if assistant_message:
                self.conversation_history.append(
                    {"role": "assistant", "content": assistant_message}
                )
            return {
                "status": "ok",
                "message": assistant_message,
                "model": self.model_name,
                "source": "local",
            }
        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"Ошибка llama.cpp: {e}")
            return {"status": "error", "message": str(e)}

    def _generate(self, message: str, context: str = "") -> str:
        import time

        t0 = time.monotonic()
        messages = self._messages(message, context)
        text = ""
        usage = None
        # Предпочитаем chat-template модели (Qwen ChatML, Llama и т.д.)
        create_chat = getattr(self.model, "create_chat_completion", None)
        if callable(create_chat):
            try:
                response = create_chat(
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                )
                text = (response.get("choices", [{}])[0]
                        .get("message", {}).get("content", "") or "").strip()
                usage = response.get("usage")
            except Exception as e:
                self.logger.debug(f"chat template не сработал, fallback: {e}")

        if not text:
            prompt = self._build_prompt(message, context)
            response = self.model(
                prompt,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stop=["ПОЛЬЗОВАТЕЛЬ:", "JARVIS:", "USER:", "ASSISTANT:"],
                echo=False,
            )
            text = response.get("choices", [{}])[0].get("text", "").strip()
            usage = response.get("usage")

        elapsed = max(0.001, time.monotonic() - t0)
        tokens = (usage or {}).get("completion_tokens") or max(1, len(text) // 4)
        self.last_tokens_per_sec = round(tokens / elapsed, 1)
        return text

    def complete_json(self, instruction: str, max_tokens: int = 256) -> Optional[str]:
        """Генерация JSON-ответа по инструкции (для AI-агента), локально."""
        if not self.is_ready():
            return None
        if self.model is None and not self.ensure_loaded():
            return None
        try:
            messages = [
                {"role": "system", "content": "Ты — ИИ-агент J.A.R.V.I.S. Отвечай ТОЛЬКО корректным JSON без пояснений."},
                {"role": "user", "content": instruction},
            ]
            create_chat = getattr(self.model, "create_chat_completion", None)
            if callable(create_chat):
                response = create_chat(messages=messages, temperature=0.1, max_tokens=max_tokens)
                return (response.get("choices", [{}])[0]
                        .get("message", {}).get("content", "") or "").strip()
            prompt = f"{messages[0]['content']}\n\n{instruction}\nJSON:"
            response = self.model(prompt, temperature=0.1, max_tokens=max_tokens, echo=False)
            return response.get("choices", [{}])[0].get("text", "").strip()
        except Exception as e:
            self.logger.debug(f"llama.cpp JSON: {e}")
            return None

    def _build_prompt(self, message: str, context: str = "") -> str:
        system_prompt = getattr(self, "system_prompt", None) or JARVIS_SYSTEM_PROMPT
        history = "\n".join(
            f"{m['role'].upper()}: {m['content']}"
            for m in self.conversation_history[-10:]
        )
        return (
            f"{system_prompt}\n\n"
            f"ИСТОРИЯ:\n{history}\n\n"
            f"КОНТЕКСТ: {context if context else 'Общий'}\n\n"
            f"ПОЛЬЗОВАТЕЛЬ: {message}\n"
            f"JARVIS:"
        )

    def clear_history(self) -> Dict:
        self.conversation_history = []
        return {"status": "ok", "message": "История очищена"}

    def get_status(self) -> Dict:
        return {
            "status": "ok",
            "llama_cpp_installed": self.llama_installed,
            "available": self.is_available,
            "model": self.model_name,
            "model_path": self.model_path,
            "model_dir": str(self.model_dir),
            "n_ctx": self.n_ctx,
            "n_gpu_layers": self.n_gpu_layers,
            "cpu_only": self.cpu_only,
            "n_threads": self.n_threads,
            "last_tokens_per_sec": self.last_tokens_per_sec,
            "last_load_seconds": self.last_load_seconds,
        }


def create_llama_cpp_module(brain):
    return LlamaCppIntegration(brain)
