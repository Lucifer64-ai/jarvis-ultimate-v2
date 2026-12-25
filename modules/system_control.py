"""
JARVIS System Control Module - Полное управление компьютером
Консолидирует все системные операции в один модуль с расширенными возможностями
"""

import os
import sys
import ctypes
import subprocess
import threading
import time
import platform
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

try:
    import win32gui
    import win32con
    import win32api
    import win32process
    WIN32_AVAILABLE = True
except ImportError:
    WIN32_AVAILABLE = False

try:
    import screen_brightness_control as sbc
    BRIGHTNESS_AVAILABLE = True
except ImportError:
    BRIGHTNESS_AVAILABLE = False

try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    PYCAW_AVAILABLE = True
except ImportError:
    PYCAW_AVAILABLE = False


class SystemControlModule:
    """Полное управление компьютером: питание, окна, процессы, сеть, аудио, дисплей, файлы."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

    # ==================== ПИТАНИЕ И СИСТЕМА ====================

    def shutdown(self, delay: int = 60, force: bool = False) -> Dict:
        """Выключение компьютера."""
        try:
            if platform.system() == "Windows":
                cmd = ["shutdown", "/s", "/t", str(delay)]
                if force:
                    cmd.append("/f")
                subprocess.run(cmd, check=True)
                return {"status": "ok", "message": f"Выключение через {delay} сек."}
            elif platform.system() == "Darwin":
                subprocess.run(["sudo", "shutdown", "-h", f"+{delay//60}"], check=True)
                return {"status": "ok", "message": f"Выключение через {delay//60} мин."}
            else:
                subprocess.run(["shutdown", "-h", f"+{delay//60}"], check=True)
                return {"status": "ok", "message": f"Выключение через {delay//60} мин."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def restart(self, delay: int = 60, force: bool = False) -> Dict:
        """Перезагрузка компьютера."""
        try:
            if platform.system() == "Windows":
                cmd = ["shutdown", "/r", "/t", str(delay)]
                if force:
                    cmd.append("/f")
                subprocess.run(cmd, check=True)
                return {"status": "ok", "message": f"Перезагрузка через {delay} сек."}
            elif platform.system() == "Darwin":
                subprocess.run(["sudo", "shutdown", "-r", f"+{delay//60}"], check=True)
                return {"status": "ok", "message": f"Перезагрузка через {delay//60} мин."}
            else:
                subprocess.run(["shutdown", "-r", f"+{delay//60}"], check=True)
                return {"status": "ok", "message": f"Перезагрузка через {delay//60} мин."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def cancel_shutdown(self) -> Dict:
        """Отмена выключения/перезагрузки."""
        try:
            if platform.system() == "Windows":
                subprocess.run(["shutdown", "/a"], check=True)
            else:
                subprocess.run(["shutdown", "-c"], check=True)
            return {"status": "ok", "message": "Выключение отменено"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def lock_screen(self) -> Dict:
        """Блокировка экрана."""
        try:
            if platform.system() == "Windows":
                ctypes.windll.user32.LockWorkStation()
            elif platform.system() == "Darwin":
                subprocess.run(["pmset", "displaysleepnow"], check=True)
            else:
                subprocess.run(["gnome-screensaver-command", "-l"], check=True)
            return {"status": "ok", "message": "Экран заблокирован"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def sleep(self) -> Dict:
        """Спящий режим."""
        try:
            if platform.system() == "Windows":
                subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], check=True)
            elif platform.system() == "Darwin":
                subprocess.run(["pmset", "sleepnow"], check=True)
            else:
                subprocess.run(["systemctl", "suspend"], check=True)
            return {"status": "ok", "message": "Переход в спящий режим"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def hibernate(self) -> Dict:
        """Гибернация."""
        try:
            if platform.system() == "Windows":
                subprocess.run(["shutdown", "/h"], check=True)
            elif platform.system() == "Darwin":
                subprocess.run(["pmset", "hibernatemode", "25"], check=True)
                subprocess.run(["pmset", "sleepnow"], check=True)
            else:
                subprocess.run(["systemctl", "hibernate"], check=True)
            return {"status": "ok", "message": "Переход в гибернацию"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def logoff(self) -> Dict:
        """Выход из системы."""
        try:
            if platform.system() == "Windows":
                subprocess.run(["shutdown", "/l"], check=True)
            elif platform.system() == "Darwin":
                subprocess.run(["osascript", "-e", 'tell app "System Events" to log out'], check=True)
            else:
                subprocess.run(["gnome-session-quit", "--logout", "--no-prompt"], check=True)
            return {"status": "ok", "message": "Выход из системы"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def abort_shutdown(self) -> Dict:
        """Аварийная остановка ( немедленное выключение )."""
        try:
            if platform.system() == "Windows":
                subprocess.run(["shutdown", "/s", "/t", "0", "/f"], check=True)
            else:
                subprocess.run(["shutdown", "-h", "now"], check=True)
            return {"status": "ok", "message": "Немедленное выключение"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== УПРАВЛЕНИЕ ОКНАМИ ====================

    def list_windows(self) -> Dict:
        """Список всех видимых окон."""
        windows = []
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        if WIN32_AVAILABLE:
            def callback(hwnd, results):
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if title:
                        _, pid = win32process.GetWindowThreadProcessId(hwnd)
                        try:
                            proc = psutil.Process(pid)
                            proc_name = proc.name()
                        except:
                            proc_name = "unknown"
                        rect = win32gui.GetWindowRect(hwnd)
                        results.append({
                            "hwnd": hwnd,
                            "title": title,
                            "pid": pid,
                            "process": proc_name,
                            "rect": {"left": rect[0], "top": rect[1], "right": rect[2], "bottom": rect[3]},
                            "width": rect[2] - rect[0],
                            "height": rect[3] - rect[1]
                        })
            win32gui.EnumWindows(callback, windows)
        return {"status": "ok", "count": len(windows), "windows": windows}

    def minimize_all(self) -> Dict:
        """Свернуть все окна (Win+D)."""
        try:
            if PYAUTOGUI_AVAILABLE:
                pyautogui.hotkey('win', 'd')
            elif WIN32_AVAILABLE:
                win32gui.SendMessage(0xFFFF, win32con.WM_SYSCOMMAND, win32con.SC_MINIMIZE, 0)
            return {"status": "ok", "message": "Все окна свернуты"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def show_desktop(self) -> Dict:
        """Показать рабочий стол."""
        return self.minimize_all()

    def minimize_window(self, title: str) -> Dict:
        """Свернуть окно по заголовку."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            def callback(hwnd, target):
                if win32gui.IsWindowVisible(hwnd):
                    if target.lower() in win32gui.GetWindowText(hwnd).lower():
                        win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
                        return True
                return False
            win32gui.EnumWindows(lambda hwnd, _: callback(hwnd, title), None)
            return {"status": "ok", "message": f"Окно '{title}' свернуто"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def maximize_window(self, title: str) -> Dict:
        """Развернуть окно на весь экран."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            def callback(hwnd, target):
                if win32gui.IsWindowVisible(hwnd):
                    if target.lower() in win32gui.GetWindowText(hwnd).lower():
                        win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
                        return True
                return False
            win32gui.EnumWindows(lambda hwnd, _: callback(hwnd, title), None)
            return {"status": "ok", "message": f"Окно '{title}' развернуто"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def close_window(self, title: str) -> Dict:
        """Закрыть окно по заголовку."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            def callback(hwnd, target):
                if win32gui.IsWindowVisible(hwnd):
                    if target.lower() in win32gui.GetWindowText(hwnd).lower():
                        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
                        return True
                return False
            win32gui.EnumWindows(lambda hwnd, _: callback(hwnd, title), None)
            return {"status": "ok", "message": f"Окно '{title}' закрыто"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def set_window_topmost(self, title: str, topmost: bool = True) -> Dict:
        """Поверх всех окон / нормальный режим."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            def callback(hwnd, target):
                if win32gui.IsWindowVisible(hwnd):
                    if target.lower() in win32gui.GetWindowText(hwnd).lower():
                        win32gui.SetWindowPos(
                            hwnd,
                            win32con.HWND_TOPMOST if topmost else win32con.HWND_NOTOPMOST,
                            0, 0, 0, 0,
                            win32con.SWP_NOMOVE | win32con.SWP_NOSIZE
                        )
                        return True
                return False
            win32gui.EnumWindows(lambda hwnd, _: callback(hwnd, title), None)
            return {"status": "ok", "message": f"Окно '{title}' {'поверх всех' if topmost else 'нормальное'}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def move_window(self, title: str, x: int, y: int, width: int = None, height: int = None) -> Dict:
        """Переместить/изменить размер окна."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            def callback(hwnd, target):
                if win32gui.IsWindowVisible(hwnd):
                    if target.lower() in win32gui.GetWindowText(hwnd).lower():
                        rect = win32gui.GetWindowRect(hwnd)
                        w = width or (rect[2] - rect[0])
                        h = height or (rect[3] - rect[1])
                        win32gui.MoveWindow(hwnd, x, y, w, h, True)
                        return True
                return False
            win32gui.EnumWindows(lambda hwnd, _: callback(hwnd, title), None)
            return {"status": "ok", "message": f"Окно '{title}' перемещено в ({x}, {y})"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_foreground_window(self) -> Dict:
        """Получить текущее активное окно."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            hwnd = win32gui.GetForegroundWindow()
            title = win32gui.GetWindowText(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            rect = win32gui.GetWindowRect(hwnd)
            return {
                "status": "ok",
                "hwnd": hwnd,
                "title": title,
                "pid": pid,
                "rect": {"left": rect[0], "top": rect[1], "right": rect[2], "bottom": rect[3]}
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== УПРАВЛЕНИЕ ПРОЦЕССАМИ ====================

    def list_processes(self, limit: int = 50, sort_by: str = "cpu") -> Dict:
        """Список процессов с сортировкой."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'memory_info', 'status', 'create_time', 'username']):
                try:
                    info = proc.info
                    processes.append({
                        "pid": info['pid'],
                        "name": info['name'],
                        "cpu": round(info['cpu_percent'] or 0, 1),
                        "memory_percent": round(info['memory_percent'] or 0, 1),
                        "memory_mb": round(info['memory_info'].rss / 1024 / 1024, 1) if info['memory_info'] else 0,
                        "status": info['status'],
                        "username": info['username'] or "N/A",
                        "create_time": info['create_time']
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            if sort_by == "cpu":
                processes.sort(key=lambda x: x['cpu'], reverse=True)
            elif sort_by == "memory":
                processes.sort(key=lambda x: x['memory_mb'], reverse=True)
            elif sort_by == "name":
                processes.sort(key=lambda x: x['name'].lower())

            return {"status": "ok", "count": len(processes), "processes": processes[:limit]}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def kill_process(self, identifier: str, by_name: bool = True) -> Dict:
        """Завершить процесс по имени или PID."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            killed = []
            if by_name:
                for proc in psutil.process_iter(['pid', 'name']):
                    try:
                        if identifier.lower() in proc.info['name'].lower():
                            proc.terminate()
                            killed.append({"pid": proc.info['pid'], "name": proc.info['name']})
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            else:
                try:
                    pid = int(identifier)
                    proc = psutil.Process(pid)
                    name = proc.name()
                    proc.terminate()
                    killed.append({"pid": pid, "name": name})
                except (psutil.NoSuchProcess, psutil.AccessDenied, ValueError):
                    pass

            if killed:
                return {"status": "ok", "message": f"Завершено: {len(killed)}", "killed": killed}
            return {"status": "error", "message": f"Процесс '{identifier}' не найден"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def kill_process_tree(self, pid: int) -> Dict:
        """Завершить процесс и все дочерние."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            parent = psutil.Process(pid)
            children = parent.children(recursive=True)
            for child in children:
                child.terminate()
            parent.terminate()
            return {"status": "ok", "message": f"Завершено дерево процессов (PID: {pid})"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_process_info(self, identifier: str) -> Dict:
        """Подробная информация о процессе."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            proc = None
            try:
                proc = psutil.Process(int(identifier))
            except ValueError:
                for p in psutil.process_iter(['pid', 'name']):
                    if identifier.lower() in p.info['name'].lower():
                        proc = psutil.Process(p.info['pid'])
                        break

            if not proc:
                return {"status": "error", "message": "Процесс не найден"}

            with proc.oneshot():
                info = {
                    "pid": proc.pid,
                    "name": proc.name(),
                    "exe": proc.exe(),
                    "cmdline": proc.cmdline(),
                    "status": proc.status(),
                    "cpu_percent": proc.cpu_percent(),
                    "memory_percent": proc.memory_percent(),
                    "memory_info": proc.memory_info()._asdict(),
                    "create_time": proc.create_time(),
                    "num_threads": proc.num_threads(),
                    "username": proc.username(),
                    "cwd": proc.cwd(),
                    "open_files": [f.path for f in proc.open_files()] if proc.open_files() else [],
                    "connections": [c._asdict() for c in proc.connections()] if proc.connections() else [],
                }
            return {"status": "ok", "process": info}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def set_process_priority(self, pid: int, priority: str) -> Dict:
        """Изменить приоритет процесса."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            proc = psutil.Process(pid)
            priority_map = {
                "idle": psutil.IDLE_PRIORITY_CLASS if platform.system() == "Windows" else 19,
                "low": psutil.BELOW_NORMAL_PRIORITY_CLASS if platform.system() == "Windows" else 10,
                "normal": psutil.NORMAL_PRIORITY_CLASS if platform.system() == "Windows" else 0,
                "high": psutil.ABOVE_NORMAL_PRIORITY_CLASS if platform.system() == "Windows" else -10,
                "realtime": psutil.REALTIME_PRIORITY_CLASS if platform.system() == "Windows" else -20,
            }
            if priority.lower() not in priority_map:
                return {"status": "error", "message": f"Неизвестный приоритет. Доступны: {list(priority_map.keys())}"}
            proc.nice(priority_map[priority.lower()])
            return {"status": "ok", "message": f"Приоритет PID {pid} установлен на {priority}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== АУДИО ====================

    def get_volume(self) -> Dict:
        """Получить текущую громкость (0-100)."""
        if platform.system() == "Windows" and PYCAW_AVAILABLE:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = interface.QueryInterface(IAudioEndpointVolume)
                level = volume.GetMasterVolumeLevelScalar()
                return {"status": "ok", "volume": round(level * 100), "muted": volume.GetMute()}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "Только Windows с pycaw"}

    def set_volume(self, level: int) -> Dict:
        """Установить громкость (0-100)."""
        if platform.system() == "Windows" and PYCAW_AVAILABLE:
            try:
                level = max(0, min(100, level))
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = interface.QueryInterface(IAudioEndpointVolume)
                volume.SetMasterVolumeLevelScalar(level / 100.0, None)
                return {"status": "ok", "message": f"Громкость: {level}%"}
            except Exception as e:
                return {"status": "error", "message": str(e)}

        # Fallback через pyautogui
        if PYAUTOGUI_AVAILABLE:
            try:
                current = 50  # не знаем текущую, просто нажимаем
                diff = level - current
                if diff > 0:
                    pyautogui.press("volumeup", presses=abs(diff)//2, interval=0.05)
                elif diff < 0:
                    pyautogui.press("volumedown", presses=abs(diff)//2, interval=0.05)
                return {"status": "ok", "message": f"Громкость изменена (~{level}%)"}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "Нет способа управлять громкостью"}

    def volume_up(self, step: int = 10) -> Dict:
        """Увеличить громкость."""
        if PYAUTOGUI_AVAILABLE:
            pyautogui.press("volumeup", presses=step//2, interval=0.05)
            return {"status": "ok", "message": "Громкость увеличена"}
        return {"status": "error", "message": "pyautogui недоступен"}

    def volume_down(self, step: int = 10) -> Dict:
        """Уменьшить громкость."""
        if PYAUTOGUI_AVAILABLE:
            pyautogui.press("volumedown", presses=step//2, interval=0.05)
            return {"status": "ok", "message": "Громкость уменьшена"}
        return {"status": "error", "message": "pyautogui недоступен"}

    def mute(self, state: bool = True) -> Dict:
        """Включить/выключить звук."""
        if platform.system() == "Windows" and PYCAW_AVAILABLE:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = interface.QueryInterface(IAudioEndpointVolume)
                volume.SetMute(state, None)
                return {"status": "ok", "message": "Звук выключен" if state else "Звук включен"}
            except Exception as e:
                return {"status": "error", "message": str(e)}

        if PYAUTOGUI_AVAILABLE:
            pyautogui.press("volumemute")
            return {"status": "ok", "message": "Зум переключен"}
        return {"status": "error", "message": "Нет способа управлять звуком"}

    def list_audio_devices(self) -> Dict:
        """Список аудио устройств."""
        if platform.system() == "Windows" and PYCAW_AVAILABLE:
            try:
                devices = AudioUtilities.GetAllDevices()
                result = []
                for d in devices:
                    result.append({
                        "id": d.Id,
                        "name": d.FriendlyName,
                        "state": d.State
                    })
                return {"status": "ok", "devices": result}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "Только Windows с pycaw"}

    def set_audio_device(self, device_id: str) -> Dict:
        """Сменить устройство воспроизведения по умолчанию."""
        if platform.system() == "Windows":
            try:
                # Требует дополнительной логики через PolicyConfig API
                return {"status": "error", "message": "Требует PolicyConfig API"}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "Только Windows"}

    # ==================== ЯРКОСТЬ ЭКРАНА ====================

    def get_brightness(self) -> Dict:
        """Получить яркость мониторов."""
        if BRIGHTNESS_AVAILABLE:
            try:
                brightness = sbc.get_brightness()
                return {"status": "ok", "brightness": brightness}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "screen-brightness-control недоступен"}

    def set_brightness(self, level: int, display: int = 0) -> Dict:
        """Установить яркость (0-100)."""
        if BRIGHTNESS_AVAILABLE:
            try:
                level = max(0, min(100, level))
                sbc.set_brightness(level, display=display)
                return {"status": "ok", "message": f"Яркость: {level}%"}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "screen-brightness-control недоступен"}

    # ==================== СЕТЬ ====================

    def get_network_info(self) -> Dict:
        """Информация о сетевых интерфейсах."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            interfaces = []
            for name, addrs in psutil.net_if_addrs().items():
                iface = {"name": name, "addresses": []}
                for addr in addrs:
                    iface["addresses"].append({
                        "family": str(addr.family),
                        "address": addr.address,
                        "netmask": addr.netmask,
                        "broadcast": addr.broadcast
                    })
                interfaces.append(iface)

            io = psutil.net_io_counters()
            return {
                "status": "ok",
                "interfaces": interfaces,
                "io": {
                    "bytes_sent": io.bytes_sent,
                    "bytes_recv": io.bytes_recv,
                    "packets_sent": io.packets_sent,
                    "packets_recv": io.packets_recv
                }
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_connections(self, kind: str = "inet") -> Dict:
        """Активные сетевые соединения."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            conns = []
            for c in psutil.net_connections(kind=kind):
                conns.append({
                    "fd": c.fd,
                    "family": str(c.family),
                    "type": str(c.type),
                    "local": f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else None,
                    "remote": f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else None,
                    "status": c.status,
                    "pid": c.pid
                })
            return {"status": "ok", "count": len(conns), "connections": conns}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def flush_dns(self) -> Dict:
        """Очистить DNS кэш."""
        try:
            if platform.system() == "Windows":
                subprocess.run(["ipconfig", "/flushdns"], check=True)
            elif platform.system() == "Darwin":
                subprocess.run(["sudo", "dscacheutil", "-flushcache"], check=True)
                subprocess.run(["sudo", "killall", "-HUP", "mDNSResponder"], check=True)
            else:
                subprocess.run(["sudo", "systemd-resolve", "--flush-caches"], check=True)
            return {"status": "ok", "message": "DNS кэш очищен"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_public_ip(self) -> Dict:
        """Получить публичный IP."""
        try:
            import urllib.request
            import json
            services = [
                "https://api.ipify.org?format=json",
                "https://ipinfo.io/json",
                "https://api.my-ip.io/v2/ip.json"
            ]
            for svc in services:
                try:
                    req = urllib.request.Request(svc, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        data = json.loads(resp.read().decode())
                        ip = data.get('ip') or data.get('query')
                        if ip:
                            return {"status": "ok", "ip": ip, "source": svc}
                except:
                    continue
            return {"status": "error", "message": "Не удалось получить IP"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def ping(self, host: str, count: int = 4) -> Dict:
        """Ping хоста."""
        try:
            if platform.system() == "Windows":
                cmd = ["ping", "-n", str(count), host]
            else:
                cmd = ["ping", "-c", str(count), host]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return {
                "status": "ok" if result.returncode == 0 else "error",
                "host": host,
                "reachable": result.returncode == 0,
                "output": result.stdout
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== ДИСПЛЕЙ И МОНИТОРЫ ====================

    def get_monitors(self) -> Dict:
        """Информация о мониторах."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            monitors = []
            def callback(hmonitor, hdc, lprect, data):
                info = win32api.GetMonitorInfo(hmonitor)
                monitors.append({
                    "handle": hmonitor,
                    "name": info.get("Device", "Unknown"),
                    "rect": info["Monitor"],
                    "work": info["Work"],
                    "primary": bool(info["Flags"] & 1)
                })
                return True
            win32api.EnumDisplayMonitors(None, None, callback, 0)
            return {"status": "ok", "count": len(monitors), "monitors": monitors}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def set_display_power(self, state: str) -> Dict:
        """Включить/выключить монитор (on/off/standby)."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            if state.lower() == "off":
                win32gui.SendMessage(0xFFFF, win32con.WM_SYSCOMMAND, win32con.SC_MONITORPOWER, 2)
            elif state.lower() == "on":
                win32gui.SendMessage(0xFFFF, win32con.WM_SYSCOMMAND, win32con.SC_MONITORPOWER, -1)
            elif state.lower() == "standby":
                win32gui.SendMessage(0xFFFF, win32con.WM_SYSCOMMAND, win32con.SC_MONITORPOWER, 1)
            return {"status": "ok", "message": f"Монитор: {state}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== ФАЙЛОВАЯ СИСТЕМА ====================

    def list_drives(self) -> Dict:
        """Список дисков с информацией."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            drives = []
            for part in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    drives.append({
                        "device": part.device,
                        "mountpoint": part.mountpoint,
                        "fstype": part.fstype,
                        "total_gb": round(usage.total / (1024**3), 2),
                        "used_gb": round(usage.used / (1024**3), 2),
                        "free_gb": round(usage.free / (1024**3), 2),
                        "percent": usage.percent
                    })
                except:
                    pass
            return {"status": "ok", "drives": drives}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_disk_usage(self, path: str = "/") -> Dict:
        """Использование диска по пути."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            if platform.system() == "Windows" and path == "/":
                path = os.getenv("SystemDrive", "C:") + "\\"
            usage = psutil.disk_usage(path)
            return {
                "status": "ok",
                "path": path,
                "total_gb": round(usage.total / (1024**3), 2),
                "used_gb": round(usage.used / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
                "percent": usage.percent
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_directory_size(self, path: str) -> Dict:
        """Размер директории (рекурсивно)."""
        try:
            total = 0
            count = 0
            for dirpath, dirnames, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    try:
                        total += os.path.getsize(fp)
                        count += 1
                    except:
                        pass
            return {
                "status": "ok",
                "path": path,
                "size_bytes": total,
                "size_mb": round(total / (1024**2), 2),
                "size_gb": round(total / (1024**3), 2),
                "files": count
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def find_large_files(self, path: str, min_size_mb: int = 100, limit: int = 20) -> Dict:
        """Найти большие файлы."""
        try:
            large = []
            for dirpath, dirnames, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    try:
                        size = os.path.getsize(fp)
                        if size >= min_size_mb * 1024 * 1024:
                            large.append({
                                "path": fp,
                                "size_mb": round(size / (1024**2), 2),
                                "modified": os.path.getmtime(fp)
                            })
                    except:
                        pass
            large.sort(key=lambda x: x["size_mb"], reverse=True)
            return {"status": "ok", "count": len(large), "files": large[:limit]}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def clean_temp(self) -> Dict:
        """Очистка временных файлов."""
        try:
            cleaned = 0
            errors = 0
            temp_dirs = []
            if platform.system() == "Windows":
                temp_dirs = [
                    os.environ.get("TEMP", "C:\\Windows\\Temp"),
                    "C:\\Windows\\Temp",
                    os.path.expanduser("~\\AppData\\Local\\Temp")
                ]
            else:
                temp_dirs = ["/tmp", "/var/tmp"]

            for td in temp_dirs:
                if os.path.exists(td):
                    for root, dirs, files in os.walk(td):
                        for f in files:
                            fp = os.path.join(root, f)
                            try:
                                os.remove(fp)
                                cleaned += 1
                            except:
                                errors += 1
            return {"status": "ok", "cleaned": cleaned, "errors": errors}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def empty_recycle_bin(self) -> Dict:
        """Очистить корзину."""
        try:
            if platform.system() == "Windows":
                import ctypes
                ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x00000001 | 0x00000010 | 0x00000020)
                return {"status": "ok", "message": "Корзина очищена"}
            else:
                trash = Path.home() / ".local/share/Trash/files"
                if trash.exists():
                    for item in trash.iterdir():
                        if item.is_file():
                            item.unlink()
                        else:
                            shutil.rmtree(item)
                    return {"status": "ok", "message": "Корзина очищена"}
            return {"status": "ok", "message": "Корзина очищена"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== КЛАВИАТУРА И МЫШЬ ====================

    def key_press(self, key: str) -> Dict:
        """Нажать клавишу."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            pyautogui.press(key)
            return {"status": "ok", "message": f"Нажато: {key}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def hotkey(self, *keys) -> Dict:
        """Комбинация клавиш."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            pyautogui.hotkey(*keys)
            return {"status": "ok", "message": f"Hotkey: {'+'.join(keys)}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def type_text(self, text: str, interval: float = 0.01) -> Dict:
        """Ввести текст."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            pyautogui.typewrite(text, interval=interval)
            return {"status": "ok", "message": f"Введено {len(text)} символов"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def mouse_move(self, x: int, y: int, duration: float = 0.5) -> Dict:
        """Переместить мышь."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            pyautogui.moveTo(x, y, duration=duration)
            return {"status": "ok", "message": f"Мышь в ({x}, {y})"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def mouse_click(self, x: int = None, y: int = None, button: str = "left", clicks: int = 1) -> Dict:
        """Клик мышью."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            if x is not None and y is not None:
                pyautogui.click(x, y, button=button, clicks=clicks)
            else:
                pyautogui.click(button=button, clicks=clicks)
            return {"status": "ok", "message": f"Клик {button} {'в (' + str(x) + ',' + str(y) + ')' if x else ''}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def mouse_scroll(self, clicks: int, x: int = None, y: int = None) -> Dict:
        """Прокрутка колесика."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            if x is not None and y is not None:
                pyautogui.scroll(clicks, x=x, y=y)
            else:
                pyautogui.scroll(clicks)
            return {"status": "ok", "message": f"Прокрутка {'вверх' if clicks > 0 else 'вниз'} на {abs(clicks)}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_mouse_position(self) -> Dict:
        """Позиция мыши."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            x, y = pyautogui.position()
            return {"status": "ok", "x": x, "y": y}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def screenshot(self, path: str = None, region: tuple = None) -> Dict:
        """Скриншот экрана."""
        if not PYAUTOGUI_AVAILABLE:
            return {"status": "error", "message": "pyautogui недоступен"}
        try:
            if path is None:
                path = f"screenshot_{int(time.time())}.png"
            if region:
                img = pyautogui.screenshot(region=region)
            else:
                img = pyautogui.screenshot()
            img.save(path)
            return {"status": "ok", "path": path, "message": f"Скриншот сохранен: {path}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== ЗАПУСК ПРИЛОЖЕНИЙ ====================

    def launch_app(self, command: str, args: List[str] = None, shell: bool = False) -> Dict:
        """Запустить приложение."""
        try:
            if args:
                full_cmd = [command] + args
            else:
                full_cmd = command
            subprocess.Popen(full_cmd, shell=shell)
            return {"status": "ok", "message": f"Запущено: {command}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_file(self, path: str) -> Dict:
        """Открыть файл стандартной программой."""
        try:
            if platform.system() == "Windows":
                os.startfile(path)
            elif platform.system() == "Darwin":
                subprocess.run(["open", path], check=True)
            else:
                subprocess.run(["xdg-open", path], check=True)
            return {"status": "ok", "message": f"Открыт: {path}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def open_url(self, url: str) -> Dict:
        """Открыть URL в браузере."""
        try:
            import webbrowser
            webbrowser.open(url)
            return {"status": "ok", "message": f"Открыт: {url}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== СИСТЕМНАЯ ИНФОРМАЦИЯ ====================

    def get_system_info(self) -> Dict:
        """Полная системная информация."""
        try:
            info = {
                "platform": platform.system(),
                "platform_version": platform.version(),
                "architecture": platform.machine(),
                "processor": platform.processor(),
                "hostname": platform.node(),
                "python_version": platform.python_version(),
            }

            if PSUTIL_AVAILABLE:
                cpu = psutil.cpu_percent(interval=0.5)
                mem = psutil.virtual_memory()
                disk = psutil.disk_usage('/' if platform.system() != "Windows" else os.getenv("SystemDrive", "C:") + "\\")

                info.update({
                    "cpu": {
                        "percent": cpu,
                        "cores_physical": psutil.cpu_count(logical=False),
                        "cores_logical": psutil.cpu_count(logical=True),
                        "freq": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None
                    },
                    "memory": {
                        "total_gb": round(mem.total / (1024**3), 2),
                        "available_gb": round(mem.available / (1024**3), 2),
                        "used_gb": round(mem.used / (1024**3), 2),
                        "percent": mem.percent
                    },
                    "disk": {
                        "total_gb": round(disk.total / (1024**3), 2),
                        "free_gb": round(disk.free / (1024**3), 2),
                        "used_gb": round(disk.used / (1024**3), 2),
                        "percent": disk.percent
                    },
                    "boot_time": psutil.boot_time(),
                    "uptime_seconds": time.time() - psutil.boot_time()
                })

            return {"status": "ok", "system": info}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_battery(self) -> Dict:
        """Информация о батарее."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            battery = psutil.sensors_battery()
            if battery is None:
                return {"status": "ok", "available": False, "message": "Батарея не обнаружена"}
            return {
                "status": "ok",
                "available": True,
                "percent": battery.percent,
                "plugged": battery.power_plugged,
                "charging": battery.power_plugged and battery.percent < 100,
                "time_left_sec": battery.secsleft if battery.secsleft != psutil.POWER_TIME_UNKNOWN else None
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_temperatures(self) -> Dict:
        """Температуры датчиков."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            temps = psutil.sensors_temperatures()
            if not temps:
                return {"status": "ok", "message": "Датчики недоступны", "data": {}}
            result = {}
            for name, entries in temps.items():
                result[name] = [{"label": e.label, "current": e.current, "high": e.high, "critical": e.critical} for e in entries]
            return {"status": "ok", "data": result}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_fans(self) -> Dict:
        """Скорость вентиляторов."""
        if not PSUTIL_AVAILABLE:
            return {"status": "error", "message": "psutil недоступен"}
        try:
            fans = psutil.sensors_fans()
            if not fans:
                return {"status": "ok", "message": "Датчики недоступны", "data": {}}
            result = {}
            for name, entries in fans.items():
                result[name] = [{"label": e.label, "current": e.current} for e in entries]
            return {"status": "ok", "data": result}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== РЕЕСТР (Windows) ====================

    def registry_read(self, hive: str, path: str, name: str) -> Dict:
        """Чтение из реестра."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            hive_map = {
                "HKCU": win32con.HKEY_CURRENT_USER,
                "HKLM": win32con.HKEY_LOCAL_MACHINE,
                "HKCR": win32con.HKEY_CLASSES_ROOT,
                "HKU": win32con.HKEY_USERS,
                "HKCC": win32con.HKEY_CURRENT_CONFIG,
            }
            key = win32api.RegOpenKeyEx(hive_map.get(hive, win32con.HKEY_CURRENT_USER), path, 0, win32con.KEY_READ)
            value, reg_type = win32api.RegQueryValueEx(key, name)
            win32api.RegCloseKey(key)
            return {"status": "ok", "value": value, "type": reg_type}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def registry_write(self, hive: str, path: str, name: str, value: Any, reg_type: Optional[int] = None) -> Dict:
        """Запись в реестр."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        if reg_type is None:
            reg_type = win32con.REG_SZ
        try:
            hive_map = {
                "HKCU": win32con.HKEY_CURRENT_USER,
                "HKLM": win32con.HKEY_LOCAL_MACHINE,
                "HKCR": win32con.HKEY_CLASSES_ROOT,
                "HKU": win32con.HKEY_USERS,
                "HKCC": win32con.HKEY_CURRENT_CONFIG,
            }
            key = win32api.RegCreateKeyEx(hive_map.get(hive, win32con.HKEY_CURRENT_USER), path, 0, win32con.KEY_WRITE)
            win32api.RegSetValueEx(key, name, 0, reg_type, value)
            win32api.RegCloseKey(key)
            return {"status": "ok", "message": "Значение записано"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def registry_delete(self, hive: str, path: str, name: str) -> Dict:
        """Удаление из реестра."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            hive_map = {
                "HKCU": win32con.HKEY_CURRENT_USER,
                "HKLM": win32con.HKEY_LOCAL_MACHINE,
                "HKCR": win32con.HKEY_CLASSES_ROOT,
                "HKU": win32con.HKEY_USERS,
                "HKCC": win32con.HKEY_CURRENT_CONFIG,
            }
            key = win32api.RegOpenKeyEx(hive_map.get(hive, win32con.HKEY_CURRENT_USER), path, 0, win32con.KEY_SET_VALUE)
            win32api.RegDeleteValue(key, name)
            win32api.RegCloseKey(key)
            return {"status": "ok", "message": "Значение удалено"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== АВТОЗАПУСК ====================

    def autostart_enable(self, name: str = "JARVIS", command: str = None) -> Dict:
        """Включить автозапуск."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            if command is None:
                command = sys.executable
                if command.endswith("python.exe"):
                    command += f" {os.path.abspath(sys.argv[0])}"
            key = win32api.RegOpenKeyEx(win32con.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, win32con.KEY_WRITE)
            win32api.RegSetValueEx(key, name, 0, win32con.REG_SZ, command)
            win32api.RegCloseKey(key)
            return {"status": "ok", "message": f"Автозапуск '{name}' включен"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def autostart_disable(self, name: str = "JARVIS") -> Dict:
        """Отключить автозапуск."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            key = win32api.RegOpenKeyEx(win32con.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, win32con.KEY_WRITE)
            win32api.RegDeleteValue(key, name)
            win32api.RegCloseKey(key)
            return {"status": "ok", "message": f"Автозапуск '{name}' отключен"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def autostart_status(self, name: str = "JARVIS") -> Dict:
        """Статус автозапуска."""
        if not WIN32_AVAILABLE:
            return {"status": "error", "message": "win32 недоступен"}
        try:
            key = win32api.RegOpenKeyEx(win32con.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, win32con.KEY_READ)
            try:
                value, _ = win32api.RegQueryValueEx(key, name)
                win32api.RegCloseKey(key)
                return {"status": "ok", "enabled": True, "command": value}
            except:
                win32api.RegCloseKey(key)
                return {"status": "ok", "enabled": False}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== УДАЛЕННОЕ УПРАВЛЕНИЕ ====================

    def execute_remote(self, host: str, command: str, user: str = None, key_file: str = None) -> Dict:
        """Выполнить команду на удаленном хосте через SSH."""
        try:
            ssh_cmd = ["ssh"]
            if key_file:
                ssh_cmd.extend(["-i", key_file])
            if user:
                ssh_cmd.append(f"{user}@{host}")
            else:
                ssh_cmd.append(host)
            ssh_cmd.append(command)
            result = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=30)
            return {
                "status": "ok" if result.returncode == 0 else "error",
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def wake_on_lan(self, mac: str, ip: str = "255.255.255.255", port: int = 9) -> Dict:
        """Wake-on-LAN 마법의 패킷 전송."""
        try:
            import socket
            mac_bytes = bytes.fromhex(mac.replace(":", "").replace("-", ""))
            magic = b'\xff' * 6 + mac_bytes * 16
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(magic, (ip, port))
            sock.close()
            return {"status": "ok", "message": f"WOL 패킷 전송됨: {mac}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ==================== СТАТУС МОДУЛЯ ====================

    def get_status(self) -> Dict:
        """Статус доступных возможностей."""
        return {
            "status": "ok",
            "capabilities": {
                "power_control": True,
                "window_management": WIN32_AVAILABLE,
                "process_management": PSUTIL_AVAILABLE,
                "audio_control": PYCAW_AVAILABLE or PYAUTOGUI_AVAILABLE,
                "brightness_control": BRIGHTNESS_AVAILABLE,
                "network_management": PSUTIL_AVAILABLE,
                "display_management": WIN32_AVAILABLE,
                "filesystem_management": True,
                "input_control": PYAUTOGUI_AVAILABLE,
                "registry_access": WIN32_AVAILABLE,
                "autostart_management": WIN32_AVAILABLE,
                "remote_execution": True,
                "wake_on_lan": True,
                "sensors": PSUTIL_AVAILABLE
            },
            "platform": platform.system(),
            "dependencies": {
                "psutil": PSUTIL_AVAILABLE,
                "pyautogui": PYAUTOGUI_AVAILABLE,
                "pycaw": PYCAW_AVAILABLE,
                "win32": WIN32_AVAILABLE,
                "screen_brightness_control": BRIGHTNESS_AVAILABLE
            }
        }