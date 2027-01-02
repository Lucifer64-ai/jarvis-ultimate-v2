"""Автономные действия JARVIS: установка программ через winget, загрузка файлов."""

import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Dict, Optional


WINGET_IDS = {
    "steam": "Valve.Steam", "стим": "Valve.Steam", "валв": "Valve.Steam",
    "7zip": "7zip.7zip", "7-zip": "7zip.7zip", "7 zip": "7zip.7zip", "семь зип": "7zip.7zip",
    "vlc": "VideoLAN.VLC", "влс": "VideoLAN.VLC",
    "chrome": "Google.Chrome", "google chrome": "Google.Chrome", "хром": "Google.Chrome",
    "firefox": "Mozilla.Firefox", "файрфокс": "Mozilla.Firefox",
    "telegram": "Telegram.TelegramDesktop", "телеграм": "Telegram.TelegramDesktop",
    "discord": "Discord.Discord", "дискорд": "Discord.Discord",
    "spotify": "Spotify.Spotify", "спотифай": "Spotify.Spotify",
    "opera": "Opera.Opera", "опера": "Opera.Opera",
    "notepad++": "Notepad++.Notepad++", "нотпад плюс": "Notepad++.Notepad++",
    "vscode": "Microsoft.VisualStudioCode", "vs code": "Microsoft.VisualStudioCode",
    "zoom": "Zoom.Zoom", "зум": "Zoom.Zoom",
    "obs": "OBSProject.OBSStudio", "obs studio": "OBSProject.OBSStudio",
    "whatsapp": "WhatsApp.WhatsApp", "ватсап": "WhatsApp.WhatsApp",
    "git": "Git.Git", "гит": "Git.Git",
    "winrar": "RARLab.WinRAR", "винрар": "RARLab.WinRAR",
    "python": "Python.Python.3.12",
}


class SoftwareManager:
    """Установка/загрузка ПО по голосовым/текстовым командам."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

    @staticmethod
    def _winget_path() -> Optional[str]:
        exe = shutil.which("winget") or shutil.which("winget.exe")
        if exe:
            return exe
        candidates = []
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "Microsoft" / "WindowsApps" / "winget.exe")
        for c in candidates:
            try:
                if c.is_file():
                    return str(c)
            except Exception:
                continue
        return None

    @staticmethod
    def _run(args, timeout: int = 600):
        kwargs = {
            "capture_output": True, "text": True, "timeout": timeout,
            "encoding": "utf-8", "errors": "replace",
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        return subprocess.run(args, **kwargs)

    @staticmethod
    def _parse_search_id(output: str, query: str) -> Optional[str]:
        q = str(query or "").lower().strip()
        candidates = []
        for line in str(output or "").splitlines():
            line = line.strip()
            if not line or set(line) <= set("- "):
                continue
            if "Name" in line and "Id" in line:
                continue
            parts = re.split(r"\s{2,}", line)
            if len(parts) >= 2 and re.match(r"^[A-Za-z0-9][\w.\-+]+$", parts[1]):
                candidates.append((parts[0], parts[1]))
        if not candidates:
            return None
        for nm, wid in candidates:
            if q and (q in nm.lower() or q in wid.lower()):
                return wid
        return candidates[0][1]

    def _notify(self, message: str, speak_text: Optional[str] = None):
        try:
            self.logger.info(message)
        except Exception:
            pass
        try:
            notify = getattr(self.brain, "_notify_ui_status", None)
            if callable(notify):
                notify(message)
        except Exception:
            pass
        try:
            if speak_text and not getattr(self.brain, "quiet_mode", False):
                speak = getattr(self.brain, "speak", None)
                if callable(speak):
                    speak(speak_text)
        except Exception:
            pass
        try:
            phone = getattr(self.brain, "notify_phone", None)
            if callable(phone):
                phone("J.A.R.V.I.S.", message, kind="info")
        except Exception:
            pass

    def install_async(self, name: str) -> Dict:
        """Установить программу через winget в фоновом потоке."""
        cleaned = str(name or "").strip().strip(" .!?\"'").lower()
        if not cleaned:
            return {"status": "error", "message": "Укажите название программы"}
        exe = self._winget_path()
        if not exe:
            return {
                "status": "error",
                "message": "winget не найден в Windows. Скачайте программу вручную или дайте прямую ссылку: «скачай https://...»",
            }
        winget_id = WINGET_IDS.get(cleaned)
        if not winget_id and cleaned.endswith(".exe"):
            winget_id = WINGET_IDS.get(cleaned[:-4])
        if not winget_id:
            try:
                r = self._run([
                    exe, "search", "--name", cleaned, "--source", "winget",
                    "--accept-source-agreements", "--disable-interactivity",
                ], timeout=60)
                winget_id = self._parse_search_id(r.stdout or "", cleaned)
            except Exception as e:
                return {"status": "error", "message": f"Поиск в winget не удался: {e}"}
            if not winget_id:
                return {
                    "status": "error",
                    "message": f"Не нашёл «{name}» в winget. Уточните название или скажите «скачай https://ссылка».",
                }

        def _worker():
            try:
                r = self._run([
                    exe, "install", "--id", winget_id, "--exact", "--silent",
                    "--accept-package-agreements", "--accept-source-agreements",
                    "--disable-interactivity",
                ], timeout=900)
                combined = ((r.stdout or "") + "\n" + (r.stderr or "")).lower()
                ok = r.returncode == 0 or "already installed" in combined or "уже установлено" in combined
                if ok:
                    msg = f"Установка «{name}» ({winget_id}) завершена."
                    self._notify(msg, f"Сэр, установка {name} завершена.")
                else:
                    tail = " | ".join(
                        line.strip() for line in (r.stderr or r.stdout or "").strip().splitlines()[-3:]
                    )
                    msg = f"Не удалось установить «{name}» ({winget_id}). {tail}".strip()
                    self._notify(msg)
            except Exception as e:
                self._notify(f"Ошибка установки «{name}»: {e}")

        threading.Thread(target=_worker, name=f"winget-{cleaned[:16]}", daemon=True).start()
        return {
            "status": "ok",
            "message": f"Запустил установку «{name}» через winget ({winget_id}) в фоне. Сообщу, когда закончится.",
        }

    def download_url_async(self, url: str, filename: Optional[str] = None) -> Dict:
        """Скачать файл по прямой ссылке в папку Загрузки (в фоне)."""
        url = str(url or "").strip()
        if not url.lower().startswith(("http://", "https://")):
            return {"status": "error", "message": "Некорректная ссылка"}

        def _worker():
            try:
                from urllib.parse import urlparse, unquote
                downloads = Path.home() / "Downloads"
                downloads.mkdir(parents=True, exist_ok=True)
                name = filename
                if not name:
                    path_part = urlparse(url).path
                    name = unquote(Path(path_part).name) or f"download_{int(time.time())}"
                    if "." not in name:
                        name += ".bin"
                dest = downloads / name
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 JARVIS"})
                with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
                    while True:
                        chunk = resp.read(1024 * 256)
                        if not chunk:
                            break
                        f.write(chunk)
                size = dest.stat().st_size
                if size <= 0:
                    raise RuntimeError("скачан пустой файл")
                self._notify(
                    f"Файл скачан: {dest} ({size / (1024 * 1024):.1f} МБ). "
                    "Запустить установщик можно вручную из папки Загрузки."
                )
            except Exception as e:
                self._notify(f"Не удалось скачать файл: {e}")

        threading.Thread(target=_worker, name="jarvis-download", daemon=True).start()
        return {"status": "ok", "message": f"Скачиваю файл в папку «Загрузки» в фоне: {url}"}
