"""
JARVIS - Agent Memory
Постояная память агентов (OpenJarvis стиль):
- Краткосрочная память (текущий контекст разговора)
- Долгосрочная память (факты о пользователе, предпочтения, история)
- Эпизодическая память (завершённые задачи и их результаты)
"""

import json
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any


class AgentMemory:
    """Постоянная память конкретного агента."""

    def __init__(self, agent_name: str, config: Optional[Dict] = None):
        self.agent_name = agent_name
        self.config = config or {}
        self.memory_dir = Path(self.config.get("memory_dir", "data/agent_memory"))
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.memory_file = self.memory_dir / f"{agent_name}.json"

        # Краткосрочная память (текущий контекст)
        self.short_term: List[Dict] = []
        self.max_short_term = self.config.get("max_short_term", 20)

        # Долгосрочная память (факты, предпочтения)
        self.long_term: Dict[str, Any] = {}

        # Эпизодическая память (история задач)
        self.episodic: List[Dict] = []
        self.max_episodic = self.config.get("max_episodic", 100)

        self._load()

    def _load(self):
        """Загрузить память из файла."""
        if self.memory_file.exists():
            try:
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.short_term = data.get("short_term", [])
                self.long_term = data.get("long_term", {})
                self.episodic = data.get("episodic", [])
            except Exception:
                self.short_term = []
                self.long_term = {}
                self.episodic = []

    def _save(self):
        """Сохранить память в файл."""
        try:
            data = {
                "short_term": self.short_term[-self.max_short_term:],
                "long_term": self.long_term,
                "episodic": self.episodic[-self.max_episodic:],
                "updated": datetime.now().isoformat()
            }
            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            # не блокируем выполнение при ошибке сохранения
            pass

    # === Краткосрочная память ===

    def add_short_term(self, role: str, content: str, metadata: Optional[Dict] = None):
        """Добавить сообщение в краткосрочную память."""
        entry = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        self.short_term.append(entry)
        if len(self.short_term) > self.max_short_term:
            self.short_term = self.short_term[-self.max_short_term:]
        self._save()

    def get_short_term(self, limit: Optional[int] = None) -> List[Dict]:
        """Получить сообщения краткосрочной памяти."""
        if limit:
            return self.short_term[-limit:]
        return list(self.short_term)

    def clear_short_term(self):
        self.short_term = []
        self._save()

    # === Долгосрочная память ===

    def set_long_term(self, key: str, value: Any):
        """Установить факт в долгой памяти."""
        self.long_term[key] = value
        self._save()

    def get_long_term(self, key: str, default: Any = None) -> Any:
        """Получить факт из долгой памяти."""
        return self.long_term.get(key, default)

    def get_all_long_term(self) -> Dict:
        return dict(self.long_term)

    def remove_long_term(self, key: str) -> bool:
        if key in self.long_term:
            del self.long_term[key]
            self._save()
            return True
        return False

    # === Эпизодическая память ===

    def add_episode(self, task: str, result: Dict, metadata: Optional[Dict] = None):
        """Добавить завершённую задачу в эпизодическую память."""
        entry = {
            "task": task,
            "result": result,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {},
            "agent": self.agent_name
        }
        self.episodic.append(entry)
        if len(self.episodic) > self.max_episodic:
            self.episodic = self.episodic[-self.max_episodic:]
        self._save()

    def get_episodes(self, limit: Optional[int] = None) -> List[Dict]:
        if limit:
            return self.episodic[-limit:]
        return list(self.episodic)

    def find_episodes_by_task(self, query: str, limit: int = 5) -> List[Dict]:
        """Поиск эпизодов по тексту задачи."""
        query_lower = query.lower()
        matches = [
            e for e in self.episodic
            if query_lower in e["task"].lower()
        ]
        matches.sort(key=lambda x: x["timestamp"], reverse=True)
        return matches[:limit]

    # === Общий контекст для LLM ===

    def get_context_for_llm(self) -> str:
        """Сформировать текстовый контекст для передачи в LLM."""
        parts = []

        if self.long_term:
            parts.append("=== ДОЛГОСРОЧНАЯ ПАМЯТЬ ===")
            for key, value in self.long_term.items():
                parts.append(f"{key}: {value}")
            parts.append("")

        if self.short_term:
            parts.append("=== НЕДАВНЯЯ ИСТОРИЯ ===")
            for entry in self.short_term[-10:]:
                parts.append(f"{entry['role']}: {entry['content']}")
            parts.append("")

        if self.episodic:
            parts.append("=== ПОСЛЕДНИЕ ЗАДАЧИ ===")
            for entry in self.episodic[-5:]:
                parts.append(f"- {entry['task']} -> {entry['result'].get('status', '?')}")
            parts.append("")

        return "\n".join(parts)

    def get_status(self) -> Dict:
        return {
            "agent": self.agent_name,
            "short_term_count": len(self.short_term),
            "long_term_count": len(self.long_term),
            "episodic_count": len(self.episodic),
            "memory_file": str(self.memory_file)
        }


def create_agent_memory(agent_name: str, config: Optional[Dict] = None) -> AgentMemory:
    return AgentMemory(agent_name, config)
