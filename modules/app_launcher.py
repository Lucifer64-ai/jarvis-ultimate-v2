"""
App Launcher - Запуск приложений по голосовым командам JARVIS.

Надёжно находит приложения Windows (PATH, App Paths реестра, типовые пути
установки, ярлыки меню «Пуск») и не рапортует об успехе, если приложение
фактически не найдено/не запущено.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Dict, List, Optional, Tuple


class AppLauncher:
    """Запуск приложений по голосовым командам."""

    _ALIASES = {
        "браузер": ["chrome", "google chrome", "msedge", "microsoft edge", "firefox", "yandex", "opera", "brave"],
        "хром": ["chrome", "google chrome"],
        "яндекс": ["yandex", "yandex browser", "browser"],
        "edge": ["msedge", "microsoft edge"],
        "телеграм": ["telegram"],
        "телеграмм": ["telegram"],
        "стим": ["steam"],
        "спотифай": ["spotify"],
        "ватсап": ["whatsapp"],
        "ворд": ["word", "winword"],
        "эксель": ["excel"],
        "зум": ["zoom"],
        "проводник": ["explorer", "file explorer"],
        "блокнот": ["notepad"],
        "калькулятор": ["calculator", "calc"],
        "настройки": ["settings"],
        "диспетчер задач": ["task manager"],
        "фотографии": ["photos"],
        "магазин": ["microsoft store", "store"],
        "почта": ["mail", "outlook"],
        "календарь": ["calendar", "outlook"],
        "терминал": ["terminal", "windows terminal", "cmd"],
        "командная строка": ["command prompt", "cmd"],
        "рисование": ["paint"],
        "paint": ["paint"],
        "фотошоп": ["photoshop", "adobe photoshop"],
        "файрфокс": ["firefox"],
        "опера": ["opera"],
        "стим": ["steam"],
        "зум": ["zoom"],
        "тимс": ["teams", "microsoft teams"],
        "скайп": ["skype"],
        "тг": ["telegram"],
    }

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger
        self.apps_file = Path("data/apps.json")
        self.apps_file.parent.mkdir(exist_ok=True)
        self.apps: Dict[str, str] = self._load_apps()
        self.discovered: Dict[str, str] = {}

    def _default_apps(self) -> Dict[str, str]:
        return {
            "блокнот": "notepad.exe",
            "notepad": "notepad.exe",
            "калькулятор": "calc.exe",
            "calculator": "calc.exe",
            "проводник": "explorer.exe",
            "браузер": "chrome.exe",
            "хром": "chrome.exe",
            "яндекс": "browser.exe",
            "edge": "msedge.exe",
            "терминал": "cmd.exe",
            "командная строка": "cmd.exe",
            "powershell": "powershell.exe",
            "настройки": "ms-settings:",
            "диспетчер задач": "taskmgr.exe",
            "paint": "mspaint.exe",
            "рисование": "mspaint.exe",
            "фотографии": "ms-photos:",
            "магазин": "ms-windows-store:",
            "почта": "outlookmail:",
            "календарь": "outlookcal:",
            "youtube": "https://youtube.com",
            "ютуб": "https://youtube.com",
            "гугл": "https://google.com",
            "google": "https://google.com",
            "github": "https://github.com",
            "телеграм": "telegram.exe",
            "telegram": "telegram.exe",
            "discord": "discord.exe",
            "спотифай": "spotify.exe",
            "spotify": "spotify.exe",
            "vlc": "vlc.exe",
            "стим": "steam.exe",
            "steam": "steam.exe",
            "word": "winword.exe",
            "ворд": "winword.exe",
            "excel": "excel.exe",
            "эксель": "excel.exe",
            "zoom": "zoom.exe",
            "зум": "zoom.exe",
            "obs": "obs64.exe",
            "whatsapp": "whatsapp.exe",
            "ватсап": "whatsapp.exe",
        }

    def _load_apps(self) -> Dict[str, str]:
        """Загрузка списка приложений (с объединением стандартных значений)."""
        apps = self._default_apps()
        if self.apps_file.exists():
            try:
                loaded = json.loads(self.apps_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    for k, v in loaded.items():
                        if str(k).strip() and v:
                            apps[str(k).strip().lower()] = str(v)
            except Exception as e:
                try:
                    self.logger.warning(f"Не удалось прочитать {self.apps_file}: {e}")
                except Exception:
                    pass
        return apps

    def _save_apps(self):
        """Сохранение списка приложений."""
        with open(self.apps_file, 'w', encoding='utf-8') as f:
            json.dump(self.apps, f, ensure_ascii=False, indent=2)

    def _clean_app_name(self, app_name: str) -> str:
        """Убрать из фразы команды лишние слова: «Джарвис, запусти программу браузер» → «браузер»."""
        name = (app_name or "").lower().strip()
        prefixes = (
            "джарвис", "jarvis", "пожалуйста", "запусти", "открой", "включи",
            "программу", "приложение", "игру",
        )
        changed = True
        while changed:
            changed = False
            for p in prefixes:
                if name == p:
                    name = ""
                    changed = True
                elif name.startswith(p + " ") or name.startswith(p + ",") or name.startswith(p + ":") \
                        or name.startswith(p + "."):
                    name = name[len(p) + 1:].strip()
                    changed = True
        return name.strip(" ,.!?:")

    @staticmethod
    def _expand_path(value: str) -> str:
        text = str(value or "").strip().strip('"')
        if not text:
            return ""

        def _repl(match):
            return os.environ.get(match.group(1), match.group(0))

        text = re.sub(r"%([A-Za-z0-9_()]+)%", _repl, text)
        try:
            text = os.path.expandvars(os.path.expanduser(text))
        except Exception:
            pass
        return text

    @staticmethod
    def _env_any(*names: str) -> str:
        for name in names:
            value = os.environ.get(name)
            if value:
                return value
        return ""

    @staticmethod
    def _known_windows_paths(name: str) -> List[str]:
        low = Path(name).name.lower()
        if low.endswith(".exe"):
            low = low[:-4]
        pf = AppLauncher._env_any("ProgramFiles", "PROGRAMFILES") or r"C:\Program Files"
        pf86 = AppLauncher._env_any("ProgramFiles(x86)", "PROGRAMFILES(X86)", "programfiles(x86)") or r"C:\Program Files (x86)"
        local = AppLauncher._env_any("LOCALAPPDATA", "LocalAppData")
        roaming = AppLauncher._env_any("APPDATA", "AppData")
        out: List[str] = []

        def add(*parts):
            if parts and all(parts):
                out.append(os.path.join(*parts))

        if low in ("chrome", "google chrome", "googlechrome"):
            for base in (pf, pf86, local):
                add(base, "Google", "Chrome", "Application", "chrome.exe")
        elif low in ("msedge", "edge", "microsoft edge"):
            for base in (pf86, pf, local):
                add(base, "Microsoft", "Edge", "Application", "msedge.exe")
        elif low in ("firefox", "mozilla firefox"):
            for base in (pf, pf86, local):
                add(base, "Mozilla Firefox", "firefox.exe")
        elif low in ("browser", "yandex", "yandexbrowser", "яндекс"):
            for base in (local, pf, pf86):
                add(base, "Yandex", "YandexBrowser", "Application", "browser.exe")
        elif low in ("telegram", "telegram desktop"):
            for base in (roaming, local, pf, pf86):
                add(base, "Telegram Desktop", "Telegram.exe")
        elif low == "discord":
            add(local, "Discord", "Discord.exe")
            if local:
                try:
                    for p in sorted(Path(local, "Discord").glob("app-*/Discord.exe"), reverse=True):
                        out.append(str(p))
                except Exception:
                    pass
        elif low == "spotify":
            for base in (roaming, local):
                add(base, "Spotify", "Spotify.exe")
        elif low == "vlc":
            for base in (pf, pf86):
                add(base, "VideoLAN", "VLC", "vlc.exe")
        elif low in ("steam", "стим"):
            for base in (pf86, pf):
                add(base, "Steam", "steam.exe")
        elif low in ("winword", "word"):
            for base in (pf, pf86):
                add(base, "Microsoft Office", "root", "Office16", "WINWORD.EXE")
                add(base, "Microsoft Office", "Office16", "WINWORD.EXE")
        elif low in ("excel",):
            for base in (pf, pf86):
                add(base, "Microsoft Office", "root", "Office16", "EXCEL.EXE")
                add(base, "Microsoft Office", "Office16", "EXCEL.EXE")
        elif low in ("zoom", "zoom.exe"):
            for base in (local, roaming):
                add(base, "Zoom", "bin", "Zoom.exe")
        elif low in ("obs", "obs64", "obs studio"):
            for base in (pf, pf86):
                add(base, "obs-studio", "bin", "64bit", "obs64.exe")
        return out

    def _lookup_app_paths_registry(self, name: str) -> Optional[str]:
        """Найти exe через реестр Windows App Paths (Chrome, Edge, Office и др.)."""
        if os.name != "nt":
            return None
        try:
            import winreg
        except Exception:
            return None
        names = [name]
        if not name.lower().endswith(".exe"):
            names.append(name + ".exe")
        roots = [winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE]
        for root in roots:
            for exe_name in names:
                for prefix in (
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
                    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths",
                ):
                    try:
                        with winreg.OpenKey(root, prefix + "\\" + exe_name) as key:
                            value, _ = winreg.QueryValueEx(key, "")
                            value = AppLauncher._expand_path(str(value or ""))
                            if value and os.path.isfile(value):
                                return value
                    except Exception:
                        continue
        return None

    def _find_start_menu_shortcut(self, names: List[str]) -> Optional[str]:
        """Поиск ярлыка приложения в меню «Пуск» (Windows)."""
        if os.name != "nt":
            return None
        bases = []
        for env_key in ("APPDATA", "PROGRAMDATA", "LOCALAPPDATA"):
            base = self._env_any(env_key, env_key.lower())
            if base:
                bases.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
        tokens: List[str] = []
        for raw in names:
            cleaned = self._clean_app_name(str(raw or ""))
            if not cleaned:
                continue
            tokens.append(Path(cleaned).stem.lower())
            tokens.extend(self._ALIASES.get(cleaned.lower(), []))
        tokens = [t for t in dict.fromkeys(tokens) if t and len(t) >= 3]
        if not tokens:
            return None
        best = None
        for base in bases:
            try:
                links = list(base.rglob("*.lnk"))
            except Exception:
                continue
            for lnk in links:
                stem = lnk.stem.lower()
                for idx, token in enumerate(tokens):
                    if stem == token:
                        return str(lnk)
                    if token in stem:
                        score = (idx, len(stem))
                        if best is None or score < best[0]:
                            best = (score, str(lnk))
        return best[1] if best else None

    def _resolve_launch_target(self, app_path: str, app_key: str = "") -> Optional[Tuple[str, object]]:
        """Определить способ запуска: (kind, target) или None, если не найдено."""
        raw = str(app_path or "").strip()
        if not raw:
            return None
        low = raw.lower()
        if low.startswith(("http://", "https://")):
            return ("url", raw)
        if low.startswith(("ms-", "shell:", "mailto:")):
            return ("protocol", raw)

        expanded = self._expand_path(raw)
        try:
            p = Path(expanded)
            if p.is_file():
                ext = p.suffix.lower()
                if ext in (".exe", ".com"):
                    return ("exe", str(p))
                if ext in (".bat", ".cmd"):
                    return ("shell_file", str(p))
                return ("shell_file", str(p))  # .lnk, .url, документы — через ShellExecute
            if p.is_dir():
                return ("folder", str(p))
        except Exception:
            pass

        # Путь с аргументами: "C:\...\Update.exe --processStart ..."
        tokens = []
        try:
            tokens = shlex.split(expanded, posix=False)
        except Exception:
            tokens = []
        if tokens and len(tokens) > 1:
            first = self._expand_path(tokens[0].strip('"'))
            try:
                if Path(first).is_file():
                    return ("exe_args", [first] + [str(t).strip('"') for t in tokens[1:]])
            except Exception:
                pass

        bare = (tokens[0].strip('"') if tokens else expanded.strip()).strip()
        if not bare:
            return None
        if os.path.sep in bare or (os.altsep and os.altsep in bare):
            return None  # путь указан, но файла нет

        found = shutil.which(bare)
        if found:
            return ("exe", found)

        reg = self._lookup_app_paths_registry(bare)
        if reg:
            return ("exe", reg)

        for cand in self._known_windows_paths(bare):
            try:
                if os.path.isfile(cand):
                    return ("exe", cand)
            except Exception:
                continue

        lnk = self._find_start_menu_shortcut([app_key, bare])
        if lnk:
            return ("lnk", lnk)
        return None

    def _spawn(self, cmd: List[str], cwd: Optional[str] = None):
        kwargs = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
        }
        if cwd:
            kwargs["cwd"] = cwd
        if os.name == "nt":
            try:
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            except Exception:
                pass
        return subprocess.Popen(cmd, **kwargs)

    def _launch_resolved(self, kind: str, target) -> None:
        if kind == "exe":
            self._spawn([str(target)])
            return
        if kind == "exe_args":
            cmd = [str(x) for x in target]
            cwd = str(Path(cmd[0]).parent) if cmd else None
            self._spawn(cmd, cwd=cwd)
            return
        if kind == "folder":
            if os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                self._spawn(["xdg-open", str(target)])
            return
        if kind in ("shell_file", "lnk", "url", "protocol"):
            if os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            elif kind == "url":
                if not webbrowser.open(str(target)):
                    raise RuntimeError("Не удалось открыть браузер")
            else:
                self._spawn(["xdg-open", str(target)])
            return
        raise RuntimeError(f"Неизвестный тип запуска: {kind}")

    def can_launch(self, name: str) -> bool:
        """Можно ли запустить приложение по имени (в списке или среди установленных)."""
        cleaned = self._clean_app_name(name)
        if not cleaned:
            return False
        if cleaned in self.apps or any(k in cleaned for k in self.apps if len(k) >= 3):
            return True
        try:
            if self._resolve_launch_target(cleaned, cleaned) is not None:
                return True
            if not cleaned.lower().endswith(".exe"):
                return self._resolve_launch_target(cleaned + ".exe", cleaned) is not None
        except Exception:
            pass
        return False

    def find_installed(self, name: str) -> Optional[str]:
        """Найти установленное приложение по имени (PATH/реестр/типовые пути/меню Пуск)."""
        cleaned = self._clean_app_name(name) or str(name or "").strip().lower()
        if not cleaned:
            return None
        for cand in (cleaned, cleaned if cleaned.lower().endswith(".exe") else cleaned + ".exe"):
            try:
                found = shutil.which(cand)
                if found:
                    return found
                reg = self._lookup_app_paths_registry(cand)
                if reg:
                    return reg
            except Exception:
                pass
        for cand in self._known_windows_paths(cleaned):
            if os.path.isfile(cand):
                return cand
        lnk = self._find_start_menu_shortcut([cleaned])
        return lnk

    def discover_installed_apps(self) -> Dict:
        """Просканировать ярлыки меню «Пуск» и запомнить найденные приложения."""
        self.discovered = {}
        if os.name == "nt":
            bases = []
            for env_key in ("APPDATA", "PROGRAMDATA"):
                base = self._env_any(env_key, env_key.lower())
                if base:
                    bases.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
            for base in bases:
                try:
                    for lnk in base.rglob("*.lnk"):
                        key = lnk.stem.strip().lower()
                        if key and key not in self.discovered:
                            self.discovered[key] = str(lnk)
                except Exception:
                    continue
        return {
            "status": "ok",
            "count": len(self.discovered),
            "apps": sorted(self.discovered.keys()),
            "message": f"Найдено установленных приложений: {len(self.discovered)}. Скажите «запусти <название>».",
        }

    def _desktop_dirs(self) -> List[Path]:
        """Каталоги рабочего стола пользователя (включая OneDrive и общий рабочий стол)."""
        dirs = []
        try:
            home = Path.home()
            dirs.extend([home / "Desktop", home / "Рабочий стол"])
        except Exception:
            pass
        for env_name in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
            base = os.environ.get(env_name)
            if base:
                dirs.extend([Path(base) / "Desktop", Path(base) / "Рабочий стол"])
        pub = os.environ.get("PUBLIC")
        if pub:
            dirs.append(Path(pub) / "Desktop")
        out = []
        seen = set()
        for d in dirs:
            try:
                if d.is_dir():
                    key = str(d.resolve()).lower()
                    if key not in seen:
                        seen.add(key)
                        out.append(d)
            except Exception:
                continue
        return out

    def scan_desktop_apps(self) -> Dict:
        """Просканировать рабочий стол, запомнить ярлыки/приложения и сохранить в apps.json."""
        found: Dict[str, str] = {}
        exts = {".lnk", ".url", ".exe", ".bat", ".cmd"}
        for d in self._desktop_dirs():
            try:
                for f in sorted(d.iterdir()):
                    try:
                        if not f.is_file() or f.suffix.lower() not in exts:
                            continue
                    except Exception:
                        continue
                    name = f.stem.strip().lower()
                    if name and name not in found:
                        found[name] = str(f)
            except Exception:
                continue
        if not found:
            return {
                "status": "error",
                "message": "На рабочем столе не найдено ярлыков или приложений для сохранения",
            }
        added = []
        updated = []
        for name, path in found.items():
            if name in self.apps:
                if self.apps[name] != path:
                    self.apps[name] = path
                    updated.append(name)
            else:
                self.apps[name] = path
                added.append(name)
        try:
            self._save_apps()
        except Exception as e:
            try:
                self.logger.warning(f"Не удалось сохранить apps.json: {e}")
            except Exception:
                pass
        names = sorted(found.keys())
        preview = ", ".join(names[:15]) + ("…" if len(names) > 15 else "")
        return {
            "status": "ok",
            "message": (
                f"Просканировал рабочий стол: найдено приложений — {len(found)} "
                f"(добавлено {len(added)}, обновлено {len(updated)}).\nСохранено: {preview}"
            ),
            "count": len(found),
            "added": added,
            "updated": updated,
            "apps": names,
        }

    def close_app(self, name: str) -> Dict:
        """Закрыть запущенное приложение из списка (или браузер)."""
        cleaned = self._clean_app_name(name) or str(name or "").strip().lower()
        if not cleaned:
            return {"status": "not_found"}
        app_path = self.apps.get(cleaned)
        if not app_path:
            matches = [k for k in self.apps if k in cleaned or cleaned in k]
            if matches:
                app_path = self.apps[max(matches, key=len)]
        exe_names = set()
        if app_path:
            base = Path(self._expand_path(str(app_path))).name.lower()
            if base.endswith(".exe"):
                exe_names.add(base)
        exe_names.add(cleaned if cleaned.endswith(".exe") else cleaned + ".exe")
        browsers = {"chrome.exe", "msedge.exe", "firefox.exe", "browser.exe", "opera.exe", "brave.exe"}
        if cleaned in ("браузер", "browser", "хром", "edge") or (app_path and Path(str(app_path)).name.lower() in browsers):
            exe_names.update(browsers)
        try:
            import psutil
        except Exception:
            return {"status": "error", "message": "psutil недоступен"}
        killed = []
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                pname = (proc.info.get("name") or "").lower()
                if pname in exe_names:
                    proc.terminate()
                    killed.append(pname)
            except Exception:
                continue
        if killed:
            return {"status": "ok", "message": f"Закрываю {cleaned} ({len(killed)} проц.)"}
        if app_path or cleaned in self.apps:
            return {"status": "ok", "message": f"{cleaned} сейчас не запущено"}
        return {"status": "not_found"}

    def launch(self, app_name: str) -> Dict:
        """Запуск приложения."""
        app_name_lower = app_name.lower().strip()

        target = None
        app_path = None
        if app_name_lower in self.apps:
            target = app_name_lower
            app_path = self.apps[target]
        else:
            cleaned = self._clean_app_name(app_name)
            if cleaned in self.apps:
                target = cleaned
                app_path = self.apps[target]
            elif cleaned:
                matches = [k for k in self.apps if k in cleaned or cleaned in k]
                if matches:
                    target = max(matches, key=len)
                    app_path = self.apps[target]

        resolved = None
        if app_path is None:
            cleaned = self._clean_app_name(app_name) or app_name_lower
            if cleaned:
                resolved = self._resolve_launch_target(cleaned, cleaned)
                if resolved is None and not cleaned.lower().endswith(".exe"):
                    resolved = self._resolve_launch_target(cleaned + ".exe", cleaned)
                if resolved is not None:
                    target = cleaned
                    app_path = cleaned

        if target is None or (app_path is None and resolved is None):
            return {
                "status": "error",
                "message": f"Приложение '{app_name}' не найдено. Скажите 'добавь приложение {app_name}'"
            }

        if resolved is None:
            resolved = self._resolve_launch_target(str(app_path), target)
        # Если Chrome не установлен — пробуем Edge/Firefox/Yandex, затем браузер по умолчанию
        if resolved is None and str(app_path).lower() in ("chrome.exe", "chrome"):
            for alt in ("msedge.exe", "firefox.exe", "browser.exe"):
                resolved = self._resolve_launch_target(alt, target)
                if resolved is not None:
                    break
        if resolved is None and target in ("браузер", "хром", "browser"):
            resolved = ("url", "https://www.google.com")

        if resolved is None:
            self.logger.warning(
                f"Приложение не найдено: {target} -> {app_path}"
            )
            return {
                "status": "error",
                "message": (
                    f"Не удалось найти «{target}» ({app_path}). "
                    "Проверьте, что приложение установлено, или добавьте его путь."
                )
            }

        kind, resolved_target = resolved
        try:
            self.logger.info(f"Запуск {target}: {app_path} -> {kind}: {resolved_target}")
            self._launch_resolved(kind, resolved_target)
            if kind in ("url", "protocol", "folder", "shell_file", "lnk"):
                return {"status": "ok", "message": f"Открываю {target}..."}
            return {"status": "ok", "message": f"Запускаю {target}..."}
        except Exception as e:
            self.logger.error(f"Ошибка запуска {target} ({app_path}): {e}")
            return {"status": "error", "message": f"Не удалось запустить {target}: {e}"}

    def open_path(self, path_text: str) -> Dict:
        """Открыть файл, папку, ярлык или URL по указанному пути."""
        raw = str(path_text or "").strip().strip('"')
        if not raw:
            return {"status": "error", "message": "Укажите путь или ссылку"}
        if re.match(r"^[a-z0-9][a-z0-9.\-]+\.[a-z]{2,}(?:[/:?#].*)?$", raw.lower(), re.IGNORECASE):
            raw = "https://" + raw
        if raw.lower().startswith(("http://", "https://")):
            try:
                self._launch_resolved("url", raw)
                return {"status": "ok", "message": f"Открываю ссылку: {raw}"}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        expanded = self._expand_path(raw)
        try:
            p = Path(expanded)
            if p.exists():
                if p.is_dir():
                    self._launch_resolved("folder", str(p))
                else:
                    resolved = self._resolve_launch_target(str(p), "path")
                    if resolved is None:
                        resolved = ("shell_file", str(p))
                    self._launch_resolved(*resolved)
                return {"status": "ok", "message": f"Открываю: {p}"}
        except Exception as e:
            return {"status": "error", "message": f"Не удалось открыть: {e}"}
        return self.launch(expanded)

    def add_app(self, name: str, path: str) -> Dict:
        """Добавить новое приложение."""
        name_lower = name.lower().strip()
        self.apps[name_lower] = path
        self._save_apps()

        self.logger.info(f"Добавлено приложение: {name} → {path}")
        return {"status": "ok", "message": f"Приложение '{name}' добавлено"}

    def remove_app(self, name: str) -> Dict:
        """Удалить приложение."""
        name_lower = name.lower().strip()

        if name_lower in self.apps:
            del self.apps[name_lower]
            self._save_apps()
            return {"status": "ok", "message": f"Приложение '{name}' удалено"}

        return {"status": "error", "message": f"Приложение '{name}' не найдено"}

    def list_apps(self) -> Dict:
        """Список всех приложений."""
        apps_list = [f"• {name}" for name in sorted(self.apps.keys())]
        return {
            "status": "ok",
            "message": f"Всего {len(self.apps)} приложений:\n" + "\n".join(apps_list[:20]) + ("\n..." if len(apps_list) > 20 else "")
        }

    def get_apps_count(self) -> int:
        """Количество приложений."""
        return len(self.apps)
