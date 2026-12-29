"""
JARVIS - Agent Manager
Управление агентной системой в стиле OpenJarvis:
- Координация специализированных агентов
- Поиск подходящего агента для задачи
- Взаимодействие между агентами (делегирование)
- Разбиение сложных задач на подзадачи
- Интеграция с коннекторами данных и RAG
- Плагин-агенты (динамическая регистрация)
"""

from typing import Dict, List, Optional, Any

from agents.base_agent import BaseAgent
from agents.web_developer import WebDeveloperAgent
from agents.programmer import ProgrammerAgent
from agents.data_analyst import DataAnalystAgent
from agents.designer import DesignerAgent
from agents.devops import DevOpsAgent
from agents.data_connectors import create_data_connector_manager
from agents.agent_tools import create_tool_registry


class AgentManager:
    """Менеджер агентной системы JARVIS."""

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.agents: Dict[str, BaseAgent] = {}
        self.tool_registry = create_tool_registry()
        self.connector_manager = create_data_connector_manager(
            self.config.get("data_connectors")
        )
        self._register_default_agents()
        self._wire_agents()
        self.initialize_agents()

    def _register_default_agents(self):
        """Регистрация агентов по умолчанию.
        Порядок важен: find_suitable_agent возвращает первого совпавшего.
        Designer ставится перед Web Developer, чтобы задачи с ключевыми
        словами дизайна/интерфейса уходили к дизайнеру, а не веб-разработчику.
        """
        self.register_agent(DesignerAgent(
            tool_registry=self.tool_registry,
            connector_manager=self.connector_manager
        ))
        self.register_agent(WebDeveloperAgent(
            tool_registry=self.tool_registry,
            connector_manager=self.connector_manager
        ))
        self.register_agent(ProgrammerAgent(
            tool_registry=self.tool_registry,
            connector_manager=self.connector_manager
        ))
        self.register_agent(DataAnalystAgent(
            tool_registry=self.tool_registry,
            connector_manager=self.connector_manager
        ))
        self.register_agent(DevOpsAgent(
            tool_registry=self.tool_registry,
            connector_manager=self.connector_manager
        ))

    def _wire_agents(self):
        """Подключить менеджер ко всем агентам (для меж-агентного взаимодействия)."""
        for agent in self.agents.values():
            agent.set_agent_manager(self)

    def register_agent(self, agent: BaseAgent):
        """Зарегистрировать нового агента."""
        self.agents[agent.name] = agent
        agent.set_agent_manager(self)

    def get_agent(self, name: str) -> Optional[BaseAgent]:
        """Получить агента по имени."""
        return self.agents.get(name)

    def find_suitable_agent(self, task: str) -> Optional[BaseAgent]:
        """Найти подходящего агента для задачи."""
        for agent in self.agents.values():
            if agent.is_active and agent.can_handle(task):
                return agent
        return None

    def execute_task(self, task: str, context: Optional[Dict] = None,
                     agent_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Выполнить задачу.
        Если указан agent_name - использовать его, иначе найти подходящего.
        Поддержка сложных задач через разбиение на подзадачи.
        """
        # Если задача сложная (ключевые слова), предлагаем разбиение
        context = context or {}

        if agent_name:
            agent = self.get_agent(agent_name)
            if not agent:
                return {"status": "error", "message": f"Агент не найден: {agent_name}"}
            result = agent.execute_task(task, context)
            result["agent"] = agent.name
            agent.log_task(task, result)
            return result

        agent = self.find_suitable_agent(task)
        if not agent:
            return {
                "status": "error",
                "message": f"Не найден подходящий агент для задачи: {task}"
            }

        print(f"JARVIS: Передача задачи агенту {agent.name}")
        result = agent.execute_task(task, context)
        result["agent"] = agent.name
        agent.log_task(task, result)
        return result

    def execute_complex_task(self, task: str,
                             preferred_agent: Optional[str] = None) -> Dict:
        """
        Выполнить сложную задачу с разбиением на подзадачи.
        """
        agent = None
        if preferred_agent:
            agent = self.get_agent(preferred_agent)
        if not agent:
            agent = self.find_suitable_agent(task) or list(self.agents.values())[0]

        return agent.execute_subtasks(task)

    def get_active_count(self) -> int:
        return sum(1 for a in self.agents.values() if a.is_active)

    def initialize_agents(self) -> Dict:
        """Инициализация всех агентов."""
        for agent in self.agents.values():
            agent.is_active = True
        return {
            "status": "ok",
            "message": f"Инициализировано {len(self.agents)} агентов",
            "agents": list(self.agents.keys())
        }

    def list_agents(self) -> List[Dict[str, Any]]:
        return [a.get_status() for a in self.agents.values()]

    def get_agent_capabilities(self, name: str) -> List[str]:
        agent = self.get_agent(name)
        return agent.capabilities if agent else []

    def get_task_history(self, agent_name: Optional[str] = None) -> List[Dict]:
        if agent_name:
            agent = self.get_agent(agent_name)
            return agent.task_history if agent else []
        all_history = []
        for agent in self.agents.values():
            all_history.extend(agent.task_history)
        return sorted(all_history, key=lambda x: x["timestamp"], reverse=True)

    def delegate(self, from_agent: str, to_agent: str, task: str,
                 context: Optional[Dict] = None) -> Dict:
        """Делегирование задачи от одного агента другому."""
        source = self.get_agent(from_agent)
        if not source:
            return {"status": "error", "message": f"Исходный агент не найден: {from_agent}"}
        return source.delegate_to_agent(to_agent, task, context)

    def get_tools_registry(self):
        return self.tool_registry

    def get_connector_manager(self):
        return self.connector_manager

    def sync_connectors(self) -> List[Dict]:
        """Синхронизация всех коннекторов данных."""
        return self.connector_manager.sync_all()

    def search_data(self, query: str, top_k: int = 5) -> List[Dict]:
        """Поиск по всем подключённым источникам данных."""
        return self.connector_manager.search_all(query, top_k=top_k)

    def list_connectors(self) -> List[Dict]:
        return self.connector_manager.list_connectors()

    def register_plugin_agent(self, agent: BaseAgent):
        """Зарегистрировать плагин-агента динамически."""
        self.register_agent(agent)
