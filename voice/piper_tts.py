"""
Piper TTS Integration для JARVIS — оффлайн синтез речи.
"""

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Optional


class PiperTTS:
    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger
        config = brain.config.get("tts", {}).get("piper", {})
        self.enabled = config.get("enabled", True)
        self.model_path = config.get("model_path", "")
        self.model_dir = Path(config.get("model_dir", "models/tts"))
        self.sample_rate = config.get("sample_rate", 16000)
        self.length_scale = config.get("length_scale", 1.0)
        self.noise_scale = config.get("noise_scale", 0.667)
        self.noise_w = config.get("noise_w", 0.8)
        self.sentence_silence = config.get("sentence_silence", 0.0)

        self._piper_bin = None
        self._available = False
        self._init()

    def _init(self):
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self._piper_bin = self._find_piper()
        if not self._piper_bin:
            self.logger.warning("Piper бинарник не найден. github.com/rhasspy/piper")
            return
        if not self.model_path:
            self.model_path = self._find_model()
        if self._piper_bin and self.model_path and Path(self.model_path).exists():
            self._available = True
            self.logger.info(f"Piper TTS готов: {Path(self.model_path).name}")

    def _find_piper(self) -> Optional[str]:
        import shutil
        for name in ("piper", "piper-tts", "piper.exe"):
            p = shutil.which(name)
            if p:
                return p
        for p in ("/usr/local/bin/piper", "/usr/bin/piper", str(Path.home() / ".local/bin/piper")):
            if Path(p).exists() and os.access(p, os.X_OK):
                return p
        return None

    def _find_model(self) -> Optional[str]:
        if not self.model_dir.exists():
            return None
        files = list(self.model_dir.rglob("*.onnx"))
        if not files:
            return None
        for f in files:
            if "ru" in f.name.lower() or "russian" in f.name.lower():
                return str(f)
        return str(files[0])

    def is_available(self) -> bool:
        return self._available and self.enabled

    def speak(self, text: str, output_wav: Optional[str] = None) -> Dict:
        if not self.is_available():
            return {"status": "error", "message": "Piper TTS недоступен"}
        try:
            out_wav = output_wav or str(Path(tempfile.gettempdir()) / f"jarvis_tts_{os.getpid()}.wav")
            cmd = [
                self._piper_bin, "--model", self.model_path,
                "--output_file", out_wav,
                "--length_scale", str(self.length_scale),
                "--noise_scale", str(self.noise_scale),
                "--noise_w", str(self.noise_w),
                "--sentence_silence", str(self.sentence_silence),
            ]
            result = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                return {"status": "error", "message": result.stderr[:200]}
            self._play_wav(out_wav)
            return {"status": "ok", "message": text, "wav_file": out_wav, "engine": "piper"}
        except subprocess.TimeoutExpired:
            return {"status": "error", "message": "TTS таймаут"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def _play_wav(self, wav_path: str):
        try:
            import shutil
            if os.name == "nt":
                subprocess.Popen(["powershell", "-c", f"(New-Object Media.SoundPlayer '{wav_path}').PlaySync()"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                for player in ("aplay", "afplay", "paplay"):
                    if shutil.which(player):
                        subprocess.Popen([player, wav_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        break
        except Exception:
            pass


def create_piper_tts(brain):
    return PiperTTS(brain)
