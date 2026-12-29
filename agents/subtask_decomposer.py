"""
JARVIS - Subtask Decomposer
Разбиение сложных задач на подзадачи (OpenJarvis стиль).
Агент может разделить большую задачу на части и делегировать их
другим агентам или выполнить последовательно.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime


class Subtask:
    """Одна подзадача."""

    def __init__(self, id: str, description: str, agent_type: Optional[str] = None,
                 depends_on: Optional[List[str]] = None):
        self.id = id
        self.description = description
        self.agent_type = agent_type  # какой агент должен выполнить
        self.depends_on = depends_on or []  # ID подзадач, от которых зависит
        self.status = "pending"  # pending, in_progress, completed, failed
        self.result: Optional[Dict] = None
        self.created_at = datetime.now().isoformat()
        self.completed_at: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "description": self.description,
            "agent_type": self.agent_type,
            "depends_on": self.depends_on,
            "status": self.status,
            "result": self.result,
            "created_at": self.created_at,
            "completed_at": self.completed_at
        }


class SubtaskDecomposer:
    """
    Разбивает сложную задачу на подзадачи и определяет порядок выполнения.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.max_subtasks = self.config.get("max_subtasks", 5)

    def decompose(self, task: str, available_agents: Optional[List[str]] = None) -> Dict:
        """
        Разбить задачу на подзадачи.
        Возвращает структуру с подзадачами и порядком выполнения.
        """
        available_agents = available_agents or []

        task_lower = task.lower()
        subtasks: List[Subtask] = []

        # Логика разбиения по ключевым словам
        if any(kw in task_lower for kw in ["сайт", "лендинг", "веб", "html", "css"]):
            subtasks = self._web_development_subtasks(task, available_agents)
        elif any(kw in task_lower for kw in ["код", "скрипт", "программ", "python", "функция"]):
            subtasks = self._coding_subtasks(task, available_agents)
        elif any(kw in task_lower for kw in ["данные", "анализ", "csv", "статистика", "отчет"]):
            subtasks = self._data_analysis_subtasks(task, available_agents)
        elif any(kw in task_lower for kw in ["дизайн", "макет", "ui", "ux", "цвета", "логотип"]):
            subtasks = self._design_subtasks(task, available_agents)
        elif any(kw in task_lower for kw in ["docker", "развертывание", "деплой", "сервер", "ci/cd"]):
            subtasks = self._devops_subtasks(task, available_agents)
        else:
            # Общая задача - одна подзадача
            subtasks = [Subtask(
                id="sub_1",
                description=task,
                agent_type=available_agents[0] if available_agents else None
            )]

        # Ограничиваем количество
        if len(subtasks) > self.max_subtasks:
            subtasks = subtasks[:self.max_subtasks]

        # Определяем порядок выполнения (topological sort по depends_on)
        execution_order = self._compute_execution_order(subtasks)

        return {
            "status": "ok",
            "original_task": task,
            "subtasks": [s.to_dict() for s in subtasks],
            "execution_order": execution_order,
            "subtask_count": len(subtasks)
        }

    # === Типы подзадач ===

    def _web_development_subtasks(self, task: str, agents: List[str]) -> List[Subtask]:
        agent = agents[0] if agents else None
        return [
            Subtask(id="sub_1", description=f"Прототип и структура: {task}", agent_type=agent),
            Subtask(id="sub_2", description=f"HTML разметка: {task}", agent_type=agent, depends_on=["sub_1"]),
            Subtask(id="sub_3", description=f"CSS стилизация: {task}", agent_type=agent, depends_on=["sub_2"]),
            Subtask(id="sub_4", description=f"Проверка и тестирование: {task}", agent_type=agent, depends_on=["sub_3"]),
        ]

    def _coding_subtasks(self, task: str, agents: List[str]) -> List[Subtask]:
        agent = agents[0] if agents else None
        return [
            Subtask(id="sub_1", description=f"Анализ требований: {task}", agent_type=agent),
            Subtask(id="sub_2", description=f"Написание кода: {task}", agent_type=agent, depends_on=["sub_1"]),
            Subtask(id="sub_3", description=f"Отладка и тестирование: {task}", agent_type=agent, depends_on=["sub_2"]),
        ]

    def _data_analysis_subtasks(self, task: str, agents: List[str]) -> List[Subtask]:
        agent = agents[0] if agents else None
        return [
            Subtask(id="sub_1", description=f"Загрузка и проверка данных: {task}", agent_type=agent),
            Subtask(id="sub_2", description=f"Анализ данных: {task}", agent_type=agent, depends_on=["sub_1"]),
            Subtask(id="sub_3", description=f"Визуализация и отчёт: {task}", agent_type=agent, depends_on=["sub_2"]),
        ]

    def _design_subtasks(self, task: str, agents: List[str]) -> List[Subtask]:
        agent = agents[0] if agents else None
        return [
            Subtask(id="sub_1", description=f"Концепция и макет: {task}", agent_type=agent),
            Subtask(id="sub_2", description=f"Цветовая схема и типографика: {task}", agent_type=agent, depends_on=["sub_1"]),
            Subtask(id="sub_3", description=f"Финальный дизайн: {task}", agent_type=agent, depends_on=["sub_2"]),
        ]

    def _devops_subtasks(self, task: str, agents: List[str]) -> List[Subtask]:
        agent = agents[0] if agents else None
        return [
            Subtask(id="sub_1", description=f"Инфраструктура: {task}", agent_type=agent),
            Subtask(id="sub_2", description=f"Конфигурация и развёртывание: {task}", agent_type=agent, depends_on=["sub_1"]),
            Subtask(id="sub_3", description=f"Мониторинг и проверка: {task}", agent_type=agent, depends_on=["sub_2"]),
        ]

    # === Порядок выполнения ===

    def _compute_execution_order(self, subtasks: List[Subtask]) -> List[List[str]]:
        """
        Topological sort - группы подзадач, которые можно выполнять параллельно.
        """
        by_id = {s.id: s for s in subtasks}
        completed = set()
        order = []

        remaining = set(by_id.keys())
        while remaining:
            ready = [sid for sid in remaining
                     if all(dep in completed for dep in by_id[sid].depends_on)]
            if not ready:
                # циклическая зависимость - добавляем остальные
                ready = list(remaining)
            order.append(ready)
            completed.update(ready)
            remaining -= set(ready)

        return order

    def get_ready_subtasks(self, subtasks: List[Dict], completed_ids: List[str]) -> List[Dict]:
        """Вернуть подзадачи, которые можно начать выполнять."""
        ready = []
        for st in subtasks:
            if st["status"] != "pending":
                continue
            if all(dep in completed_ids for dep in st.get("depends_on", [])):
                ready.append(st)
        return ready


def create_subtask_decomposer(config: Optional[Dict] = None) -> SubtaskDecomposer:
    return SubtaskDecomposer(config)
