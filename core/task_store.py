"""
JARVIS Task Store — постоянное сохранение запросов/задач.

Хранит задачи в JSON (`data/tasks.json`): что попросил пользователь (с телефона
или голосом/текстом), когда, статус выполнения, результат, устройство-источник.
Используется для отчётов и истории («что я просил», «задачи за сегодня»).
"""

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


class TaskStore:
    """Потокобезопасное хранилище запросов/задач."""

    def __init__(self, path: str = "data/tasks.json", max_items: int = 500):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.max_items = max_items
        self._lock = threading.RLock()
        self._tasks: List[Dict] = self._load()

    def _load(self) -> List[Dict]:
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
            except Exception:
                pass
        return []

    def _save(self):
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(self._tasks[-self.max_items:], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            tmp.replace(self.path)
        except Exception:
            pass

    def add(self, request: str, source: str = "text", status: str = "pending",
            meta: Optional[Dict] = None) -> Dict:
        """Создать задачу/запрос."""
        task = {
            "id": uuid.uuid4().hex[:12],
            "request": str(request),
            "source": source,            # text | voice | mobile | api
            "status": status,            # pending | ok | error | confirmation_required
            "reward": None,
            "result": None,
            "message": None,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "meta": meta or {},
        }
        with self._lock:
            self._tasks.append(task)
            if len(self._tasks) > self.max_items:
                self._tasks = self._tasks[-self.max_items:]
            self._save()
        return task

    def update(self, task_id: str, **fields) -> Optional[Dict]:
        """Обновить задачу (status, result, message ...)."""
        with self._lock:
            for task in self._tasks:
                if task.get("id") == task_id:
                    task.update(fields)
                    task["updated_at"] = datetime.now().isoformat()
                    self._save()
                    return task
        return None

    def get(self, task_id: str) -> Optional[Dict]:
        with self._lock:
            for task in self._tasks:
                if task.get("id") == task_id:
                    return dict(task)
        return None

    def list(self, limit: int = 50, status: Optional[str] = None) -> List[Dict]:
        with self._lock:
            items = list(self._tasks)
        if status:
            items = [t for t in items if t.get("status") == status]
        return [dict(t) for t in items[-limit:][::-1]]

    def clear(self) -> Dict:
        with self._lock:
            count = len(self._tasks)
            self._tasks = []
            self._save()
        return {"status": "ok", "cleared": count}

    def stats(self) -> Dict:
        with self._lock:
            total = len(self._tasks)
            by_status: Dict[str, int] = {}
            for t in self._tasks:
                s = t.get("status", "?")
                by_status[s] = by_status.get(s, 0) + 1
        return {"total": total, "by_status": by_status}

    def recent_requests(self, limit: int = 10) -> List[str]:
        return [t.get("request", "") for t in self.list(limit=limit)]


_store: Optional[TaskStore] = None


def get_task_store() -> TaskStore:
    """Глобальный экземпляр хранилища."""
    global _store
    if _store is None:
        _store = TaskStore()
    return _store
