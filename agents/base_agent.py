"""
JARVIS - Base Agent Class
Расширенный базовый класс агентов с поддержкой OpenJarvis возможностей:
- Постоянная память (AgentMemory)
- Инструменты (AgentToolbelt / ToolRegistry)
- RAG и коннекторы данных (DataConnectorManager, RAGSystem)
- Разбиение на подзадачи (SubtaskDecomposer)
- Взаимодействие между агентами
"""

from typing import Dict, List, Optional, Any
from abc import ABC, abstractmethod
from datetime import datetime

from agents.agent_memory import AgentMemory, create_agent_memory
from agents.agent_tools import AgentToolbelt, create_agent_toolbelt, create_tool_registry
from agents.rag_system import AgentRAG, create_agent_rag


class BaseAgent(ABC):
    """Базовый класс для всех агентов JARVIS с расширенными возможностями."""

    def __init__(self, name: str, description: str,
                 memory_config: Optional[Dict] = None,
                 tool_names: Optional[List[str]] = None,
                 tool_registry=None,
                 rag_config: Optional[Dict] = None,
                 connector_manager=None):
        self.name = name
        self.description = description
        self.capabilities: List[str] = []
        self.task_history: List[Dict] = []
        self.is_active = False

        # Постоянная память агента
        self.memory = create_agent_memory(name, memory_config)

        # Инструменты агента
        self.toolbelt = create_agent_toolbelt(name, tool_names, tool_registry)

        # RAG система агента (не должна ломать создание агента при сбое chromadb)
        try:
            self.rag = create_agent_rag(name, rag_config, connector_manager)
        except Exception:
            self.rag = None

        # Ссылка на менеджер агентов (для меж-агентного взаимодействия)
        self.agent_manager = None

    # === Абстрактные методы ===

    @abstractmethod
    def execute_task(self, task: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        pass

    @abstractmethod
    def can_handle(self, task: str) -> bool:
        pass

    # === Память ===

    def remember_short_term(self, role: str, content: str, metadata: Optional[Dict] = None):
        """Добавить сообщение в краткосрочную память."""
        self.memory.add_short_term(role, content, metadata)

    def remember_fact(self, key: str, value: Any):
        """Сохранить факт в долгой памяти."""
        self.memory.set_long_term(key, value)

    def get_fact(self, key: str, default: Any = None) -> Any:
        """Получить факт из долгой памяти."""
        return self.memory.get_long_term(key, default)

    def get_memory_context(self) -> str:
        """Получить контекст памяти для LLM."""
        return self.memory.get_context_for_llm()

    # === Инструменты ===

    def add_tool(self, tool_name: str):
        """Добавить инструмент агенту."""
        self.toolbelt.add_tool(tool_name)

    def remove_tool(self, tool_name: str):
        """Удалить инструмент у агента."""
        self.toolbelt.remove_tool(tool_name)

    def use_tool(self, tool_name: str, **kwargs) -> Dict:
        """Выполнить инструмент."""
        result = self.toolbelt.execute(tool_name, **kwargs)
        # Записываем использование инструмента в краткосрочную память
        self.remember_short_term("tool", f"Использовал {tool_name}: {kwargs}", {"result": result})
        return result

    def get_available_tools(self) -> List[Dict]:
        """Получить доступные инструменты (схемы для LLM)."""
        return self.toolbelt.get_available_tools()

    # === RAG и данные ===

    def ingest_documents(self, query: Optional[str] = None, top_k: int = 10) -> Dict:
        """Загрузить документы из коннекторов в RAG хранилище."""
        if self.rag is None:
            return {"status": "error", "message": "RAG система недоступна"}
        return self.rag.ingest_from_connectors(query=query, top_k=top_k)

    def get_rag_context(self, query: str) -> str:
        """Получить релевантный контекст из RAG."""
        if self.rag is None:
            return ""
        return self.rag.get_context_for_query(query)

    # === Подзадачи ===

    def decompose_task(self, task: str, available_agents: Optional[List[str]] = None) -> Dict:
        """Разбить задачу на подзадачи."""
        from agents.subtask_decomposer import create_subtask_decomposer
        decomposer = create_subtask_decomposer()
        agents = available_agents or []
        if self.agent_manager:
            agents = [a.name for a in self.agent_manager.agents.values()]
        return decomposer.decompose(task, agents)

    def execute_subtasks(self, task: str, available_agents: Optional[List[str]] = None) -> Dict:
        """Разбить и выполнить задачу через подзадачи."""
        decomposition = self.decompose_task(task, available_agents)
        if decomposition.get("status") != "ok":
            return decomposition

        subtasks = decomposition["subtasks"]
        execution_order = decomposition["execution_order"]
        completed_ids: List[str] = []
        results: List[Dict] = []

        for group in execution_order:
            group_results = []
            for st in subtasks:
                if st["id"] not in group:
                    continue
                # Находим подходящего агента для подзадачи
                agent_type = st.get("agent_type")
                target_agent = None
                if self.agent_manager and agent_type:
                    target_agent = self.agent_manager.get_agent(agent_type)
                if not target_agent:
                    target_agent = self

                sub_result = target_agent.execute_task(st["description"], {
                    "parent_task": task,
                    "subtask_id": st["id"]
                })
                st["status"] = "completed" if sub_result.get("status") in ("ok", "success") else "failed"
                st["result"] = sub_result
                completed_ids.append(st["id"])
                group_results.append(sub_result)

            results.extend(group_results)

        # Записываем в эпизодическую память
        self.memory.add_episode(task, {
            "status": "ok",
            "subtasks": results,
            "decomposition": decomposition
        })

        return {
            "status": "ok",
            "task": task,
            "subtasks": subtasks,
            "results": results,
            "type": "subtask_decomposition"
        }

    # === Взаимодействие между агентами ===

    def set_agent_manager(self, manager):
        """Установить ссылку на менеджер агентов."""
        self.agent_manager = manager

    def delegate_to_agent(self, agent_name: str, task: str, context: Optional[Dict] = None) -> Dict:
        """Делегировать задаче другому агенту."""
        if not self.agent_manager:
            return {"status": "error", "message": "Менеджер агентов не подключён"}
        target = self.agent_manager.get_agent(agent_name)
        if not target:
            return {"status": "error", "message": f"Агент не найден: {agent_name}"}
        # Записываем delegation в память
        self.remember_short_term("system", f"Делегировано агенту {agent_name}: {task}")
        return target.execute_task(task, context)

    def get_agent_by_name(self, name: str):
        """Получить агента по имени через менеджер."""
        if self.agent_manager:
            return self.agent_manager.get_agent(name)
        return None

    # === История и статус ===

    def log_task(self, task: str, result: Dict[str, Any]):
        self.task_history.append({
            "task": task,
            "result": result,
            "timestamp": datetime.now().isoformat(),
            "agent": self.name
        })
        # Также записываем в episodiosическую память
        self.memory.add_episode(task, result)

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "is_active": self.is_active,
            "capabilities": self.capabilities,
            "tasks_completed": len(self.task_history),
            "memory": self.memory.get_status(),
            "tools": self.toolbelt.get_status(),
            "rag": self.rag.get_status() if self.rag is not None else {
                "status": "error", "available": False, "error": "RAG система недоступна"
            }
        }


def create_base_agent(name: str, description: str,
                      memory_config: Optional[Dict] = None,
                      tool_names: Optional[List[str]] = None,
                      tool_registry=None,
                      rag_config: Optional[Dict] = None,
                      connector_manager=None) -> BaseAgent:
    """Фабричная функция (для динамического создания агентов)."""
    # Используется только как шаблон - конкретные агенты наследуют BaseAgent
    raise NotImplementedError("Используйте конкретные подклассы BaseAgent")
