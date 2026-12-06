"""
Синтез речи JARVIS
"""

from typing import Optional

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None


class VoiceSpeaker:
    """Синтез речи."""

    def __init__(self, brain):
        self.brain = brain
        self.engine = None
        self._init_error = None

        if pyttsx3 is None:
            self._init_error = "pyttsx3 не установлен. Установите: pip install pyttsx3"
            return

        try:
            self.engine = pyttsx3.init()

            # Настройка голоса
            voice_config = brain.config.get("voice", {})
            self.engine.setProperty('rate', voice_config.get("rate", 180))
            self.engine.setProperty('volume', voice_config.get("volume", 1.0))

            # Выбор русского голоса
            voices = self.engine.getProperty('voices')
            for voice in voices:
                if 'russian' in voice.name.lower() or 'ru' in voice.id.lower():
                    self.engine.setProperty('voice', voice.id)
                    break
        except Exception as e:
            self._init_error = f"Ошибка инициализации pyttsx3: {e}"
            self.engine = None

    def speak(self, text: str):
        """Произнести текст."""
        if self._init_error:
            self.brain.logger.error(f"Синтез речи недоступен: {self._init_error}")
            return
        
        try:
            self.brain.logger.info(f"Говорю: {text}")
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception as e:
            self.brain.logger.error(f"Ошибка синтеза речи: {e}")

    def set_rate(self, rate: int):
        """Установить скорость речи."""
        if self.engine:
            self.engine.setProperty('rate', rate)

    def set_volume(self, volume: float):
        """Установить громкость."""
        if self.engine:
            self.engine.setProperty('volume', volume)

    def is_available(self) -> bool:
        """Проверить доступность синтеза речи."""
        return self.engine is not None and self._init_error is None
