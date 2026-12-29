"""
Синтез речи JARVIS
Бэкенды: Piper TTS (оффлайн, первичный) + pyttsx3 (fallback).
"""

import queue
import threading
from typing import Optional

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

from voice.piper_tts import PiperTTS, create_piper_tts


class VoiceSpeaker:
    """Синтез речи с автоматическим выбором бэкенда."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        tts_config = brain.config.get("tts", {})
        self.primary_engine = tts_config.get("primary_engine", "piper")
        self.fallback_engine = tts_config.get("fallback_engine", "pyttsx3")

        self.engine = None
        self.engine_name = None
        self._init_error = None

        self._init_engines(brain)

        # Очередь фраз: синтез/воспроизведение не блокируют GUI и команды
        self._queue: "queue.Queue[Optional[str]]" = queue.Queue(maxsize=16)
        self._busy = False
        self._worker = threading.Thread(target=self._speak_worker, daemon=True)
        self._worker.start()

    def is_busy(self) -> bool:
        """True, пока JARVIS говорит или в очереди есть фразы."""
        try:
            return bool(self._busy or (not self._queue.empty()))
        except Exception:
            return False

    def _speak_worker(self):
        import time as _time
        while True:
            text = self._queue.get()
            if text is None:
                break
            self._busy = True
            try:
                self._speak_now(text)
            except Exception as e:
                self.brain.logger.error(f"Ошибка синтеза речи: {e}")
            finally:
                self._busy = False
                try:
                    # Небольшая пауза после речи, чтобы микрофон не ловил хвост эха
                    self.brain._speaking_until = max(
                        getattr(self.brain, "_speaking_until", 0.0), _time.time() + 1.2
                    )
                except Exception:
                    pass

    def _init_engines(self, brain):
        # Primary: Piper TTS
        if self.primary_engine == "piper":
            try:
                self.engine = create_piper_tts(brain)
                self.engine_name = "piper"
                if self.engine.is_available():
                    self.logger.info("Piper TTS инициализирован (основной)")
                    return
                else:
                    self.logger.warning("Piper TTS не готов, пробуем fallback")
            except Exception as e:
                self.logger.warning(f"Piper TTS не удался: {e}")

        # Fallback: pyttsx3
        if self.fallback_engine == "pyttsx3" and pyttsx3 is not None:
            try:
                engine = pyttsx3.init()
                voice_config = brain.config.get("voice", {})
                engine.setProperty('rate', voice_config.get("rate", 180))
                engine.setProperty('volume', voice_config.get("volume", 1.0))
                voices = engine.getProperty('voices')
                for voice in voices:
                    if 'russian' in voice.name.lower() or 'ru' in voice.id.lower():
                        engine.setProperty('voice', voice.id)
                        break
                self.engine = _Pyttsx3Wrapper(engine)
                self.engine_name = "pyttsx3"
                self.logger.info("pyttsx3 инициализирован (fallback)")
                return
            except Exception as e:
                self.logger.warning(f"pyttsx3 не удался: {e}")

        self._init_error = "Ни один бэкенд синтеза речи не доступен"
        self.logger.error(self._init_error)

    def speak(self, text: str):
        """Поставить фразу в очередь (не блокирует вызывающий поток)."""
        if self._init_error or self.engine is None:
            self.brain.logger.error(f"Синтез речи недоступен: {self._init_error or 'без бэкенда'}")
            return
        try:
            if not text or not str(text).strip():
                return
            self._queue.put_nowait(str(text))
        except queue.Full:
            self.brain.logger.debug("Очередь озвучки переполнена — фраза пропущена")

    def _speak_now(self, text: str):
        if self._init_error or self.engine is None:
            return
        try:
            self.brain.logger.info(f"Говорю ({self.engine_name}): {text}")
            self.engine.speak(text)
        except Exception as e:
            self.brain.logger.error(f"Ошибка синтеза ({self.engine_name}): {e}")
            self._try_fallback(text)

    def _try_fallback(self, text: str):
        if self.engine_name == "piper" and self.fallback_engine == "pyttsx3" and pyttsx3 is not None:
            try:
                engine = pyttsx3.init()
                wrapper = _Pyttsx3Wrapper(engine)
                wrapper.speak(text)
                self.engine = wrapper
                self.engine_name = "pyttsx3"
                self.logger.info("Переключились на pyttsx3")
            except Exception as e:
                self.brain.logger.error(f"Fallback pyttsx3 не сработал: {e}")
        elif self.engine_name == "pyttsx3" and self.primary_engine == "piper":
            try:
                engine = create_piper_tts(self.brain)
                if engine.is_available():
                    engine.speak(text)
                    self.engine = engine
                    self.engine_name = "piper"
                    self.logger.info("Переключились на Piper TTS")
            except Exception as e:
                self.brain.logger.error(f"Fallback Piper не сработал: {e}")

    def is_available(self) -> bool:
        return self.engine is not None and self._init_error is None

    def get_engine_name(self) -> Optional[str]:
        return self.engine_name


class _Pyttsx3Wrapper:
    def __init__(self, engine):
        self.engine = engine

    def speak(self, text: str):
        self.engine.say(text)
        self.engine.runAndWait()


def create_voice_speaker(brain):
    return VoiceSpeaker(brain)
