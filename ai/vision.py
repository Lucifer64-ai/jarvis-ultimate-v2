"""
JARVIS Vision Module
Анализ скриншотов и изображений через мультимодальную модель (OpenAI-совместимый API).
"""

import base64
import io
import json
from typing import Optional, Dict, Any

from PIL import Image, ImageGrab

try:
    import requests
except ImportError:
    requests = None


class VisionModule:
    """Модуль компьютерного зрения для JARVIS (GPT-4o / vision-capable модели)."""

    def __init__(self, api_key: str = "", model: Optional[str] = None):
        self.api_key = api_key or ""
        self.base_url = "https://api.openai.com/v1"
        self.model = model or "gpt-4o-mini"
        self.api_url = f"{self.base_url}/chat/completions"

    def capture_screen(self, region: Optional[tuple] = None) -> Image.Image:
        """Захват скриншота экрана."""
        if region:
            return ImageGrab.grab(bbox=region)
        return ImageGrab.grab()

    def encode_image(self, image: Image.Image) -> str:
        """Кодирование изображения в base64."""
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

    def analyze_screen(self, question: str, image: Optional[Image.Image] = None) -> str:
        """Анализ скриншота с вопросом. Возвращает текст ответа или описание ошибки."""
        if not self.api_key:
            return "OpenAI API ключ не установлен. Добавьте OPENAI_API_KEY в .env файл"
        if requests is None:
            return "Библиотека requests не установлена"
        try:
            if image is None:
                image = self.capture_screen()

            base64_image = self.encode_image(image)

            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            }

            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": question},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{base64_image}"},
                            },
                        ],
                    }
                ],
                "max_tokens": 500,
            }

            response = requests.post(self.api_url, headers=headers, json=payload, timeout=60)
            data = response.json()
            if "choices" not in data:
                error = data.get("error", {})
                return f"Ошибка Vision API: {error.get('message', 'неизвестная ошибка')}"
            return data["choices"][0]["message"]["content"]
        except Exception as e:
            return f"Ошибка Vision API: {e}"

    def describe_screen(self) -> str:
        """Описание текущего состояния экрана."""
        return self.analyze_screen("Опиши подробно, что ты видишь на этом экране.")

    def find_element(self, element_description: str) -> Dict[str, Any]:
        """Поиск элемента на экране (координаты в пикселях экрана)."""
        question = (
            f"Найди на экране элемент: {element_description}. "
            "Верни только JSON: {\"found\": true/false, \"x\": 0, \"y\": 0, "
            "\"width\": 0, \"height\": 0, \"confidence\": 0.0}"
        )

        response = self.analyze_screen(question)

        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(response[start:end])
        except Exception:
            pass

        return {"found": False, "confidence": 0}

    def read_text(self, region: Optional[tuple] = None) -> str:
        """Чтение текста с экрана (OCR через Vision)."""
        image = self.capture_screen(region) if region else self.capture_screen()
        return self.analyze_screen("Прочитай весь текст на этом изображении.", image)
