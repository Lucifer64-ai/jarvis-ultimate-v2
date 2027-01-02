"""
Распознавание речи для JARVIS
Поддержка: Whisper (OpenAI), Vosk (offline), SpeechRecognition
"""

import os
import io
import re
import json
import time
import threading
import queue
from typing import Dict, Optional, Callable, List
from pathlib import Path


def _decode_device_name(name) -> str:
    """Исправить «кракозябры» в именах аудиоустройств Windows (UTF-8/CP1251)."""
    if name is None:
        return ""
    if isinstance(name, (bytes, bytearray)):
        raw = bytes(name)
        for enc in ("utf-8", "cp1251", "cp1252", "latin-1"):
            try:
                name = raw.decode(enc)
                break
            except Exception:
                continue
        else:
            name = raw.decode("utf-8", "replace")
    text = str(name).strip()
    if not text:
        return ""
    # UTF-8-байты, ошибочно декодированные как CP1251/CP1252/CP866
    for enc in ("cp1251", "cp1252", "cp866"):
        try:
            fixed = text.encode(enc).decode("utf-8")
        except Exception:
            continue
        if fixed and fixed != text and all(ch.isprintable() or ch.isspace() for ch in fixed):
            return fixed.strip()
    return text


class VoiceRecognizer:
    """Распознавание речи с поддержкой offline и online режимов."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        # Настройки
        self.config = brain.config
        voice_config = self.config.get("voice", {})
        self.engine = voice_config.get("engine", "vosk")  # vosk (offline, primary), whisper, speechrecognition
        self.language = voice_config.get("language", "ru-RU")
        self.sample_rate = voice_config.get("sample_rate", 16000)
        self.channels = voice_config.get("channels", 1)

        # Путь к модели Vosk
        vosk_config = self.config.get("voice", {}).get("vosk", {})
        self.vosk_model_path = vosk_config.get("model_path", "models/vosk-model-ru")
        self.vosk_auto_download = vosk_config.get("auto_download", False)

        # Состояние
        self.is_listening = False
        self.is_recording = False
        self.audio_queue = queue.Queue()
        self.recording_thread: Optional[threading.Thread] = None
        self.recognition_thread: Optional[threading.Thread] = None
        # Обработка распознанных фраз строго по очереди (без гонок потоков)
        self._process_lock = threading.Lock()

        # Callbacks
        self.on_speech_detected: Optional[Callable[[str], None]] = None
        self.on_command_recognized: Optional[Callable[[str, Dict], None]] = None
        self.on_error: Optional[Callable[[Exception], None]] = None

        # Модели
        self.whisper_model = None
        self.vosk_model = None

        # Защита от эха/повторов
        self._last_cmd_text: Optional[str] = None
        self._last_cmd_time: float = 0.0

        # Инициализация
        self._init_engine()

    def _init_engine(self):
        """Инициализация движка распознавания."""
        try:
            if self.engine == "vosk":
                self._init_vosk()
            elif self.engine == "whisper":
                self._init_whisper()
            elif self.engine == "speechrecognition":
                self._init_speechrecognition()
            else:
                self.logger.warning(f"Неизвестный движок: {self.engine}, использую vosk (offline)")
                self.engine = "vosk"
                self._init_vosk()
        except Exception as e:
            self.logger.error(f"Ошибка инициализации движка: {e}")
            if self.engine != "speechrecognition":
                self.engine = "speechrecognition"
                self._init_speechrecognition()

    def _init_whisper(self):
        """Инициализация Whisper."""
        try:
            import whisper
            model_name = self.config.get("voice.whisper_model", "base")
            self.whisper_model = whisper.load_model(model_name)
            self.logger.info(f"Whisper модель '{model_name}' загружена")
        except ImportError:
            self.logger.warning("Whisper не установлен, использую SpeechRecognition")
            self._init_speechrecognition()
        except Exception as e:
            self.logger.error(f"Ошибка загрузки Whisper: {e}")

    def _resolve_vosk_model_dir(self):
        """Найти папку модели Vosk: cwd, рядом с exe и в _MEIPASS (frozen)."""
        import sys
        candidates = []
        p = Path(self.vosk_model_path)
        roots = [Path.cwd()]
        if getattr(sys, "frozen", False):
            try:
                roots.append(Path(sys.executable).resolve().parent)
            except Exception:
                pass
            try:
                if getattr(sys, "_MEIPASS", None):
                    roots.append(Path(sys._MEIPASS))
            except Exception:
                pass
        if p.is_absolute():
            candidates.append(p)
        else:
            candidates.extend(r / p for r in roots)
        def _valid(d):
            try:
                # Проверяем обязательные части модели, чтобы не грузить недокачанный/битый каталог
                if not (d / "am" / "final.mdl").is_file():
                    return False
                if not (d / "conf").is_dir():
                    return False
                try:
                    if not any((d / "conf").glob("*.conf")):
                        return False
                except Exception:
                    return False
                graph = d / "graph"
                has_graph = False
                if graph.is_dir():
                    has_graph = any(graph.glob("*.fst")) or any(graph.glob("*.txt"))
                return bool(has_graph or (d / "ivector").is_dir() or (d / "graph").is_dir())
            except Exception:
                return False

        for c in candidates:
            if _valid(c):
                return c
        # fallback: любая валидная модель в models/vosk (в т.ч. в _internal/models/vosk)
        for r in roots:
            base = r / "models" / "vosk"
            try:
                for d in sorted(base.iterdir()):
                    if d.is_dir() and _valid(d):
                        return d
            except Exception:
                continue
        return None

    @staticmethod
    def _is_input_device(index: int):
        """True/False для индекса PyAudio; None — если проверить не удалось."""
        try:
            import pyaudio
            pa = pyaudio.PyAudio()
            try:
                info = pa.get_device_info_by_index(int(index))
                return int(info.get("maxInputChannels", 0) or 0) > 0
            finally:
                try:
                    pa.terminate()
                except Exception:
                    pass
        except Exception:
            return None

    def _create_microphone(self, sr):
        """Создать Microphone с учётом voice.microphone_index и залогировать устройство."""
        kwargs = {}
        try:
            idx_cfg = self.config.get("voice.microphone_index", None)
            if idx_cfg is not None and str(idx_cfg).strip().lower() not in ("", "default", "auto"):
                idx = int(idx_cfg)
                if self._is_input_device(idx) is False:
                    self.logger.warning(
                        f"Сохранённый микрофон index={idx} не является входным устройством — использую системный по умолчанию"
                    )
                else:
                    kwargs["device_index"] = idx
        except Exception:
            pass
        mic = sr.Microphone(**kwargs)
        try:
            names = sr.Microphone.list_microphone_names()
            idx = getattr(mic, "device_index", None)
            raw = names[idx] if isinstance(idx, int) and 0 <= idx < len(names) else "по умолчанию"
            self.logger.info(f"Микрофон: {_decode_device_name(raw)} (index={idx})")
        except Exception:
            pass
        return mic

    def _init_vosk(self):
        """Инициализация Vosk (offline)."""
        try:
            from vosk import Model
            model_path = self._resolve_vosk_model_dir()
            if model_path is not None:
                self.vosk_model = Model(str(model_path))
                self.logger.info(f"Vosk модель загружена из {model_path}")
                # Для записи с микрофона используется SpeechRecognition (PyAudio)
                try:
                    import speech_recognition as sr
                    self.recognizer = sr.Recognizer()
                    self.microphone = self._create_microphone(sr)
                except Exception as _mic_err:
                    self.logger.warning(f"Микрофон недоступен: {_mic_err}")
            else:
                self.logger.warning(
                    "Vosk модель не найдена: " + self.vosk_model_path +
                    ". Скачайте с https://alphacephei.com/vosk/models"
                )
                self._init_speechrecognition()
        except ImportError:
            self.logger.warning("Vosk не установлен, использую SpeechRecognition")
            self._init_speechrecognition()
        except Exception as e:
            self.logger.error(f"Ошибка загрузки Vosk: {e}")
            self._init_speechrecognition()

    def _init_speechrecognition(self):
        """Инициализация SpeechRecognition."""
        try:
            import speech_recognition as sr
            self.recognizer = sr.Recognizer()
            self.microphone = self._create_microphone(sr)
            self.logger.info("SpeechRecognition инициализирован")
        except ImportError:
            self.logger.error("SpeechRecognition не установлен")
        except Exception as e:
            self.logger.error(f"Ошибка инициализации SpeechRecognition: {e}")

    def start_listening(self) -> Dict:
        """Начать прослушивание микрофона."""
        if self.is_listening:
            return {"status": "ok", "message": "Уже слушаю"}

        try:
            self.is_listening = True
            self.recording_thread = threading.Thread(target=self._listen_loop, daemon=True)
            self.recording_thread.start()
            self.logger.info("Начато прослушивание микрофона")
            return {"status": "ok", "message": "Слушаю..."}
        except Exception as e:
            self.is_listening = False
            self.logger.error(f"Ошибка запуска прослушивания: {e}")
            return {"status": "error", "message": str(e)}

    def stop_listening(self) -> Dict:
        """Остановить прослушивание."""
        self.is_listening = False
        if self.recording_thread:
            self.recording_thread.join(timeout=2.0)
        self.logger.info("Прослушивание остановлено")
        return {"status": "ok", "message": "Слушаю остановлено"}

    def list_microphones(self):
        """Список входных устройств: [(index, name), ...] с корректной кодировкой.

        Использует PyAudio напрямую: только устройства с maxInputChannels > 0
        (выходы/динамики в список микрофонов не попадают), имена исправляются
        от типичной ошибки кодировки Windows (UTF-8, прочитанный как CP1251).
        """
        try:
            import pyaudio
            pa = pyaudio.PyAudio()
            try:
                result = []
                for i in range(pa.get_device_count()):
                    try:
                        info = pa.get_device_info_by_index(i)
                    except Exception:
                        continue
                    try:
                        max_in = int(info.get("maxInputChannels", 0) or 0)
                    except Exception:
                        max_in = 0
                    if max_in <= 0:
                        continue
                    name = _decode_device_name(info.get("name", ""))
                    if name:
                        result.append((i, name))
                if result:
                    return result
            finally:
                try:
                    pa.terminate()
                except Exception:
                    pass
        except Exception:
            pass
        # Fallback через SpeechRecognition (если PyAudio недоступен напрямую)
        try:
            import speech_recognition as sr
            result = []
            for idx, raw in enumerate(sr.Microphone.list_microphone_names()):
                name = _decode_device_name(raw)
                low = name.lower()
                if "output" in low and "input" not in low:
                    continue
                result.append((idx, name))
            return result
        except Exception:
            return []

    def set_microphone(self, index):
        """Переключить микрофон по индексу (None — системный по умолчанию)."""
        try:
            import speech_recognition as sr
            idx = None if index in (None, "", "default", "auto") else int(index)
            if idx is not None and self._is_input_device(idx) is False:
                return {"status": "error", "message": f"Устройство {idx} не является микрофоном (входом)"}
            new_mic = sr.Microphone(device_index=idx)
            was_listening = bool(self.is_listening)
            if was_listening:
                self.stop_listening()
            self.microphone = new_mic
            try:
                self.brain.config.set("voice.microphone_index", idx if idx is not None else "default")
                self.brain.config.save()
            except Exception:
                pass
            if was_listening:
                self.start_listening()
            return {"status": "ok", "message": f"Микрофон: {index}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def _tts_busy(self) -> bool:
        """True, если JARVIS сейчас говорит или только что закончил (защита от эха)."""
        try:
            speaker = getattr(self.brain, "voice_speaker", None)
            if speaker is not None and hasattr(speaker, "is_busy") and speaker.is_busy():
                return True
        except Exception:
            pass
        try:
            return time.time() < float(getattr(self.brain, "_speaking_until", 0.0) or 0.0)
        except Exception:
            return False

    @staticmethod
    def _levenshtein(a: str, b: str) -> int:
        if a == b:
            return 0
        if not a:
            return len(b)
        if not b:
            return len(a)
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            for j, cb in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            prev = cur
        return prev[-1]

    def _strip_wake_word(self, text: str):
        """Выделить слово-активацию («Джарвис»). Возвращает (очищенный текст, найдено ли)."""
        wake_cfg = "джарвис"
        try:
            wake_cfg = self.config.get("voice.wake_word", "джарвис") or "джарвис"
        except Exception:
            pass
        variants = {
            str(wake_cfg).strip().lower(),
            "джарвис", "жарвис", "джарвиз", "джервис", "дарвис",
            "jarvis", "jervis",
        }
        low = text.strip().lower()
        for w in sorted((x for x in variants if x), key=len, reverse=True):
            m = re.search(rf"(?:^|[,\s]){re.escape(w)}(?=$|[,\s!?.:;])", low)
            if m:
                cleaned = (low[:m.start()] + " " + low[m.end():]).strip(" ,.!?;:")
                cleaned = re.sub(r"^\s*(?:слушай|послушай)[\s,]+", "", cleaned)
                cleaned = re.sub(r"\s+", " ", cleaned)
                return cleaned, True

        # Нечёткое распознавание: Vosk small иногда слышит «Джарвис» как «жары», «джарвиз» и т.п.
        tokens = re.findall(r"[a-zа-я0-9]+", low)
        if tokens:
            first = tokens[0]
            wake_norms = ("джарвис", "jarvis")
            fuzzy = (
                first.startswith("джар")
                or first.startswith("жар")
                or first.startswith("джер")
                or first.startswith("дарв")
                or first.startswith("jar")
                or (len(first) >= 4 and any(self._levenshtein(first, w) <= 2 for w in wake_norms))
            )
            if fuzzy:
                rest = re.sub(rf"^\s*{re.escape(first)}[\s,.:;!?-]*", "", low)
                rest = re.sub(r"^\s*(?:слушай|послушай)[\s,]+", "", rest)
                rest = re.sub(r"\s+", " ", rest).strip(" ,.!?;:")
                return rest, True
        return text.strip(), False

    def _is_echo(self, text: str) -> bool:
        try:
            if hasattr(self.brain, "is_tts_echo") and self.brain.is_tts_echo(text):
                return True
        except Exception:
            pass
        return False

    def apply_audio_config(self):
        """Применить порог чувствительности микрофона из настроек (без перезапуска)."""
        try:
            threshold = int(self.config.get("voice.energy_threshold", 0) or 0)
        except Exception:
            threshold = 0
        rec = getattr(self, "recognizer", None)
        if rec is not None:
            if threshold > 0:
                rec.energy_threshold = threshold
                rec.dynamic_energy_threshold = False
            else:
                rec.dynamic_energy_threshold = True

    def _listen_loop(self):
        """Цикл прослушивания микрофона."""
        try:
            import speech_recognition as sr
            if not hasattr(self, "microphone") or self.microphone is None:
                self.logger.warning("Микрофон не инициализирован — голосовое прослушивание недоступно")
                return

            with self.microphone as source:
                try:
                    adjust = float(self.config.get("voice.ambient_adjust", 0.5) or 0.0)
                except Exception:
                    adjust = 0.5
                if adjust > 0:
                    self.recognizer.adjust_for_ambient_noise(source, duration=min(2.0, adjust))
                self.apply_audio_config()

                while self.is_listening:
                    try:
                        # Пока JARVIS говорит — «сливаем» аудио, чтобы не слышать себя
                        if self._tts_busy():
                            try:
                                self.recognizer.listen(source, timeout=0.2, phrase_time_limit=0.4)
                            except Exception:
                                pass
                            continue

                        audio = self.recognizer.listen(source, timeout=1.0, phrase_time_limit=10.0)

                        if self._tts_busy():
                            continue

                        # Обработка в отдельном потоке (сериализовано по _process_lock)
                        self.recognition_thread = threading.Thread(
                            target=self._process_audio_locked,
                            args=(audio,),
                            daemon=True
                        )
                        self.recognition_thread.start()

                    except sr.WaitTimeoutError:
                        continue
                    except Exception as e:
                        if self.on_error:
                            self.on_error(e)
                        continue

        except Exception as e:
            self.logger.error(f"Ошибка в цикле прослушивания: {e}")
            self.is_listening = False

    def _process_audio_locked(self, audio):
        """Обработать аудио, не допуская параллельного выполнения двух распознаваний."""
        lock = getattr(self, "_process_lock", None)
        if lock is None:
            lock = threading.Lock()
            self._process_lock = lock
        with lock:
            self._process_audio(audio)

    def _process_audio(self, audio):
        """Обработка аудио и распознавание речи."""
        try:
            text = self._recognize(audio)
            if not (text and text.strip()):
                return
            text = text.strip()
            self.logger.info(f"Распознано: {text}")

            if self._tts_busy() or self._is_echo(text):
                self.logger.info(f"Игнорирую эхо собственной озвучки: {text}")
                return

            clean, has_wake = self._strip_wake_word(text)
            if not has_wake:
                self.logger.info(f"Игнорирую без слова-активации «Джарвис»: {text}")
                return
            if not clean:
                return

            now = time.time()
            if clean == self._last_cmd_text and now - self._last_cmd_time < 2.5:
                self.logger.info(f"Игнорирую повтор команды: {clean}")
                return
            self._last_cmd_text = clean
            self._last_cmd_time = now

            if self.on_speech_detected:
                self.on_speech_detected(clean)

            # Обработка команды
            if self.on_command_recognized:
                result = self.brain.process_command(clean)
                self.on_command_recognized(clean, result)

        except Exception as e:
            self.logger.error(f"Ошибка обработки аудио: {e}")
            if self.on_error:
                self.on_error(e)

    def _recognize(self, audio) -> Optional[str]:
        """Распознавание речи из аудио."""
        if self.engine == "whisper" and self.whisper_model:
            return self._recognize_whisper(audio)
        elif self.engine == "vosk" and self.vosk_model:
            return self._recognize_vosk(audio)
        else:
            return self._recognize_speechrecognition(audio)

    def _recognize_whisper(self, audio) -> Optional[str]:
        """Распознавание через Whisper."""
        try:
            import numpy as np
            import io
            import wave

            # Конвертация аудио в формат для Whisper
            audio_data = audio.get_wav_data(convert_rate=16000, convert_width=2)
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0

            result = self.whisper_model.transcribe(audio_array, language="ru")
            return result.get("text", "").strip()
        except Exception as e:
            self.logger.error(f"Ошибка Whisper: {e}")
            return None

    def _recognize_vosk(self, audio) -> Optional[str]:
        """Распознавание через Vosk (raw PCM 16-bit, данные подаём чанками + FinalResult)."""
        try:
            from vosk import KaldiRecognizer
            import json

            rec = KaldiRecognizer(self.vosk_model, self.sample_rate)
            # ВАЖНО: Vosk принимает сырой PCM, а не WAV с заголовком
            raw = audio.get_raw_data(convert_rate=self.sample_rate, convert_width=2)
            if not raw:
                return None
            parts = []
            chunk_size = 4000
            for i in range(0, len(raw), chunk_size):
                chunk = raw[i:i + chunk_size]
                try:
                    if rec.AcceptWaveform(chunk):
                        res = json.loads(rec.Result())
                        t = (res.get("text") or "").strip()
                        if t:
                            parts.append(t)
                except Exception:
                    continue
            try:
                final = json.loads(rec.FinalResult())
                t = (final.get("text") or "").strip()
                if t:
                    parts.append(t)
            except Exception:
                pass
            return " ".join(parts).strip() or None
        except Exception as e:
            self.logger.error(f"Ошибка Vosk: {e}")
            return None

    def _recognize_speechrecognition(self, audio) -> Optional[str]:
        """Распознавание через SpeechRecognition."""
        try:
            # Пробуем Google (online)
            text = self.recognizer.recognize_google(audio, language=self.language)
            return text.strip()
        except Exception as e:
            self.logger.debug(f"Google распознавание не удалось: {e}")

            # Пробуем Sphinx (offline)
            try:
                text = self.recognizer.recognize_sphinx(audio, language=self.language)
                return text.strip()
            except Exception as e2:
                self.logger.error(f"Ошибка распознавания: {e2}")
                return None

    def recognize_from_file(self, file_path: str) -> Dict:
        """Распознавание речи из файла."""
        try:
            import speech_recognition as sr

            with sr.AudioFile(file_path) as source:
                audio = self.recognizer.record(source)
                text = self._recognize(audio)

                if text:
                    return {"status": "ok", "text": text}
                return {"status": "error", "message": "Не удалось распознать речь"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_status(self) -> Dict:
        """Получить статус распознавателя."""
        return {
            "status": "ok",
            "engine": self.engine,
            "language": self.language,
            "is_listening": self.is_listening,
            "whisper_loaded": self.whisper_model is not None,
            "vosk_loaded": self.vosk_model is not None,
            "vosk_model_path": self.vosk_model_path,
        }

    def set_engine(self, engine: str) -> Dict:
        """Сменить движок распознавания."""
        if engine not in ["vosk", "whisper", "speechrecognition"]:
            return {"status": "error", "message": f"Неизвестный движок: {engine}"}

        self.engine = engine
        self._init_engine()
        return {"status": "ok", "message": f"Движок изменён на {engine}"}

    def set_language(self, language: str) -> Dict:
        """Сменить язык распознавания."""
        self.language = language
        return {"status": "ok", "message": f"Язык изменён на {language}"}
