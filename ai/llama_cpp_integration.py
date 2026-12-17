"""
JARVIS llama.cpp Integration
Локальная LLM через llama-cpp-python (GGUF модели, полностью оффлайн).
"""

import os
from pathlib import Path
from typing import Dict, List, Optional


class LlamaCppIntegration:
    """Локальная LLM на базе llama-cpp-python (GGUF)."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        ai_config = brain.config.get("ai", {})
        llama_config = ai_config.get("llama_cpp", {})
        self.model_path = llama_config.get("model_path", "")
        self.n_ctx = llama_config.get("n_ctx", 4096)
        self.n_threads = llama_config.get("n_threads", None)
        self.n_gpu_layers = llama_config.get("n_gpu_layers", 0)
        self.temperature = llama_config.get("temperature", 0.7)
        self.max_tokens = llama_config.get("max_tokens", 512)

        self.llama_installed = False
        self.is_available = False
        self.model = None
        self.model_name = None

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
                "llama-cpp-python не установлен. pip install llama-cpp-python"
            )
            return

        if self.model_path and Path(self.model_path).exists():
            self._load_model(self.model_path)

    def _load_model(self, model_path: str) -> bool:
        try:
            from llama_cpp import Llama
            self.model = Llama(
                model_path=model_path,
                n_ctx=self.n_ctx,
                n_gpu_layers=self.n_gpu_layers,
                n_threads=self.n_threads,
                verbose=False,
            )
            self.model_name = Path(model_path).name
            self.is_available = True
            self.logger.info(f"llama.cpp модель загружена: {self.model_name}")
            return True
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модели: {e}")
            return False

    def set_model(self, model_path: str) -> Dict:
        p = Path(model_path)
        if not p.exists():
            return {"status": "error", "message": f"Файл не найден: {model_path}"}
        if self._load_model(str(p)):
            return {"status": "ok", "message": f"Модель: {self.model_name}", "model": self.model_name}
        return {"status": "error", "message": f"Не удалось загрузить: {model_path}"}

    def is_ready(self) -> bool:
        return self.is_available and self.model is not None

    def chat(self, message: str, context: str = "") -> Dict:
        if not self.is_ready():
            return {
                "status": "error",
                "message": "Модель llama.cpp не загружена. Укажите model_path в конфиге.",
            }
        try:
            self.conversation_history.append({"role": "user", "content": message})
            if len(self.conversation_history) > self.max_history:
                self.conversation_history = self.conversation_history[-self.max_history:]

            prompt = self._build_prompt(message, context)
            response = self.model(
                prompt,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stop=["ПОЛЬЗОВАТЕЛЬ:", "JARVIS:", "\n\n"],
                echo=False,
            )
            assistant_message = response.get("choices", [{}])[0].get("text", "").strip()
            self.conversation_history.append({"role": "assistant", "content": assistant_message})
            return {
                "status": "ok",
                "message": assistant_message,
                "model": self.model_name,
                "source": "local",
            }
        except Exception as e:
            self.logger.error(f"Ошибка llama.cpp: {e}")
            return {"status": "error", "message": str(e)}

    def _build_prompt(self, message: str, context: str = "") -> str:
        system_prompt = "Ты - JARVIS, продвинутый ИИ-ассистент. Отвечай на русском, вежливо и по существу."
        history = "\n".join(
            f"{m['role'].upper()}: {m['content']}"
            for m in self.conversation_history[-10:]
        )
        return f"""{system_prompt}

ИСТОРИЯ:
{history}

КОНТЕКСТ: {context if context else "Общий"}

ПОЛЬЗОВАТЕЛЬ: {message}
JARVIS:"""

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
        }


def create_llama_cpp_module(brain):
    return LlamaCppIntegration(brain)
