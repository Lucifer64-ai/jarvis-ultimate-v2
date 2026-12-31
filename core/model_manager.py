"""Менеджер локальных моделей: пресеты GGUF, скачивание, проверка SHA256, Vosk."""

import hashlib
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Optional


MODEL_PRESETS: List[Dict] = [
    {
        "key": "qwen2.5-0.5b",
        "title": "Qwen2.5 0.5B — Lite (быстро, ~0.5 ГБ)",
        "file": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf",
    },
    {
        "key": "qwen2.5-1.5b",
        "title": "Qwen2.5 1.5B — Lite+ (~1 ГБ)",
        "file": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-1.5B-Instruct-Q4_K_M.gguf",
    },
    {
        "key": "qwen2.5-7b",
        "title": "Qwen2.5 7B — Standard (~4.7 ГБ)",
        "file": "qwen2.5-7b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/main/Qwen2.5-7B-Instruct-Q4_K_M.gguf",
    },
    {
        "key": "qwen2.5-14b",
        "title": "Qwen2.5 14B — Pro (~9 ГБ)",
        "file": "qwen2.5-14b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-14B-Instruct-GGUF/resolve/main/Qwen2.5-14B-Instruct-Q4_K_M.gguf",
    },
]

VOSK_LARGE_URL = "https://alphacephei.com/vosk/models/vosk-model-ru-0.42.zip"


def _app_models_dir() -> Path:
    try:
        from core.paths import app_home
        return app_home() / "models" / "llm"
    except Exception:
        return Path("models/llm")


def preset_by_file(model_path: str) -> Optional[Dict]:
    name = Path(str(model_path or "")).name.lower()
    for p in MODEL_PRESETS:
        if p["file"].lower() == name:
            return p
    return None


def preset_by_key(key: str) -> Optional[Dict]:
    for p in MODEL_PRESETS:
        if p["key"] == key:
            return p
    return None


def _download_to(url: str, dest: Path, progress_cb=None, cancel_event=None) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "JARVIS-Ultimate/2.1"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as f:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise RuntimeError("Загрузка отменена")
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress_cb:
                if total > 0:
                    progress_cb(f"{done / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} МБ ({done * 100 // total}%)")
                else:
                    progress_cb(f"{done / (1024 * 1024):.1f} МБ")
    if tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("Скачан пустой файл")
    os.replace(tmp, dest)
    return dest


def download_model(key: str, progress_cb=None, cancel_event=None,
                   dest_dir: Optional[Path] = None) -> Dict:
    preset = preset_by_key(key)
    if preset is None:
        return {"status": "error", "message": f"Неизвестный пресет модели: {key}"}
    dest = Path(dest_dir or _app_models_dir()) / preset["file"]
    try:
        _download_to(preset["url"], dest, progress_cb=progress_cb, cancel_event=cancel_event)
        return {
            "status": "ok",
            "path": str(dest),
            "relative_path": f"models/llm/{preset['file']}",
            "file": preset["file"],
            "message": f"Модель загружена: {preset['file']}",
        }
    except Exception as e:
        return {"status": "error", "message": f"Не удалось скачать модель: {e}"}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_model_sha256(path: str) -> Dict:
    """Проверить наличие файла и сверить SHA256 с models/llm/SHA256SUMS.txt."""
    p = Path(str(path or ""))
    if not p.is_file():
        return {"status": "missing", "message": f"Файл модели не найден: {path}"}
    sums = None
    for cand in (p.parent / "SHA256SUMS.txt", p.parent.parent / "llm" / "SHA256SUMS.txt"):
        if cand.is_file():
            sums = cand
            break
    if sums is None:
        return {
            "status": "no_checksum",
            "path": str(p),
            "size_mb": round(p.stat().st_size / (1024 * 1024), 1),
            "message": "Файл есть, но контрольная сумма SHA256SUMS.txt не найдена",
        }
    expected = ""
    try:
        for line in sums.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and Path(parts[-1]).name.lower() == p.name.lower():
                expected = parts[0].lower()
                break
    except Exception:
        pass
    if not expected:
        return {
            "status": "no_checksum",
            "path": str(p),
            "size_mb": round(p.stat().st_size / (1024 * 1024), 1),
            "message": "Для этой модели нет записи в SHA256SUMS.txt",
        }
    actual = _sha256_file(p)
    if actual.lower() == expected:
        return {
            "status": "ok",
            "path": str(p),
            "sha256": actual,
            "size_mb": round(p.stat().st_size / (1024 * 1024), 1),
            "message": f"SHA256 подтверждён ({actual[:16]}…)",
        }
    return {
        "status": "mismatch",
        "path": str(p),
        "sha256": actual,
        "expected": expected,
        "message": f"SHA256 НЕ совпадает! Ожидалось {expected[:16]}…, получено {actual[:16]}…",
    }


def download_vosk_large(progress_cb=None, cancel_event=None) -> Dict:
    """Скачать и распаковать улучшенную офлайн-модель Vosk 0.42."""
    try:
        from core.paths import app_home
        vosk_root = app_home() / "models" / "vosk"
    except Exception:
        vosk_root = Path("models") / "vosk"
    vosk_root.mkdir(parents=True, exist_ok=True)
    target_dir = vosk_root / "vosk-model-ru-0.42"
    if (target_dir / "am" / "final.mdl").is_file() and (target_dir / "conf").is_dir():
        return {
            "status": "ok",
            "path": str(target_dir),
            "relative_path": "models/vosk/vosk-model-ru-0.42",
            "message": "Модель Vosk 0.42 уже установлена",
        }
    tmp_dir = Path(tempfile.mkdtemp(prefix="jarvis_vosk_", dir=str(vosk_root)))
    zip_path = tmp_dir / "vosk-model-ru-0.42.zip"
    try:
        _download_to(VOSK_LARGE_URL, zip_path, progress_cb=progress_cb, cancel_event=cancel_event)
        if progress_cb:
            progress_cb("Распаковка модели Vosk…")
        with zipfile.ZipFile(zip_path) as zf:
            for member in zf.infolist():
                name = member.filename
                if name.startswith("/") or ".." in Path(name).parts:
                    continue
                zf.extract(member, tmp_dir)
        found = None
        for cand in tmp_dir.rglob("final.mdl"):
            if cand.parent.name == "am" and (cand.parent.parent / "conf").is_dir():
                found = cand.parent.parent
                break
        if found is None:
            raise RuntimeError("В архиве не найдена модель Vosk (am/final.mdl)")
        if target_dir.exists():
            shutil.rmtree(target_dir, ignore_errors=True)
        shutil.move(str(found), str(target_dir))
        return {
            "status": "ok",
            "path": str(target_dir),
            "relative_path": "models/vosk/vosk-model-ru-0.42",
            "message": "Модель Vosk 0.42 установлена. Перезапустите JARVIS для применения.",
        }
    except Exception as e:
        return {"status": "error", "message": f"Не удалось скачать модель Vosk: {e}"}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
