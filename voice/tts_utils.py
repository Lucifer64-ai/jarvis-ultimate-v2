"""Утилиты TTS: очистка/разбиение длинного текста, склейка WAV, воспроизведение.

Деление на короткие фразы нужно, чтобы Silero/Piper не «проглатывали» слова
и не обрезали длинные ответы: каждая фраза синтезируется отдельно, а между
ними добавляется небольшая пауза.
"""

import os
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import List, Optional

DEFAULT_MAX_CHARS = 220
DEFAULT_GAP_MS = 160


def clean_text_for_tts(text: str) -> str:
    """Убрать разметку/мусор, сохранив произносимые слова и знаки препинания."""
    t = str(text or "")
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"```.*?```", " ", t, flags=re.DOTALL)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", " ссылка ", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"__(.+?)__", r"\1", t)
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.MULTILINE)
    t = t.replace("**", "").replace("__", "")
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def _hard_split(text: str, max_chars: int) -> List[str]:
    """Разрезать слишком длинную фразу по границам слов/знаков, не ломая слова."""
    parts = []
    rest = text.strip()
    while len(rest) > max_chars:
        window = rest[: max_chars + 1]
        cut = -1
        for ch in (";", ":", ",", " — ", " - "):
            idx = window.rfind(ch)
            if idx > cut:
                cut = idx + len(ch)
        if cut < max_chars // 3:
            cut = window.rfind(" ")
        if cut < max_chars // 4:
            cut = max_chars
        chunk = rest[:cut].strip()
        if chunk:
            parts.append(chunk)
        rest = rest[cut:].lstrip(" \t,;:—-")
    if rest.strip():
        parts.append(rest.strip())
    return parts


def split_text_for_tts(text: str, max_chars: int = DEFAULT_MAX_CHARS) -> List[str]:
    """Разбить текст на фразы до max_chars символов по границам предложений."""
    clean = clean_text_for_tts(text)
    if not clean:
        return []
    try:
        max_chars = max(60, int(max_chars or DEFAULT_MAX_CHARS))
    except Exception:
        max_chars = DEFAULT_MAX_CHARS

    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", clean) if s.strip()]
    chunks: List[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            pieces = _hard_split(sentence, max_chars)
            if pieces:
                chunks.extend(pieces[:-1])
                current = pieces[-1]
            continue
        if not current:
            current = sentence
        elif len(current) + 1 + len(sentence) <= max_chars:
            current = f"{current} {sentence}"
        else:
            chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return [c.strip() for c in chunks if c.strip()]


def wav_duration_seconds(wav_path: str) -> float:
    try:
        with wave.open(str(wav_path), "rb") as w:
            rate = w.getframerate() or 1
            return float(w.getnframes()) / float(rate)
    except Exception:
        return 0.0


def concat_wav_files(wav_paths: List[str], out_path: str, gap_ms: int = DEFAULT_GAP_MS) -> None:
    """Склеить WAV-файлы с одинаковыми параметрами, вставив паузу между фразами."""
    if not wav_paths:
        raise ValueError("Нет WAV-файлов для склейки")
    if len(wav_paths) == 1:
        shutil.copyfile(wav_paths[0], out_path)
        return
    with wave.open(str(wav_paths[0]), "rb") as first:
        params = first.getparams()
    silence_frames = max(0, int(params.framerate * max(0, int(gap_ms)) / 1000.0))
    silence = b"\x00" * (silence_frames * params.nchannels * params.sampwidth)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as out:
        out.setnchannels(params.nchannels)
        out.setsampwidth(params.sampwidth)
        out.setframerate(params.framerate)
        for i, path in enumerate(wav_paths):
            with wave.open(str(path), "rb") as w:
                p = w.getparams()
                if (p.nchannels, p.sampwidth, p.framerate) != (
                    params.nchannels, params.sampwidth, params.framerate
                ):
                    raise ValueError("Параметры WAV не совпадают при склейке")
                frames = w.readframes(w.getnframes())
            if i > 0 and silence:
                out.writeframes(silence)
            out.writeframes(frames)


def play_wav_blocking(wav_path: str, timeout: Optional[float] = None) -> bool:
    """Воспроизвести WAV и дождаться окончания (чтобы фразы не перекрывались)."""
    path = str(wav_path or "")
    if not path or not Path(path).is_file():
        return False
    duration = wav_duration_seconds(path)
    wait_timeout = float(timeout) if timeout else max(15.0, duration + 15.0)
    if os.name == "nt":
        try:
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME)
            return True
        except Exception:
            pass
        try:
            safe = path.replace("'", "''")
            script = f"(New-Object Media.SoundPlayer '{safe}').PlaySync()"
            kwargs = {
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
                "timeout": wait_timeout,
            }
            if hasattr(subprocess, "CREATE_NO_WINDOW"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            r = subprocess.run(["powershell", "-NoProfile", "-c", script], **kwargs)
            return r.returncode == 0
        except Exception:
            return False
    for player in ("paplay", "aplay", "afplay", "ffplay"):
        if not shutil.which(player):
            continue
        if player == "ffplay":
            args = [player, "-nodisp", "-autoexit", "-loglevel", "quiet", path]
        else:
            args = [player, path]
        try:
            subprocess.run(
                args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=wait_timeout,
            )
            return True
        except Exception:
            continue
    return False
