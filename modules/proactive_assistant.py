"""
Модуль проактивного ассистента JARVIS (стиль Железного Человека)
- Утренний доклад о состоянии системы
- Напоминания о событиях и задачах
- Системные предупреждения (перегрев, диск, сеть)
- Активные уведомления пользователю
"""

import threading
import time
import json
import os
import platform
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from pathlib import Path

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    from ai.jarvis_persona import phrase as _jarvis_phrase
except Exception:
    def _jarvis_phrase(key, **kwargs):
        return ""


class ProactiveAssistant:
    """Проактивный ассистент - инициативный помощник в стиле J.A.R.V.I.S."""

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger

        # Конфигурация
        config = brain.config.get("proactive_assistant", {})
        self.enabled = config.get("enabled", True)
        self.morning_report_enabled = config.get("morning_report", True)
        self.system_alerts_enabled = config.get("system_alerts", True)
        self.reminders_enabled = config.get("reminders", True)
        self.morning_hour = config.get("morning_hour", 8)  # 8:00 по умолчанию
        self.evening_hour = config.get("evening_hour", 22)  # вечерняя сводка

        # Состояние
        self.running = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.last_morning_report_date: Optional[str] = None
        self.last_evening_report_date: Optional[str] = None
        self._alert_cooldown: Dict[str, float] = {}

        # Напоминания
        self.reminders: List[Dict] = []
        self.reminders_file = Path("data/reminders.json")
        self.reminders_file.parent.mkdir(parents=True, exist_ok=True)
        self._load_reminders()

        # Системные пороги для предупреждений
        self.alert_thresholds = {
            "cpu_percent": config.get("cpu_threshold", 90),
            "ram_percent": config.get("ram_threshold", 90),
            "disk_percent": config.get("disk_threshold", 90),
            "battery_low": config.get("battery_low", 20),
        }
        
        # Путь для проверки диска (зависит от ОС)
        self._disk_path = self._get_disk_path()

        # Флаг первого запуска (для утреннего доклада)
        self._first_tick = True

    def _get_disk_path(self) -> str:
        """Получение пути для проверки диска в зависимости от ОС."""
        if platform.system() == "Windows":
            return os.getenv("SystemDrive", "C:") + "\\"
        return "/"

    def _load_reminders(self):
        """Загрузка напоминаний из файла."""
        if self.reminders_file.exists():
            try:
                with open(self.reminders_file, 'r', encoding='utf-8') as f:
                    self.reminders = json.load(f)
            except Exception as e:
                self.logger.error(f"Ошибка загрузки напоминаний: {e}")
                self.reminders = []

    def _save_reminders(self):
        """Сохранение напоминаний в файл."""
        try:
            with open(self.reminders_file, 'w', encoding='utf-8') as f:
                json.dump(self.reminders, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.error(f"Ошибка сохранения напоминаний: {e}")

    def start(self) -> Dict:
        """Запуск проактивного ассистента."""
        if not self.enabled:
            return {"status": "ok", "message": "Проактивный ассистент отключен в конфиге"}

        if self.running:
            return {"status": "ok", "message": "Уже запущен"}

        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        self.logger.info("Проактивный ассистент запущен")
        return {"status": "ok", "message": "Проактивный ассистент запущен"}

    def stop(self) -> Dict:
        """Остановка проактивного ассистента."""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
        self.logger.info("Проактивный ассистент остановлен")
        return {"status": "ok", "message": "Проактивный ассистент остановлен"}

    def _monitor_loop(self):
        """Основной цикл мониторинга (запускается в отдельном потоке)."""
        while self.running:
            try:
                now = datetime.now()

                # 1. Утренний доклад (один раз в день в указанное время)
                if self.morning_report_enabled:
                    self._check_morning_report(now)

                # 1b. Вечерняя сводка (один раз в день)
                if self.morning_report_enabled and self.evening_hour:
                    self._check_evening_report(now)

                # 2. Проверка напоминаний
                if self.reminders_enabled:
                    self._check_reminders(now)

                # 3. Системные предупреждения
                if self.system_alerts_enabled:
                    self._check_system_alerts()

            except Exception as e:
                self.logger.error(f"Ошибка в цикле проактивного ассистента: {e}")

            time.sleep(30)  # Проверка каждые 30 секунд

    def _check_morning_report(self, now: datetime):
        """Проверка необходимости утреннего доклада."""
        today_str = now.strftime("%Y-%m-%d")

        # Утренний доклад только один раз в день в указанный час
        if (self.last_morning_report_date == today_str or
                now.hour != self.morning_hour or now.minute > 5):
            return

        # Проверяем, что прошло достаточно времени после запуска
        if self._first_tick:
            self._first_tick = False
            # Не делаем доклад при самом первом тике, подождем следующего цикла
            return

        self.last_morning_report_date = today_str
        self._deliver_morning_report()

    def _deliver_morning_report(self):
        """Доставка утреннего доклада."""
        try:
            now = datetime.now()
            date_str = now.strftime("%d %B %Y")
            weekday = now.strftime("%A")

            # Переводим день недели на русский
            weekdays_ru = {
                "Monday": "понедельник", "Tuesday": "вторник",
                "Wednesday": "среда", "Thursday": "четверг",
                "Friday": "пятница", "Saturday": "суббота", "Sunday": "воскресенье"
            }
            weekday_ru = weekdays_ru.get(weekday, weekday)

            # Собираем информацию
            report_parts = [f"Доброе утро, {self.brain.config.get('voice_personality', {}).get('sir_name', 'Сэр')}."]
            report_parts.append(f"Сегодня {weekday_ru}, {date_str}.")

            # Погода
            if hasattr(self.brain, 'weather_module') and self.brain.weather_module:
                try:
                    weather = self.brain.weather_module.get_weather("Москва")
                    if weather.get("status") == "ok":
                        temp = weather.get("temperature", "?")
                        desc = weather.get("description", "")
                        report_parts.append(f"Погода в Москве: {temp}°C, {desc}.")
                except Exception:
                    pass

            # Курс валют
            if hasattr(self.brain, 'currency_module') and self.brain.currency_module:
                try:
                    rates = self.brain.currency_module.get_rates()
                    if rates.get("status") == "ok":
                        usd = rates.get("usd_rub", "?")
                        eur = rates.get("eur_rub", "?")
                        report_parts.append(f"Курс валют: доллар {usd}, евро {eur} рублей.")
                except Exception:
                    pass

            # Системное состояние
            if PSUTIL_AVAILABLE:
                cpu = psutil.cpu_percent()
                ram = psutil.virtual_memory().percent
                report_parts.append(f"Состояние системы: загрузка процессора {cpu:.0f}%, оперативной памяти {ram:.0f}%.")

            # Напоминания на сегодня
            today_reminders = [r for r in self.reminders if r.get("date") == now.strftime("%Y-%m-%d")]
            if today_reminders:
                report_parts.append(f"У вас сегодня {len(today_reminders)} напоминаний.")

            report_parts.append("Система готова к работе. Чем могу помочь?")

            full_report = " ".join(report_parts)

            # Говорим через голосовую индивидуальность
            if hasattr(self.brain, 'voice_personality') and self.brain.voice_personality:
                self.brain.voice_personality.speak_professional(full_report)
            elif hasattr(self.brain, 'voice_speaker') and self.brain.voice_speaker:
                self.brain.voice_speaker.speak(full_report)

            self.logger.info("Утренний доклад доставлен")

        except Exception as e:
            self.logger.error(f"Ошибка доставки утреннего доклада: {e}")

    def _check_evening_report(self, now: datetime):
        """Вечерняя сводка (один раз в день)."""
        today_str = now.strftime("%Y-%m-%d")
        if self.last_evening_report_date == today_str:
            return
        if now.hour != self.evening_hour or now.minute > 5:
            return
        self.last_evening_report_date = today_str
        self._deliver_evening_report()

    def _deliver_evening_report(self):
        """Короткая вечерняя сводка в стиле Джарвиса."""
        try:
            parts = []
            try:
                from ai.jarvis_persona import phrase as _p
                parts.append(_p("greeting_evening") or "Добрый вечер, Сэр.")
            except Exception:
                parts.append("Добрый вечер, Сэр.")
            pending = [r for r in self.reminders if not r.get("triggered")]
            if pending:
                parts.append(f"На завтра активных напоминаний: {len(pending)}.")
            if PSUTIL_AVAILABLE:
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory().percent
                parts.append(f"Системы в норме: процессор {cpu:.0f}%, память {ram:.0f}%.")
            parts.append("Система готова к работе. Чем могу помочь?")
            text = " ".join(parts)
            if hasattr(self.brain, 'voice_personality') and self.brain.voice_personality:
                self.brain.voice_personality.speak_professional(text)
            elif hasattr(self.brain, 'voice_speaker') and self.brain.voice_speaker:
                self.brain.voice_speaker.speak(text)
            self.logger.info("Вечерняя сводка доставлена")
        except Exception as e:
            self.logger.error(f"Ошибка вечерней сводки: {e}")

    def _check_reminders(self, now: datetime):
        """Проверка и срабатывание напоминаний."""
        now_str = now.strftime("%Y-%m-%d %H:%M")
        now_date = now.strftime("%Y-%m-%d")
        now_time = now.strftime("%H:%M")

        for reminder in self.reminders[:]:  # Копия для безопасного изменения
            if reminder.get("triggered"):
                continue

            reminder_time = reminder.get("time", "")
            reminder_date = reminder.get("date", "")

            # Срабатываем если дата совпадает (или не указана) и время совпадает (с точностью до минуты)
            date_match = (not reminder_date) or (reminder_date == now_date)
            time_match = (not reminder_time) or (reminder_time == now_time)

            if date_match and time_match:
                reminder["triggered"] = True
                self._save_reminders()

                msg = f"Напоминание, {self.brain.config.get('voice_personality', {}).get('sir_name', 'Сэр')}: {reminder.get('text', '')}"
                if hasattr(self.brain, 'voice_personality') and self.brain.voice_personality:
                    self.brain.voice_personality.speak_urgent(msg)
                elif hasattr(self.brain, 'voice_speaker') and self.brain.voice_speaker:
                    self.brain.voice_speaker.speak(msg)

                self.logger.info(f"Напоминание сработало: {reminder.get('text', '')}")

    def _check_system_alerts(self):
        """Проверка системных предупреждений."""
        if not PSUTIL_AVAILABLE:
            return

        try:
            alerts = []
            now_ts = time.time()
            cooldown_sec = 600  # не повторять один и тот же алерт чаще 10 минут

            def _ready(key: str) -> bool:
                last = self._alert_cooldown.get(key, 0)
                if now_ts - last < cooldown_sec:
                    return False
                self._alert_cooldown[key] = now_ts
                return True

            # CPU
            cpu = psutil.cpu_percent(interval=1)
            if cpu >= self.alert_thresholds["cpu_percent"] and _ready("cpu"):
                alerts.append(_jarvis_phrase("high_load", cpu=cpu)
                              or f"Сэр, нагрузка на процессор {cpu:.0f}%.")

            # RAM
            ram = psutil.virtual_memory().percent
            if ram >= self.alert_thresholds["ram_percent"] and _ready("ram"):
                alerts.append(_jarvis_phrase("ram_high", ram=ram)
                              or f"Сэр, память занята на {ram:.0f}%.")

            # Диск
            disk = psutil.disk_usage(self._disk_path).percent
            if disk >= self.alert_thresholds["disk_percent"] and _ready("disk"):
                alerts.append(_jarvis_phrase("disk_full", disk=disk)
                              or f"Сэр, диск заполнен на {disk:.0f}%.")

            # Батарея (если ноутбук)
            try:
                battery = psutil.sensors_battery()
                if battery and not battery.power_plugged and battery.percent <= self.alert_thresholds["battery_low"] and _ready("battery"):
                    alerts.append(_jarvis_phrase("low_battery", battery=int(battery.percent))
                                  or f"Сэр, заряд батареи {battery.percent:.0f}%.")
            except Exception:
                pass

            # Оповещаем о критических предупреждениях
            if alerts:
                alert_text = " ".join(alerts[:3])  # Не более 3 предупреждений за раз
                if hasattr(self.brain, 'voice_personality') and self.brain.voice_personality:
                    self.brain.voice_personality.speak_urgent(alert_text)
                elif hasattr(self.brain, 'voice_speaker') and self.brain.voice_speaker:
                    self.brain.voice_speaker.speak(alert_text)

                self.logger.warning(f"Системные предупреждения: {alert_text}")

        except Exception as e:
            self.logger.error(f"Ошибка проверки системных предупреждений: {e}")

    # === Управление напоминаниями ===

    def add_reminder(self, text: str, date: Optional[str] = None, time: Optional[str] = None) -> Dict:
        """Добавить напоминание."""
        reminder = {
            "id": len(self.reminders) + 1,
            "text": text,
            "date": date,  # Формат YYYY-MM-DD
            "time": time,  # Формат HH:MM
            "triggered": False,
            "created": datetime.now().isoformat()
        }
        self.reminders.append(reminder)
        self._save_reminders()
        self.logger.info(f"Добавлено напоминание: {text}")
        return {"status": "ok", "message": f"Напоминание добавлено: {text}", "reminder": reminder}

    def remove_reminder(self, reminder_id: int) -> Dict:
        """Удалить напоминание по ID."""
        for i, r in enumerate(self.reminders):
            if r.get("id") == reminder_id:
                removed = self.reminders.pop(i)
                self._save_reminders()
                return {"status": "ok", "message": f"Напоминание удалено: {removed.get('text', '')}"}
        return {"status": "error", "message": f"Напоминание с ID {reminder_id} не найдено"}

    def list_reminders(self) -> Dict:
        """Список всех напоминаний."""
        active = [r for r in self.reminders if not r.get("triggered")]
        triggered = [r for r in self.reminders if r.get("triggered")]
        return {
            "status": "ok",
            "active_count": len(active),
            "active": active,
            "triggered_count": len(triggered),
            "total": len(self.reminders)
        }

    def clear_triggered(self) -> Dict:
        """Очистить сработавшие напоминания."""
        count = len([r for r in self.reminders if r.get("triggered")])
        self.reminders = [r for r in self.reminders if not r.get("triggered")]
        self._save_reminders()
        return {"status": "ok", "message": f"Очищено {count} сработавших напоминаний"}

    def get_status(self) -> Dict:
        """Получить статус проактивного ассистента."""
        return {
            "status": "ok",
            "enabled": self.enabled,
            "running": self.running,
            "morning_report": self.morning_report_enabled,
            "system_alerts": self.system_alerts_enabled,
            "reminders": self.reminders_enabled,
            "morning_hour": self.morning_hour,
            "active_reminders": len([r for r in self.reminders if not r.get("triggered")]),
            "thresholds": self.alert_thresholds,
        }
