"""
Синтез речи JARVIS
Бэкенды: Silero TTS (нейроголос, оффлайн, первичный) + Piper TTS + pyttsx3 (fallback).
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

        tts_config = brain.config.get("tts", {}) or {}
        self.primary_engine = tts_config.get("primary_engine", "silero")
        self.fallback_engine = tts_config.get("fallback_engine", "piper")

        self.engine = None
        self.engine_name = None
        self._init_error = None

        self._init_engines(brain)

        # Очередь фраз: синтез/воспроизведение не блокируют GUI и команды.
        # Без ограничения размера, чтобы важные фразы не терялись при серии ответов.
        self._queue: "queue.Queue[Optional[str]]" = queue.Queue()
        self._busy = False
        self._worker = threading.Thread(target=self._speak_worker, daemon=True)
        self._worker.start()

    def is_busy(self) -> bool:
        """True, пока JARVIS говорит или в очереди есть фразы."""
        try:
            return bool(self._busy or (not self._queue.empty()))
        except Exception:
            return False

    def available_voices(self):
        """Список доступных голосов Piper (.onnx) в пользовательском и встроенном каталогах."""
        from pathlib import Path as _P
        import sys as _sys
        dirs = [_P("models/tts")]
        try:
            cfg_dir = (self.brain.config.get("tts", {}) or {}).get("piper", {}).get("model_dir")
            if cfg_dir:
                dirs.insert(0, _P(cfg_dir))
        except Exception:
            pass
        try:
            eng_dir = getattr(self.engine, "model_dir", None)
            if eng_dir:
                dirs.append(_P(eng_dir))
        except Exception:
            pass
        try:
            if getattr(_sys, "frozen", False):
                dirs.append(_P(_sys.executable).resolve().parent / "models" / "tts")
                if getattr(_sys, "_MEIPASS", None):
                    dirs.append(_P(_sys._MEIPASS) / "models" / "tts")
        except Exception:
            pass
        found = {}
        for d in dirs:
            try:
                for f in sorted(_P(d).glob("*.onnx")):
                    found.setdefault(f.name, f)
            except Exception:
                continue
        return [found[k] for k in sorted(found)]

    def current_voice_name(self) -> str:
        from pathlib import Path as _P
        try:
            return _P(getattr(self.engine, "model_path", "") or "").name
        except Exception:
            return ""

    def current_voice_id(self) -> str:
        try:
            if self.engine_name == "silero":
                return f"silero:{getattr(self.engine, 'speaker', 'aidar')}"
            if self.engine_name == "piper":
                from pathlib import Path as _P
                return f"piper:{_P(getattr(self.engine, 'model_path', '') or '').name}"
        except Exception:
            pass
        return ""

    def voice_options(self):
        """Все доступные голоса: [{'id': 'silero:aidar', 'label': 'Айдар (Silero, нейро)'}, ...]."""
        opts = []
        # Silero (нейроголоса) — если модель есть
        try:
            from voice.silero_tts import SileroTTS, SPEAKERS, _resolve_path
            cfg = ((self.brain.config.get("tts", {}) or {}).get("silero", {}) or {})
            raw_model = cfg.get("model_path") or "models/tts/silero/v5_6_ru.pt"
            resolved = _resolve_path(str(raw_model))
            if resolved and __import__("pathlib").Path(resolved).is_file():
                for sid, title in SPEAKERS.items():
                    opts.append({"id": f"silero:{sid}", "label": f"{title} — Silero (нейро)"})
        except Exception:
            pass
        # Piper
        labels = {
            "dmitri": "Дмитрий", "ruslan": "Руслан", "denis": "Денис",
            "irina": "Ирина", "natasha": "Наташа", "alan": "Alan (english)",
        }
        for f in self.available_voices():
            label = f.name
            low = f.name.lower()
            for k, v in labels.items():
                if k in low:
                    label = v
                    break
            opts.append({"id": f"piper:{f.name}", "label": f"{label} — Piper"})
        return opts

    def set_voice(self, name_or_path: str):
        """Переключить голос (silero:<speaker> или piper:<file>) и сохранить в config.json."""
        from pathlib import Path as _P
        try:
            val = str(name_or_path or "").strip()
            if val.startswith("silero:"):
                spk = val.split(":", 1)[1].strip() or "aidar"
                if self.engine_name == "silero" and getattr(self.engine, "speaker", None) == spk:
                    self.primary_engine = "silero"
                    self._init_error = None
                    try:
                        self.brain.config.set("tts.primary_engine", "silero")
                        self.brain.config.set("tts.silero.speaker", spk)
                        self.brain.config.save()
                    except Exception:
                        pass
                    return {"status": "ok", "message": f"Голос Silero: {spk}"}
                from voice.silero_tts import SileroTTS
                new_engine = SileroTTS(self.brain, speaker=spk)
                if not new_engine.is_available():
                    return {"status": "error", "message": "Модель Silero TTS не найдена"}
                self.engine = new_engine
                self.engine_name = "silero"
                self.primary_engine = "silero"
                self._init_error = None
                try:
                    self.brain.config.set("tts.primary_engine", "silero")
                    self.brain.config.set("tts.silero.speaker", spk)
                    self.brain.config.save()
                except Exception:
                    pass
                self.logger.info(f"Голос переключён на Silero: {spk}")
                return {"status": "ok", "message": f"Голос Silero: {spk}"}

            piper_name = val.split(":", 1)[1] if val.startswith("piper:") else val
            from voice.piper_tts import PiperTTS
            target = None
            for f in self.available_voices():
                if f.name == piper_name or str(f) == piper_name:
                    target = f
                    break
            if target is None:
                p = _P(piper_name)
                if p.exists():
                    target = p
            if target is None:
                return {"status": "error", "message": f"Голос не найден: {name_or_path}"}
            cur_path = getattr(self.engine, "model_path", "") if self.engine_name == "piper" else ""
            if cur_path and _P(cur_path).name == target.name:
                self.primary_engine = "piper"
                self._init_error = None
                try:
                    self.brain.config.set("tts.primary_engine", "piper")
                    self.brain.config.set("tts.piper.model_path", f"models/tts/{target.name}")
                    self.brain.config.save()
                except Exception:
                    pass
                return {"status": "ok", "message": f"Голос: {target.name}"}
            new_engine = PiperTTS(self.brain, model_path=str(target))
            if not new_engine.is_available():
                return {"status": "error", "message": "Не удалось загрузить выбранный голос"}
            self.engine = new_engine
            self.engine_name = "piper"
            self.primary_engine = "piper"
            self._init_error = None
            try:
                self.brain.config.set("tts.primary_engine", "piper")
                self.brain.config.set("tts.piper.model_path", f"models/tts/{target.name}")
                self.brain.config.save()
            except Exception:
                pass
            self.logger.info(f"Голос переключён: {target.name}")
            return {"status": "ok", "message": f"Голос: {target.name}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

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
                    if hasattr(self.brain, "_mark_spoken_finished"):
                        self.brain._mark_spoken_finished(text)
                    # Небольшая пауза после речи, чтобы микрофон не ловил хвост эха
                    self.brain._speaking_until = max(
                        getattr(self.brain, "_speaking_until", 0.0), _time.time() + 1.2
                    )
                except Exception:
                    pass

    def _init_engines(self, brain):
        lang = "ru-RU"
        try:
            lang = str((brain.config.get("voice", {}) or {}).get("language", "ru-RU")).lower()
        except Exception:
            pass
        is_ru = lang.startswith("ru")

        # Primary: Silero TTS (нейроголос, русский)
        if self.primary_engine in ("silero", "auto") and is_ru:
            try:
                from voice.silero_tts import create_silero_tts
                self.engine = create_silero_tts(brain)
                self.engine_name = "silero"
                if self.engine.is_available():
                    self.logger.info("Silero TTS инициализирован (основной)")
                    return
                self.logger.warning("Silero TTS не готов, пробуем Piper")
                self.engine = None
                self.engine_name = None
            except Exception as e:
                self.logger.warning(f"Silero TTS не удался: {e}")
                self.engine = None
                self.engine_name = None

        # Fallback 1: Piper TTS
        if self.primary_engine in ("piper", "silero", "auto") or self.fallback_engine == "piper":
            try:
                self.engine = create_piper_tts(brain)
                self.engine_name = "piper"
                if self.engine.is_available():
                    self.logger.info("Piper TTS инициализирован (основной)")
                    return
                else:
                    self.logger.warning("Piper TTS не готов, пробуем fallback")
                    self.engine = None
                    self.engine_name = None
            except Exception as e:
                self.logger.warning(f"Piper TTS не удался: {e}")
                self.engine = None
                self.engine_name = None

        # Fallback 2: pyttsx3
        if pyttsx3 is not None:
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
        except Exception as e:
            self.brain.logger.debug(f"Не удалось поставить фразу в очередь озвучки: {e}")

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
        if self.engine_name == "silero":
            try:
                engine = create_piper_tts(self.brain)
                if engine.is_available():
                    engine.speak(text)
                    self.engine = engine
                    self.engine_name = "piper"
                    self.logger.info("Переключились на Piper TTS")
                    return
            except Exception as e:
                self.brain.logger.error(f"Fallback Piper не сработал: {e}")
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
