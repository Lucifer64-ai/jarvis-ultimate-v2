"""
Piper TTS Integration для JARVIS — оффлайн синтез речи.

Основной путь: Python-пакет ``piper-tts`` (``PiperVoice``) — работает без
внешнего бинарника, в том числе в собранном exe.
Fallback: CLI ``piper`` (если установлен отдельно).
"""

import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Dict, Optional

from voice.tts_utils import (
    DEFAULT_GAP_MS,
    concat_wav_files,
    split_text_for_tts,
    play_wav_blocking as _play_wav_blocking,
)


# Голос по умолчанию — британский мужской (манера J.A.R.V.I.S.)
DEFAULT_VOICE_NAME = "en_GB-alan-medium"


class PiperTTS:
    def __init__(self, brain, model_path: Optional[str] = None):
        self.brain = brain
        self.logger = brain.logger
        config = brain.config.get("tts", {}).get("piper", {}) or {}
        self.enabled = config.get("enabled", True)
        self.model_path = (model_path or config.get("model_path", "") or "")
        self.model_dir = Path(config.get("model_dir", "models/tts"))
        self.sample_rate = config.get("sample_rate", 16000)
        self.length_scale = config.get("length_scale", 1.0)
        self.noise_scale = config.get("noise_scale", 0.667)
        self.noise_w = config.get("noise_w", 0.8)
        self.sentence_silence = config.get("sentence_silence", 0.0)
        self.volume = config.get("volume", 1.0)
        try:
            self.pitch = float(config.get("pitch", 0.86))
        except Exception:
            self.pitch = 0.86
        if not (0.5 <= self.pitch <= 1.3):
            self.pitch = 0.86

        self._piper_bin: Optional[str] = None
        self._voice = None          # PiperVoice (in-process API)
        self._available = False
        self._init()

    # ---------- инициализация ----------
    def _init(self):
        self.model_dir.mkdir(parents=True, exist_ok=True)
        if not self.enabled:
            return

        if not self.model_path:
            self.model_path = self._find_model() or ""
        else:
            self.model_path = self._resolve_path(self.model_path)

        if not self.model_path or not Path(self.model_path).exists():
            self.logger.warning(
                "Piper: модель не найдена в %s. Запустите: python scripts/setup_models.py",
                self.model_dir,
            )
            return

        # 1) in-process API (piper-tts)
        if self._init_api():
            self._available = True
            self.logger.info("Piper TTS готов (API): %s", Path(self.model_path).name)
            return

        # 2) CLI fallback
        self._piper_bin = self._find_piper()
        if self._piper_bin:
            self._available = True
            self.logger.info("Piper TTS готов (CLI): %s", Path(self.model_path).name)
        else:
            self.logger.warning(
                "Piper: не найден ни пакет piper-tts, ни бинарник piper. "
                "Установите: pip install piper-tts"
            )

    def _init_api(self) -> bool:
        try:
            from piper import PiperVoice, SynthesisConfig  # type: ignore
        except Exception:
            try:
                from piper_tts import PiperVoice, SynthesisConfig  # type: ignore
            except Exception:
                return False
        try:
            self._voice = PiperVoice.load(self.model_path)
            self._syn_config_cls = SynthesisConfig
            return True
        except Exception as e:
            self.logger.warning(f"Piper API не загрузился: {e}")
            self._voice = None
            return False

    def _find_piper(self) -> Optional[str]:
        for name in ("piper", "piper-tts", "piper.exe", "piper-tts.exe"):
            p = shutil.which(name)
            if p:
                return p
        exe_dir = Path(sys.executable).resolve().parent
        candidates = [
            exe_dir / "piper.exe",
            exe_dir / "piper",
            exe_dir / "Scripts" / "piper.exe",
            Path.home() / ".local" / "bin" / "piper",
            Path("/usr/local/bin/piper"),
            Path("/usr/bin/piper"),
        ]
        for p in candidates:
            if p.is_file():
                return str(p)
        return None

    def _resolve_path(self, raw: str) -> str:
        p = Path(raw)
        if p.is_absolute():
            return str(p)
        roots = [Path.cwd(), self.model_dir, Path(__file__).resolve().parent.parent]
        try:
            if getattr(sys, "frozen", False):
                roots.append(Path(sys.executable).resolve().parent / "models" / "tts")
                if getattr(sys, "_MEIPASS", None):
                    roots.append(Path(sys._MEIPASS) / "models" / "tts")
        except Exception:
            pass
        for base in roots:
            try:
                cand = base / raw
                if cand.exists():
                    return str(cand.resolve())
            except Exception:
                continue
        if p.exists():
            return str(p.resolve())
        return raw

    def _find_model(self) -> Optional[str]:
        search_dirs = [self.model_dir]
        try:
            import sys
            if getattr(sys, "frozen", False):
                search_dirs.append(Path(sys.executable).resolve().parent / "models" / "tts")
                if getattr(sys, "_MEIPASS", None):
                    search_dirs.append(Path(sys._MEIPASS) / "models" / "tts")
        except Exception:
            pass
        files = []
        for d in search_dirs:
            try:
                files.extend(sorted(d.rglob("*.onnx")))
            except Exception:
                continue
        if not files:
            return None

        lang = str((self.brain.config.get("voice", {}) or {}).get("language", "ru-RU")).lower()
        prefer_ru = lang.startswith("ru")

        def _score(f: Path):
            name = f.name.lower()
            if prefer_ru:
                if "dmitri" in name:
                    return 0
                if "ruslan" in name:
                    return 1
                if "denis" in name:
                    return 2
                if name.startswith("ru"):
                    return 3
                if name.startswith("ru"):
                    return 1
                if "en_gb" in name and "alan" in name:
                    return 4
                return 6
            # English mode: британский мужской голос (манера J.A.R.V.I.S.)
            if "en_gb" in name and ("alan" in name or "male" in name or "vctk" in name):
                return 0
            if "en_gb" in name:
                return 1
            if name.startswith("ru") and ("dmitri" in name or "ruslan" in name):
                return 2
            if name.startswith("ru"):
                return 3
            return 4

        return str(sorted(files, key=_score)[0])

    # ---------- синтез ----------
    def _normalize_text_for_tts(self, text: str) -> str:
        """Подготовить текст к озвучке (убрать странное чтение аббревиатуры J.A.R.V.I.S.)."""
        t = str(text or "")
        try:
            name = Path(self.model_path or "").name.lower()
            is_ru = ("ru_" in name) or name.startswith("ru-") or name.startswith("ru_")
            if is_ru:
                import re
                # J.A.R.V.I.S. / JARVIS / Jarvis -> «Джарвис» (иначе espeak тянет гласные: «джеааарвис»)
                t = re.sub(r"\bJ\.?\s*A\.?\s*R\.?\s*V\.?\s*I\.?\s*S\.?(?!\w)", "Джарвис", t, flags=re.IGNORECASE)
                t = re.sub(r"\bJARVIS\b", "Джарвис", t, flags=re.IGNORECASE)
        except Exception:
            pass
        return t

    def is_available(self) -> bool:
        return self._available and self.enabled

    def _synthesize_chunk_to_wav(self, text: str, out_wav: str) -> None:
        if self._voice is not None:
            self._synthesize_api(text, out_wav)
        else:
            self._synthesize_cli(text, out_wav)

    def speak(self, text: str, output_wav: Optional[str] = None) -> Dict:
        if not self.is_available():
            return {"status": "error", "message": "Piper TTS недоступен"}
        own_tmp = output_wav is None
        out_wav = output_wav
        if own_tmp:
            fd, out_wav = tempfile.mkstemp(prefix="jarvis_tts_", suffix=".wav")
            os.close(fd)
        try:
            text = self._normalize_text_for_tts(text)
            res = self.synthesize_to_wav(text, out_wav)
            if res.get("status") != "ok":
                return res
            self._apply_pitch(out_wav)
            self._play_wav(out_wav)
            return {"status": "ok", "message": text, "wav_file": out_wav, "engine": "piper"}
        except subprocess.TimeoutExpired:
            return {"status": "error", "message": "TTS таймаут"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
        finally:
            if own_tmp:
                try:
                    Path(out_wav).unlink(missing_ok=True)
                except Exception:
                    pass

    def synthesize_to_wav(self, text: str, output_wav: str) -> Dict:
        """Только синтез в WAV без воспроизведения (длинный текст — по фразам)."""
        if not self.is_available():
            return {"status": "error", "message": "Piper TTS недоступен"}
        tmp_dir = None
        try:
            text = self._normalize_text_for_tts(text)
            chunks = split_text_for_tts(text, max_chars=220)
            if not chunks:
                return {"status": "error", "message": "Пустой текст"}
            if len(chunks) == 1:
                self._synthesize_chunk_to_wav(chunks[0], output_wav)
            else:
                tmp_dir = tempfile.mkdtemp(prefix="jarvis_piper_chunks_")
                wavs = []
                for i, chunk in enumerate(chunks):
                    part_path = str(Path(tmp_dir) / f"chunk_{i:02d}.wav")
                    self._synthesize_chunk_to_wav(chunk, part_path)
                    wavs.append(part_path)
                concat_wav_files(wavs, output_wav, gap_ms=DEFAULT_GAP_MS)
            return {"status": "ok", "wav_file": output_wav}
        except Exception as e:
            return {"status": "error", "message": str(e)}
        finally:
            if tmp_dir:
                shutil.rmtree(tmp_dir, ignore_errors=True)

    def _synthesize_api(self, text: str, out_wav: str):
        kwargs = {
            "length_scale": self.length_scale,
            "noise_scale": self.noise_scale,
            "noise_w_scale": self.noise_w,
            "sentence_silence": self.sentence_silence,
            "volume": self.volume,
        }
        syn_config = None
        try:
            syn_config = self._syn_config_cls(**kwargs)
        except TypeError:
            # старые версии piper-tts: меньше параметров
            try:
                syn_config = self._syn_config_cls(
                    length_scale=self.length_scale,
                    noise_scale=self.noise_scale,
                    noise_w_scale=self.noise_w,
                )
            except Exception:
                syn_config = None
        with wave.open(out_wav, "wb") as wav_file:
            self._voice.synthesize_wav(text, wav_file, syn_config=syn_config)

    def _synthesize_cli(self, text: str, out_wav: str):
        cmd = [
            self._piper_bin, "--model", self.model_path,
            "--output_file", out_wav,
            "--length_scale", str(self.length_scale),
            "--noise_scale", str(self.noise_scale),
            "--noise_w", str(self.noise_w),
            "--sentence_silence", str(self.sentence_silence),
        ]
        result = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout or "piper error")[:200])

    # ---------- воспроизведение ----------
    def _apply_pitch(self, wav_path: str) -> None:
        """Понизить тон голоса (и немного замедлить), меняя частоту дискретизации в WAV."""
        try:
            pf = float(self.pitch)
            if abs(pf - 1.0) < 0.02:
                return
            import wave
            with wave.open(wav_path, "rb") as w:
                params = w.getparams()
                frames = w.readframes(w.getnframes())
            if not frames:
                return
            new_rate = max(4000, int(params.framerate * pf))
            with wave.open(wav_path, "wb") as w:
                w.setnchannels(params.nchannels)
                w.setsampwidth(params.sampwidth)
                w.setframerate(new_rate)
                w.writeframes(frames)
            self.logger.info(
                "Piper тон понижен: %d -> %d Гц (коэффициент %.2f)",
                params.framerate, new_rate, pf,
            )
        except Exception as e:
            try:
                self.logger.warning(f"Не удалось понизить тон: {e}")
            except Exception:
                pass

    def _play_wav(self, wav_path: str):
        try:
            _play_wav_blocking(wav_path)
        except Exception:
            pass


def create_piper_tts(brain):
    return PiperTTS(brain)
