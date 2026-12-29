"""
Silero TTS — нейросетевой оффлайн-синтез речи (русский язык).

Модель v5_6_ru (torch.package, ~147 МБ) даёт живой естественный голос
с автоматическими ударениями, «ё» и интонацией вопросов.
Загружается лениво при первом озвучивании, работает полностью офлайн.
"""

import os
import re
import sys
import tempfile
import wave
from pathlib import Path
from typing import Dict, Optional

DEFAULT_MODEL = "models/tts/silero/v5_6_ru.pt"
SPEAKERS = {
    "aidar": "Айдар (муж.)",
    "eugene": "Евгений (муж.)",
    "baya": "Бая (жен.)",
    "kseniya": "Ксения (жен.)",
    "xenia": "Ксюша (жен.)",
}


def _resolve_path(raw: str) -> str:
    """Найти файл модели: абсолютный путь, cwd, рядом с exe, _MEIPASS."""
    if not raw:
        return ""
    p = Path(raw)
    if p.is_absolute():
        return str(p)
    roots = [Path.cwd(), Path(__file__).resolve().parent.parent]
    try:
        if getattr(sys, "frozen", False):
            roots.append(Path(sys.executable).resolve().parent)
            if getattr(sys, "_MEIPASS", None):
                roots.append(Path(sys._MEIPASS))
    except Exception:
        pass
    for base in roots:
        try:
            cand = base / raw
            if cand.exists():
                return str(cand.resolve())
        except Exception:
            continue
    return raw


class SileroTTS:
    """Оффлайн TTS Silero v5 (русский)."""

    def __init__(self, brain, speaker: Optional[str] = None, model_path: Optional[str] = None):
        self.brain = brain
        self.logger = brain.logger
        config = ((brain.config.get("tts", {}) or {}).get("silero", {}) or {})
        self.enabled = bool(config.get("enabled", True))
        self.speaker = (speaker or config.get("speaker") or "aidar").strip()
        raw_model = model_path or config.get("model_path") or DEFAULT_MODEL
        self.model_path = _resolve_path(str(raw_model))
        try:
            self.sample_rate = int(config.get("sample_rate", 48000))
        except Exception:
            self.sample_rate = 48000

        self._model = None
        self._torch = None
        self._load_error = None
        self._available = bool(self.enabled and self.model_path and Path(self.model_path).is_file())
        if not self._available:
            self.logger.warning(
                "Silero TTS: модель не найдена (%s). Использую Piper.",
                self.model_path or raw_model,
            )

    def is_available(self) -> bool:
        return bool(self._available and self.enabled)

    @staticmethod
    def _normalize_text_for_tts(text: str) -> str:
        t = str(text or "")
        # J.A.R.V.I.S. / JARVIS -> «Джарвис» (чтобы не читалось по буквам)
        t = re.sub(r"\bJ\.?\s*A\.?\s*R\.?\s*V\.?\s*I\.?\s*S\.?(?!\w)", "Джарвис", t, flags=re.IGNORECASE)
        t = re.sub(r"\bJARVIS\b", "Джарвис", t, flags=re.IGNORECASE)
        # Убрать эмодзи/непечатаемые символы, которые ломают TTS
        t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]", "", t)
        return re.sub(r"[ \t]+", " ", t).strip()

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        if not self._available:
            return False
        try:
            import torch
            try:
                cpu = os.cpu_count() or 4
                torch.set_num_threads(max(1, min(4, max(1, cpu // 2))))
            except Exception:
                pass
            self._torch = torch
            importer = torch.package.PackageImporter(self.model_path)
            self._model = importer.load_pickle("tts_models", "model")
            self._model.to(torch.device("cpu"))
            self.logger.info(
                "Silero TTS модель загружена: %s (голос: %s)",
                Path(self.model_path).name, self.speaker,
            )
            return True
        except Exception as e:
            self._load_error = str(e)
            self.logger.error(f"Silero TTS ошибка загрузки модели: {e}")
            return False

    def synthesize_to_wav(self, text: str, output_wav: str) -> Dict:
        if not self.is_available():
            return {"status": "error", "message": "Silero TTS недоступен"}
        if not self._ensure_model():
            return {"status": "error", "message": self._load_error or "Модель не загружена"}
        try:
            clean = self._normalize_text_for_tts(text)
            if not clean:
                return {"status": "error", "message": "Пустой текст"}
            audio = self._model.apply_tts(
                text=clean,
                speaker=self.speaker,
                sample_rate=self.sample_rate,
                put_accent=True,
                put_yo=True,
            )
            arr = audio.detach().cpu().numpy() if hasattr(audio, "detach") else audio.numpy()
            try:
                import numpy as np
                pcm = np.clip(arr * 32767.0, -32768.0, 32767.0).astype("<i2")
            except Exception:
                # запасной путь без numpy
                import array as _array
                pcm = _array.array("h", (int(max(-1.0, min(1.0, float(x))) * 32767) for x in arr))
            with wave.open(output_wav, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(self.sample_rate)
                w.writeframes(pcm.tobytes() if hasattr(pcm, "tobytes") else bytes(pcm))
            self.logger.info("Silero TTS: фраза синтезирована (%d симв.)", len(clean))
            return {"status": "ok", "wav_file": output_wav, "engine": "silero"}
        except Exception as e:
            self.logger.error(f"Silero TTS ошибка синтеза: {e}")
            return {"status": "error", "message": str(e)}

    def _play_wav(self, wav_path: str) -> None:
        try:
            if os.name == "nt":
                try:
                    import winsound
                    winsound.PlaySound(wav_path, winsound.SND_FILENAME)
                    return
                except Exception:
                    pass
                import subprocess
                subprocess.Popen(
                    ["powershell", "-c",
                     f"(New-Object Media.SoundPlayer '{wav_path}').PlaySync()"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            else:
                import shutil
                import subprocess
                for player in ("paplay", "aplay", "afplay", "ffplay"):
                    if shutil.which(player):
                        if player == "ffplay":
                            args = [player, "-nodisp", "-autoexit", "-loglevel", "quiet", wav_path]
                        else:
                            args = [player, wav_path]
                        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return
        except Exception:
            pass

    def speak(self, text: str, output_wav: Optional[str] = None) -> Dict:
        if not self.is_available():
            return {"status": "error", "message": "Silero TTS недоступен"}
        out_wav = output_wav or str(Path(tempfile.gettempdir()) / f"jarvis_silero_{os.getpid()}.wav")
        res = self.synthesize_to_wav(text, out_wav)
        if res.get("status") != "ok":
            return res
        self._play_wav(out_wav)
        return {"status": "ok", "message": text, "wav_file": out_wav, "engine": "silero"}


def create_silero_tts(brain, speaker: Optional[str] = None) -> SileroTTS:
    return SileroTTS(brain, speaker=speaker)
