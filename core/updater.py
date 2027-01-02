"""
JARVIS Auto-Update — подтягивает обновлённые файлы из GitHub-репозитория
(Lucifer64-ai/jarvis-ultimate-v2, ветка main) без переустановки.

Как это работает:
1. Периодически (или по команде «обнови джарвис») скачивается лёгкий
   манифест — список файлов ветки main с их SHA (GitHub API trees).
2. Сравнивается с локальным манифестом в <home>/updates/manifest.json.
3. Изменённые/новые текстовые файлы кода (.py) и конфиги загружаются
   поштучно в <home>/updates/overlay/ (через raw.githubusercontent.com),
   большие бинарники (модели, .dll) НЕ качаются.
4. При следующем запуске main.py ставит overlay в начало sys.path —
   Python берёт обновлённые модули оттуда, а встроенные остаются как есть.
   Если overlay повреждён или устарел — его можно сбросить из настройки
   (JARVIS_AUTO_UPDATE=0 или удалить папку updates).

Только stdlib. Работает офлайн: при ошибке сети просто пропускает проверку.
"""

import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Optional, Dict, List, Tuple, Callable

REPO = "Lucifer64-ai/jarvis-ultimate-v2"
BRANCH = "main"
API_BASE = "https://api.github.com"
RAW_BASE = "https://raw.githubusercontent.com/{repo}/{branch}/"
# Расширения, которые имеет смысл обновлять "горячо" (текст/код, не бинарники)
UPDATE_EXTS = {
    ".py", ".pyw", ".json", ".txt", ".md", ".js", ".css", ".html", ".qml",
    ".xml", ".yml", ".yaml", ".ini", ".cfg", ".toml", ".svg", ".ico",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ttf", ".woff", ".woff2",
    ".csv", ".tsv", ".bat", ".cmd", ".ps1", ".sh",
}
# Каталоги, которые не нужно тянуть (тесты/сборка/модели)
SKIP_PREFIXES = (
    "models/", "dist/", "build/", "installer/", "tests/", ".github/",
    ".git/", "mobile-app/node_modules/", "mobile-app/android/",
)
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 МБ — защита от гигантских файлов


def _home() -> Path:
    try:
        from core.paths import app_home
        return app_home()
    except Exception:
        env = os.environ.get("JARVIS_HOME")
        if env:
            return Path(env).expanduser()
        return Path.home() / ".local" / "share" / "jarvis-ultimate"


def updates_dir() -> Path:
    return _home() / "updates"


def overlay_dir() -> Path:
    return updates_dir() / "overlay"


def overlay_backup_dir() -> Path:
    return updates_dir() / "overlay_backup"


def manifest_path() -> Path:
    return updates_dir() / "manifest.json"


def _git_blob_sha(data: bytes) -> str:
    """Git blob SHA-1 — совпадает с sha в GitHub trees API для проверки целостности."""
    h = hashlib.sha1()
    h.update(f"blob {len(data)}\0".encode("ascii"))
    h.update(data)
    return h.hexdigest()


def _enabled() -> bool:
    if os.environ.get("JARVIS_AUTO_UPDATE", "1").lower() in ("0", "false", "no", "off"):
        return False
    return True


def _fetch_json(url: str, timeout: int = 20) -> Optional[dict]:
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "JARVIS-Ultimate-Updater", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None


def _fetch_bytes(url: str, timeout: int = 20) -> Optional[bytes]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "JARVIS-Ultimate-Updater"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception:
        return None


def _remote_tree() -> Optional[Dict[str, str]]:
    """Вернуть {path: blob_sha} для ветки main (или None при ошибке сети).

    Использует 2 API-запроса (commits/{branch} + trees), чтобы уложиться в лимит
    GitHub API при частой фоновой проверке обновлений.
    """
    commit_sha = None
    tree_sha = None
    info = _fetch_json(f"{API_BASE}/repos/{REPO}/commits/{BRANCH}")
    if info and isinstance(info, dict):
        commit_sha = info.get("sha")
        try:
            tree_sha = info["commit"]["tree"]["sha"]
        except Exception:
            tree_sha = None
    if not commit_sha:
        # fallback: старый способ (ref -> commit)
        ref = _fetch_json(f"{API_BASE}/repos/{REPO}/git/ref/heads/{BRANCH}")
        if ref and isinstance(ref.get("object"), dict):
            commit_sha = ref["object"].get("sha")
        if not commit_sha:
            return None
        commit = _fetch_json(f"{API_BASE}/repos/{REPO}/git/commits/{commit_sha}")
        tree_sha = (commit or {}).get("tree", {}).get("sha")
    if not tree_sha:
        return None
    tree = _fetch_json(f"{API_BASE}/repos/{REPO}/git/trees/{tree_sha}?recursive=1")
    if not tree:
        return None
    files: Dict[str, str] = {}
    for item in tree.get("tree", []):
        if item.get("type") != "blob":
            continue
        path = item.get("path", "")
        files[path] = item.get("sha", "")
    return {"commit": commit_sha, "files": files}


def _wanted(path: str) -> bool:
    low = path.replace("\\", "/")
    if any(low.startswith(p) for p in SKIP_PREFIXES):
        return False
    if low in ("config.json", ".env", ".env.example"):
        return False  # пользовательские настройки не перезаписываем
    ext = os.path.splitext(low)[1].lower()
    return ext in UPDATE_EXTS


def _exe_signature() -> str:
    """Подпись текущего exe: меняется после установки новой версии/сборки."""
    try:
        if getattr(sys, "frozen", False):
            exe = Path(sys.executable).resolve()
            st = exe.stat()
            return f"{exe}|{st.st_size}|{st.st_mtime_ns}"
    except Exception:
        pass
    return "source"


def _local_manifest() -> dict:
    try:
        return json.loads(manifest_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_manifest(data: dict) -> None:
    try:
        payload = dict(data)
        payload["exe_sig"] = _exe_signature()
        manifest_path().parent.mkdir(parents=True, exist_ok=True)
        manifest_path().write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def check_for_updates(verbose: bool = True) -> dict:
    """Проверить, есть ли изменения в репозитории. Возвращает сводку."""
    out = {"status": "ok", "changed": [], "commit": None, "updated": 0, "error": None}
    if not _enabled():
        out["status"] = "disabled"
        return out
    remote = _remote_tree()
    if remote is None:
        out["status"] = "offline"
        return out
    out["commit"] = remote["commit"]
    local = _local_manifest()
    local_files = local.get("files", {}) if local.get("commit") else {}
    changed = []
    for path, sha in remote["files"].items():
        if not _wanted(path):
            continue
        if local_files.get(path) != sha:
            changed.append(path)
    # Если локального манифеста ещё нет (первый запуск) — считаем,
    # что сравниваем с тем, что уже встроено в сборку: ничего не качаем,
    # сохраняем манифест, чтобы следующие изменения ловились.
    if not local.get("commit"):
        from core import __version__ as _ver
        _save_manifest({"commit": remote["commit"], "app_version": _ver, "files": {
            p: s for p, s in remote["files"].items() if _wanted(p)
        }})
        out["status"] = "initialized"
        if verbose:
            print("🔄 Автообновление: базовый манифест сохранён")
        return out
    # Если манифест от другой сборки (после переустановки exe) — пересинхронизируем
    # базовую линию без скачивания, чтобы не тянуть всё заново.
    try:
        from core import __version__ as _cur_ver
    except Exception:
        _cur_ver = ""
    if local.get("app_version") and _cur_ver and local.get("app_version") != _cur_ver:
        _save_manifest({"commit": remote["commit"], "app_version": _cur_ver,
                        "files": {p: s for p, s in remote["files"].items() if _wanted(p)}})
        out["status"] = "resynced"
        if verbose:
            print("🔄 Автообновление: сборка обновилась, манифест пересинхронизирован")
        return out
    if not changed:
        from core import __version__ as _ver
        _save_manifest({"commit": remote["commit"], "app_version": _ver, "files": {
            p: s for p, s in remote["files"].items() if _wanted(p)
        }})
        out["status"] = "up-to-date"
        if verbose:
            print("🔄 Автообновление: обновлений нет")
        return out
    out["changed"] = changed
    out["status"] = "available"
    if verbose:
        print(f"🔄 Доступно обновление: {len(changed)} файл(ов)")
    return out


def _backup_overlay() -> None:
    """Сохранить копию текущего overlay для отката."""
    ov = overlay_dir()
    backup = overlay_backup_dir()
    try:
        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
        if ov.is_dir():
            shutil.copytree(ov, backup)
    except Exception:
        pass


def rollback_overlay() -> bool:
    """Откатить overlay к предыдущей версии (или к встроенному коду)."""
    ov = overlay_dir()
    backup = overlay_backup_dir()
    try:
        if backup.is_dir():
            if ov.exists():
                shutil.rmtree(ov, ignore_errors=True)
            shutil.copytree(backup, ov)
            shutil.rmtree(backup, ignore_errors=True)
            return True
    except Exception:
        pass
    return reset_overlay()


def apply_update(verbose: bool = True, max_files: int = 200,
                 progress: Optional[Callable[[str], None]] = None) -> dict:
    """Скачать изменённые файлы в overlay с проверкой SHA и сохранить манифест."""
    info = check_for_updates(verbose=verbose)
    result = {"status": info["status"], "downloaded": [], "failed": [], "verified": 0}
    if info["status"] != "available":
        return result
    ov = overlay_dir()
    ov.mkdir(parents=True, exist_ok=True)
    _backup_overlay()
    local = _local_manifest()
    files: Dict[str, str] = dict(local.get("files", {}))
    downloaded = []
    failed = []
    remote = _remote_tree()
    remote_files = remote.get("files", {}) if remote else {}
    changed = info["changed"][:max_files]
    for idx, path in enumerate(changed, 1):
        try:
            if progress:
                progress(f"Загрузка {idx}/{len(changed)}: {path}")
        except Exception:
            pass
        url = RAW_BASE.format(repo=REPO, branch=BRANCH) + path
        expected_sha = remote_files.get(path)
        data = _fetch_bytes(url)
        if data is None:
            failed.append(path)
            continue
        if len(data) > MAX_FILE_SIZE:
            failed.append(path + " (слишком большой)")
            continue
        # Проверка целостности по git blob SHA из официального GitHub trees API
        if expected_sha and _git_blob_sha(data) != expected_sha:
            failed.append(path + " (SHA mismatch)")
            continue
        # Проверка синтаксиса Python перед записью (чтобы не сломать запуск)
        if path.endswith((".py", ".pyw")):
            try:
                compile(data.decode("utf-8"), str(ov / path), "exec")
            except Exception as e:
                failed.append(f"{path} (syntax: {e})")
                continue
        target = ov / path
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(target.suffix + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, target)
            downloaded.append(path)
            result["verified"] += 1
        except Exception:
            failed.append(path)
    # Обновляем манифест: неудачные/непроверенные файлы оставляем для повтора
    new_files: Dict[str, str] = {}
    if remote is not None:
        new_files = {p: s for p, s in remote["files"].items() if _wanted(p)}
        for f in failed:
            raw_path = f.split(" (", 1)[0]
            new_files.pop(raw_path, None)
        from core import __version__ as _ver
        _save_manifest({
            "commit": remote["commit"],
            "app_version": _ver,
            "files": new_files,
        })
    result["downloaded"] = downloaded
    result["failed"] = failed
    result["status"] = "updated" if downloaded else ("failed" if failed else info["status"])
    if verbose:
        print(f"🔄 Автообновление: загружено {len(downloaded)} файл(ов), ошибок {len(failed)}")
    return result


def _merge_builtin_package_into_overlay(ov: Path):
    """Дополнить пакеты overlay недостающими файлами из встроенной сборки.

    Иначе пустой __init__.py в overlay/core перекрывает весь встроенный пакет
    core и ломает импорт неизменённых модулей.
    """
    roots = []
    try:
        if getattr(sys, "frozen", False):
            if getattr(sys, "_MEIPASS", None):
                roots.append(Path(sys._MEIPASS))
            exe_dir = Path(sys.executable).resolve().parent
            roots.extend([exe_dir, exe_dir / "_internal"])
    except Exception:
        pass
    try:
        roots.append(Path(__file__).resolve().parent.parent)
    except Exception:
        pass
    copy_exts = {".py", ".pyw", ".json", ".txt", ".md", ".css", ".js", ".html"}
    try:
        top_dirs = [p for p in ov.iterdir() if p.is_dir()]
    except Exception:
        top_dirs = []
    for pkg_dir in top_dirs:
        name = pkg_dir.name
        for root in roots:
            src = root / name
            try:
                if src.is_dir() and any(src.glob("*.py")):
                    for f in src.rglob("*"):
                        try:
                            if not f.is_file() or f.suffix.lower() not in copy_exts:
                                continue
                            rel = f.relative_to(src)
                            dst = pkg_dir / rel
                            if not dst.exists():
                                dst.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(f, dst)
                        except Exception:
                            continue
                    break
            except Exception:
                continue
        try:
            dirs = [pkg_dir] + [d for d in pkg_dir.rglob("*") if d.is_dir()]
            for d in dirs:
                try:
                    if any(d.glob("*.py")) and not (d / "__init__.py").exists():
                        (d / "__init__.py").write_text("", encoding="utf-8")
                except Exception:
                    continue
        except Exception:
            pass


def install_overlay_path() -> Optional[Path]:
    """Добавить overlay в начало sys.path, чтобы обновлённые модули подхватились.

    Вызывать как можно раньше (в начале main.py до импортов core.*).
    Возвращает путь к overlay или None.
    """
    ov = overlay_dir()
    try:
        if not ov.is_dir():
            return None
        manifest = _local_manifest()
        if manifest.get("exe_sig") != _exe_signature():
            reset_overlay()
            return None
        if any(ov.iterdir()):
            _merge_builtin_package_into_overlay(ov)
            ov_str = str(ov)
            if ov_str not in sys.path:
                sys.path.insert(0, ov_str)
            # сброс пакетов, которые уже могли импортироваться из встроенной сборки
            for pkg_dir in ov.iterdir():
                try:
                    if pkg_dir.is_dir() and pkg_dir.name in sys.modules:
                        del sys.modules[pkg_dir.name]
                except Exception:
                    pass
            try:
                import importlib
                importlib.invalidate_caches()
            except Exception:
                pass
            return ov
    except Exception:
        pass
    return None


def reset_overlay() -> bool:
    """Удалить overlay и манифест (откат к встроенным файлам)."""
    try:
        if updates_dir().exists():
            shutil.rmtree(updates_dir(), ignore_errors=True)
        return True
    except Exception:
        return False


def start_background_check(interval_sec: int = 300, on_updated=None) -> Optional[threading.Thread]:
    """Фоновая проверка/загрузка обновлений из GitHub (старт + каждые interval_sec)."""
    if not _enabled():
        return None

    def _loop():
        time.sleep(10)
        while True:
            try:
                res = apply_update(verbose=False)
                if res.get("status") == "updated" and callable(on_updated):
                    try:
                        on_updated(res)
                    except Exception:
                        pass
            except Exception:
                pass
            time.sleep(max(60, int(interval_sec or 300)))

    try:
        t = threading.Thread(target=_loop, name="jarvis-updater", daemon=True)
        t.start()
        return t
    except Exception:
        return None


def update_summary() -> dict:
    local = _local_manifest()
    return {
        "commit": local.get("commit"),
        "overlay_dir": str(overlay_dir()),
        "files": len(local.get("files", {})),
        "has_overlay": overlay_dir().is_dir() and any(overlay_dir().iterdir()) if overlay_dir().is_dir() else False,
        "has_backup": overlay_backup_dir().is_dir(),
        "exe_sig": local.get("exe_sig"),
    }
