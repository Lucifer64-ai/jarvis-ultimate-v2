"""
JARVIS ChatGPT Integration
Advanced conversational AI with context management
"""

import os
import json
from typing import Dict, List, Optional
from datetime import datetime


class ChatGPTIntegration:
    """Интеграция с ChatGPT для сложных диалогов (OpenAI SDK v1)."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        # API ключ (обновляется из .env/настроек через refresh_config)
        self.api_key = ""
        self.base_url = ""
        self.client = None

        # Контекст разговора
        self.conversation_history: List[Dict] = []
        self.max_history = 20  # Максимум сообщений в истории

        # Настройки по умолчанию
        self.model = "gpt-4o-mini"
        self.temperature = 0.7
        self.max_tokens = 500

        # Системный промпт
        try:
            from ai.jarvis_persona import build_system_prompt
            self.system_prompt = build_system_prompt()
        except Exception:
            self.system_prompt = (
                "Ты — J.A.R.V.I.S. Обращайся «Сэр», отвечай кратко, спокойно, "
                "по-британски сдержанно. Ты именно Джарвис, а не Тони Старк."
            )

        self.refresh_config()

    def _resolve_api_key(self) -> str:
        """Текущий ключ OpenAI: .env/окружение -> config.json."""
        env_val = None
        try:
            env_val = self.brain.config.get_env("OPENAI_API_KEY")
        except Exception:
            env_val = None
        if env_val is None:
            env_val = os.getenv("OPENAI_API_KEY")
        key = str(env_val or "").strip()
        if not key:
            try:
                key = str(self.brain.config.get("ai.api_key", "") or "").strip()
            except Exception:
                key = ""
        if key in ("your_api_key_here", "your_openai_api_key_here"):
            return ""
        return key

    def _resolve_base_url(self) -> str:
        base_url = ""
        try:
            base_url = str(self.brain.config.get_env("OPENAI_BASE_URL") or "").strip()
        except Exception:
            base_url = ""
        if not base_url:
            base_url = str(os.getenv("OPENAI_BASE_URL") or "").strip()
        return base_url.rstrip("/")

    def _create_client(self, api_key: str, base_url: str = ""):
        if not api_key:
            return None
        try:
            from openai import OpenAI
            kwargs = {"api_key": api_key}
            if base_url:
                kwargs["base_url"] = base_url
            return OpenAI(**kwargs)
        except ImportError:
            self.logger.error("OpenAI библиотека не установлена")
            return None
        except Exception as e:
            self.logger.error(f"Ошибка инициализации ChatGPT: {e}")
            return None

    def refresh_config(self) -> Dict:
        """Подтянуть ключ, модель, Base URL и промты из текущих настроек."""
        key = self._resolve_api_key()
        key_changed = key != getattr(self, "api_key", "")
        base_url = self._resolve_base_url()
        base_changed = base_url != getattr(self, "base_url", "")

        try:
            cfg = self.brain.config
        except Exception:
            cfg = None

        model = ""
        ai_config = {}
        if cfg is not None:
            try:
                ai_config = cfg.get("ai", {}) or {}
            except Exception:
                ai_config = {}
            try:
                model = str((ai_config or {}).get("model", "") or "").strip()
            except Exception:
                model = ""
            if not model:
                try:
                    model = str(cfg.openai_model or "").strip()
                except Exception:
                    model = ""
            try:
                self.max_tokens = int(cfg.openai_max_tokens)
            except Exception:
                pass
            try:
                self.temperature = float(cfg.openai_temperature)
            except Exception:
                pass
        self.model = model or self.model or "gpt-4o-mini"

        try:
            voice_prompt = cfg.get("voice.prompt", "") if cfg is not None else ""
            from ai.jarvis_persona import build_configured_system_prompt
            self.system_prompt = build_configured_system_prompt(ai_config, voice_prompt)
        except Exception:
            pass

        self.api_key = key
        self.base_url = base_url
        if key_changed or base_changed or (key and self.client is None):
            self.client = self._create_client(key, base_url)
        if not key:
            self.client = None
        return {
            "status": "ok",
            "configured": bool(self.api_key and self.client is not None),
            "model": self.model,
            "base_url": self.base_url,
        }

    def chat(self, message: str, context: str = "") -> Dict:
        """Отправить сообщение и получить ответ."""
        self.refresh_config()
        if not self.api_key:
            return {
                "status": "error",
                "message": "ChatGPT не настроен. Укажите API-ключ OpenAI в настройках (ИИ-модуль)."
            }
        if not self.client:
            return {
                "status": "error",
                "message": "OpenAI клиент недоступен (проверьте установку пакета openai)"
            }

        # Добавляем сообщение в историю
        self.conversation_history.append({
            "role": "user",
            "content": message,
            "timestamp": datetime.now().isoformat()
        })

        # Ограничиваем историю
        if len(self.conversation_history) > self.max_history:
            self.conversation_history = self.conversation_history[-self.max_history:]

        # Формируем сообщения для API
        messages = [{"role": "system", "content": self.system_prompt}]

        # Добавляем контекст если есть
        if context:
            messages.append({
                "role": "system",
                "content": f"Дополнительный контекст: {context}"
            })

        # Добавляем историю
        for msg in self.conversation_history:
            messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )

            # Извлекаем ответ
            assistant_message = response.choices[0].message.content or ""

            # Добавляем ответ в историю
            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_message,
                "timestamp": datetime.now().isoformat()
            })

            self.logger.info(f"ChatGPT ответ: {assistant_message[:100]}...")

            usage = getattr(response, "usage", None)
            return {
                "status": "ok",
                "message": assistant_message,
                "model": self.model,
                "tokens_used": getattr(usage, "total_tokens", 0) if usage is not None else 0
            }

        except Exception as e:
            # Убираем неотправленное сообщение пользователя из истории
            try:
                if (self.conversation_history
                        and isinstance(self.conversation_history[-1], dict)
                        and self.conversation_history[-1].get("role") == "user"):
                    self.conversation_history.pop()
            except Exception:
                pass
            self.logger.error(f"Ошибка ChatGPT: {e}")
            text = str(e)
            status_code = getattr(e, "status_code", None)
            if status_code == 403 or "403" in text or "permission" in text.lower():
                extra = ""
                if "generativelanguage" in (self.base_url or "") or "gemini" in (self.model or "").lower():
                    extra = (
                        " Для Gemini это обычно неверный ключ/модель, отключённый Generative Language API "
                        "или запрет региона (Gemini API не работает из РФ без VPN/прокси)."
                    )
                return {
                    "status": "error",
                    "message": (
                        "Ошибка 403 (доступ запрещён)." + extra +
                        " Можно переключиться на локальную модель: скажите «переключись на локальную»."
                    ),
                }
            if status_code == 401 or "401" in text:
                return {
                    "status": "error",
                    "message": "Ошибка 401: неверный API-ключ. Проверьте ключ в настройках ИИ-модуля.",
                }
            return {
                "status": "error",
                "message": f"Ошибка обращения к ChatGPT: {text}"
            }

    def clear_history(self) -> Dict:
        """Очистить историю разговора."""
        self.conversation_history = []
        self.logger.info("История ChatGPT очищена")
        return {"status": "ok", "message": "История очищена"}

    def get_history(self) -> Dict:
        """Получить историю разговора."""
        return {
            "status": "ok",
            "history": self.conversation_history,
            "count": len(self.conversation_history)
        }

    def set_model(self, model: str) -> Dict:
        """Установить модель ChatGPT (любая непустая модель OpenAI)."""
        model = str(model or "").strip()
        if not model:
            return {"status": "error", "message": "Пустое имя модели"}

        self.model = model
        self.logger.info(f"Модель ChatGPT изменена на {model}")
        return {"status": "ok", "message": f"Модель изменена на {model}"}

    def set_system_prompt(self, prompt: str) -> Dict:
        """Установить системный промпт."""
        self.system_prompt = prompt
        self.logger.info("Системный промпт обновлен")
        return {"status": "ok", "message": "Системный промпт обновлен"}

    def analyze_intent(self, text: str) -> Dict:
        """Анализ намерения пользователя с помощью ChatGPT."""
        prompt = f"""Проанализируй следующее сообщение и определи намерение пользователя.
Верни JSON с полями:
- intent: категория намерения (question, command, chat, help, other)
- confidence: уверенность 0-1
- entities: извлеченные сущности (список)
- suggested_action: предполагаемое действие

Сообщение: {text}

Ответь только JSON:"""

        result = self.chat(prompt, context="Анализ намерения")

        if result["status"] == "ok":
            try:
                # Пытаемся распарсить JSON из ответа
                import re
                json_match = re.search(r'\{.*\}', result["message"], re.DOTALL)
                if json_match:
                    intent_data = json.loads(json_match.group())
                    return {
                        "status": "ok",
                        "intent": intent_data
                    }
            except Exception as e:
                self.logger.error(f"Ошибка парсинга intent: {e}")

        return {
            "status": "error",
            "message": "Не удалось проанализировать намерение"
        }

    def summarize_conversation(self) -> Dict:
        """Создать резюме текущего разговора."""
        if not self.conversation_history:
            return {
                "status": "ok",
                "summary": "Разговор пуст"
            }

        # Формируем текст разговора
        conversation_text = "\n".join([
            f"{msg['role'].upper()}: {msg['content']}"
            for msg in self.conversation_history[-10:]  # Последние 10 сообщений
        ])

        prompt = f"""Создай краткое резюме следующего разговора (2-3 предложения):

{conversation_text}

Резюме:"""

        result = self.chat(prompt, context="Создание резюме")

        if result["status"] == "ok":
            return {
                "status": "ok",
                "summary": result["message"]
            }

        return result

    def generate_response_options(self, question: str, count: int = 3) -> Dict:
        """Генерация нескольких вариантов ответа на вопрос."""
        prompt = f"""Предложи {count} разных варианта ответа на следующий вопрос.
Верни JSON массив с вариантами ответов.

Вопрос: {question}

Ответы (JSON массив):"""

        result = self.chat(prompt, context="Генерация вариантов")

        if result["status"] == "ok":
            try:
                import re
                json_match = re.search(r'\[.*\]', result["message"], re.DOTALL)
                if json_match:
                    options = json.loads(json_match.group())
                    return {
                        "status": "ok",
                        "options": options,
                        "count": len(options)
                    }
            except Exception as e:
                self.logger.error(f"Ошибка парсинга options: {e}")

        return {
            "status": "error",
            "message": "Не удалось сгенерировать варианты"
        }

    def translate(self, text: str, target_lang: str = "English") -> Dict:
        """Перевод текста с помощью ChatGPT."""
        prompt = f"""Переведи следующий текст на {target_lang}.
Верни только перевод, без дополнительных комментариев.

Текст: {text}

Перевод:"""

        result = self.chat(prompt, context="Перевод")

        if result["status"] == "ok":
            return {
                "status": "ok",
                "translation": result["message"],
                "target_language": target_lang
            }

        return result

    def get_status(self) -> Dict:
        """Получить статус интеграции."""
        self.refresh_config()
        return {
            "status": "ok",
            "configured": bool(self.api_key and self.client is not None),
            "model": self.model,
            "history_count": len(self.conversation_history),
            "max_history": self.max_history
        }


def create_chatgpt_module(brain):
    """Фабричная функция для создания модуля ChatGPT."""
    return ChatGPTIntegration(brain)
