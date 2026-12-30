"""
Интеграция JARVIS с ChatGPT (OpenAI SDK v1).
"""

import asyncio
import json
import os
from typing import Dict, List, Optional


class ChatGPTIntegration:
    """Интеграция с OpenAI ChatGPT для умных ответов."""

    def __init__(self, brain):
        self.brain = brain

        self.api_key = ""
        self.client = None
        self.model = "gpt-4o-mini"
        self.max_tokens = 500
        self.temperature = 0.7

        self.conversation_history: List[Dict] = []
        self.system_prompt = self._build_system_prompt()
        self.refresh_config()

        if self.api_key:
            self.brain.logger.info(f"OpenAI API инициализирован (модель: {self.model})")
        else:
            self.brain.logger.warning("OpenAI API ключ не найден в переменных окружения")

    def _resolve_api_key(self) -> str:
        key = ""
        try:
            key = str(self.brain.config.openai_api_key or "").strip()
        except Exception:
            key = ""
        if not key:
            key = str(os.getenv("OPENAI_API_KEY") or "").strip()
        if not key:
            try:
                key = str(self.brain.config.get("ai.api_key", "") or "").strip()
            except Exception:
                key = ""
        if key in ("your_api_key_here", "your_openai_api_key_here"):
            return ""
        return key

    def _build_system_prompt(self) -> str:
        """Системный промпт для JARVIS (учитывает настройки ИИ и голосового модуля)."""
        try:
            from ai.jarvis_persona import build_configured_system_prompt
            try:
                ai_config = self.brain.config.get("ai", {}) or {}
                voice_prompt = self.brain.config.get("voice.prompt", "")
            except Exception:
                ai_config, voice_prompt = {}, ""
            return build_configured_system_prompt(ai_config, voice_prompt)
        except Exception:
            return (
                "Ты — J.A.R.V.I.S., персональный ИИ-ассистент в духе Джарвиса. "
                "Обращайся «Сэр», отвечай кратко, спокойно, с лёгкой иронией."
            )

    def refresh_config(self) -> Dict:
        """Обновить ключ, модель и промпт из текущей конфигурации."""
        key = self._resolve_api_key()
        key_changed = key != getattr(self, "api_key", "")
        try:
            cfg = self.brain.config
            model = str(cfg.get("ai.model", "") or "").strip() or str(cfg.openai_model or "").strip()
            self.model = model or self.model or "gpt-4o-mini"
            try:
                self.max_tokens = int(cfg.openai_max_tokens)
            except Exception:
                pass
            try:
                self.temperature = float(cfg.openai_temperature)
            except Exception:
                pass
            self.system_prompt = self._build_system_prompt()
        except Exception:
            pass
        self.api_key = key
        if key_changed or (key and self.client is None):
            self.client = self._create_client(key)
        if not key:
            self.client = None
        return {"status": "ok", "configured": bool(self.api_key and self.client)}

    def _create_client(self, api_key: str):
        if not api_key:
            return None
        try:
            from openai import OpenAI
            kwargs = {"api_key": api_key}
            try:
                base_url = str(self.brain.config.get_env("OPENAI_BASE_URL") or "").strip()
            except Exception:
                base_url = ""
            if base_url:
                kwargs["base_url"] = base_url
            return OpenAI(**kwargs)
        except ImportError:
            self.brain.logger.error("OpenAI библиотека не установлена")
            return None
        except Exception as e:
            self.brain.logger.error(f"Ошибка инициализации ChatGPT: {e}")
            return None

    def _ask_sync(self, question: str, context: Optional[Dict] = None) -> Dict:
        self.refresh_config()
        if not self.api_key:
            return {
                "status": "error",
                "message": "OpenAI API ключ не установлен. Укажите ключ в настройках (ИИ-модуль)."
            }
        if not self.client:
            return {"status": "error", "message": "OpenAI клиент недоступен (проверьте пакет openai)"}

        try:
            messages = [{"role": "system", "content": self.system_prompt}]
            if context:
                context_msg = self._format_context(context)
                if context_msg:
                    messages.append({"role": "system", "content": context_msg})
            messages.extend(self.conversation_history[-10:])
            messages.append({"role": "user", "content": question})

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )

            answer = response.choices[0].message.content or ""

            self.conversation_history.append({"role": "user", "content": question})
            self.conversation_history.append({"role": "assistant", "content": answer})
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-20:]

            usage = getattr(response, "usage", None)
            return {
                "status": "ok",
                "answer": answer,
                "tokens_used": getattr(usage, "total_tokens", 0) if usage is not None else 0
            }
        except Exception as e:
            name = type(e).__name__.lower()
            if "ratelimit" in name:
                return {"status": "error", "message": "Превышен лимит запросов OpenAI"}
            if "api" in name:
                return {"status": "error", "message": f"API ошибка: {e}"}
            return {"status": "error", "message": str(e)}

    async def ask(self, question: str, context: Dict = None) -> Dict:
        """Задать вопрос ChatGPT."""
        return await asyncio.to_thread(self._ask_sync, question, context)

    def _format_context(self, context: Dict) -> Optional[str]:
        """Форматирование контекста для промпта."""
        parts = []

        if "system_info" in context:
            info = context["system_info"]
            parts.append(f"Система: CPU {info.get('cpu', 0)}%, RAM {info.get('ram', 0)}%")

        if "current_app" in context:
            parts.append(f"Текущее приложение: {context['current_app']}")

        if "user_activity" in context:
            parts.append(f"Активность: {context['user_activity']}")

        if "time" in context:
            parts.append(f"Время: {context['time']}")

        return "\n".join(parts) if parts else None

    async def analyze_intent(self, text: str) -> Dict:
        """Анализ интента через ChatGPT."""
        prompt = f"""Проанализируй команду и определи интент:

Команда: "{text}"

Верни JSON с полями:
- intent: категория действия (system, app, file, network, info, chat, unknown)
- action: конкретное действие
- parameters: параметры (если есть)
- confidence: уверенность 0-100

Примеры:
- "выключи компьютер" -> {{"intent": "system", "action": "shutdown", "parameters": {{}}, "confidence": 95}}
- "открой youtube" -> {{"intent": "app", "action": "open_browser", "parameters": {{"url": "youtube.com"}}, "confidence": 90}}
"""

        response = await self.ask(prompt)

        if response["status"] == "ok":
            try:
                import re
                json_match = re.search(r'\{.*\}', response["answer"], re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        return {"intent": "unknown", "confidence": 0}

    async def summarize_conversation(self) -> str:
        """Суммаризация разговора."""
        if not self.conversation_history:
            return "Разговор ещё не начался."

        history_text = "\n".join([
            f"{msg['role']}: {msg['content']}"
            for msg in self.conversation_history[-10:]
        ])

        prompt = f"""Кратко суммаризируй разговор (2-3 предложения):

{history_text}"""

        response = await self.ask(prompt)
        return response.get("answer", "Не удалось суммаризировать.")

    def clear_history(self):
        """Очистка истории разговора."""
        self.conversation_history = []

    def set_system_prompt(self, prompt: str):
        """Изменение системного промпта."""
        self.system_prompt = prompt

    async def generate_code(self, description: str, language: str = "python") -> Dict:
        """Генерация кода."""
        prompt = f"""Напиши код на {language}:

{description}

Верни только код без объяснений."""

        response = await self.ask(prompt)

        if response["status"] == "ok":
            import re
            code_match = re.search(r'```.*?\n(.*?)```', response["answer"], re.DOTALL)
            if code_match:
                return {"status": "ok", "code": code_match.group(1)}
            return {"status": "ok", "code": response["answer"]}

        return response

    async def explain_code(self, code: str) -> Dict:
        """Объяснение кода."""
        prompt = f"""Объясни этот код простыми словами:

```
{code}
```"""

        return await self.ask(prompt)
