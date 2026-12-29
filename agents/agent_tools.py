"""
JARVIS - Agent Tools System
Инструменты (function calling) для агентов, в стиле OpenJarvis.
Агенты могут вызывать инструменты для выполнения специфических действий.
"""

import json
import inspect
import subprocess
import os
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable


class Tool:
    """Один инструмент, который может использовать агент."""

    def __init__(self, name: str, func: Callable, description: str,
                 parameters: Optional[Dict] = None):
        self.name = name
        self.func = func
        self.description = description
        self.parameters = parameters or {}

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters
        }

    def execute(self, **kwargs) -> Any:
        return self.func(**kwargs)


class ToolRegistry:
    """Реестр всех доступных инструментов."""

    def __init__(self):
        self.tools: Dict[str, Tool] = {}
        self._register_builtin_tools()

    def _register_builtin_tools(self):
        """Регистрация встроенных инструментов."""
        self.register_tool(Tool(
            name="read_file",
            func=self._read_file,
            description="Прочитать содержимое файла по пути",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Путь к файлу"}
                },
                "required": ["path"]
            }
        ))
        self.register_tool(Tool(
            name="write_file",
            func=self._write_file,
            description="Записать текст в файл",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Путь к файлу"},
                    "content": {"type": "string", "description": "Содержимое для записи"}
                },
                "required": ["path", "content"]
            }
        ))
        self.register_tool(Tool(
            name="list_directory",
            func=self._list_directory,
            description="Список файлов в папке",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Путь к папке (по умолчанию текущая)"}
                },
                "required": []
            }
        ))
        self.register_tool(Tool(
            name="run_command",
            func=self._run_command,
            description="Выполнить команду в оболочке",
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Команда для выполнения"}
                },
                "required": ["command"]
            }
        ))
        self.register_tool(Tool(
            name="search_web",
            func=self._search_web,
            description="Поиск в интернете (заглушка - требует настройки API)",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Поисковый запрос"}
                },
                "required": ["query"]
            }
        ))

    def register_tool(self, tool: Tool):
        self.tools[tool.name] = tool

    def get_tool(self, name: str) -> Optional[Tool]:
        return self.tools.get(name)

    def list_tools(self) -> List[Dict]:
        return [t.to_dict() for t in self.tools.values()]

    def execute_tool(self, name: str, **kwargs) -> Dict:
        """Выполнить инструмент по имени."""
        tool = self.get_tool(name)
        if not tool:
            return {"status": "error", "message": f"Инструмент не найден: {name}"}
        try:
            result = tool.execute(**kwargs)
            return {"status": "ok", "tool": name, "result": result}
        except Exception as e:
            return {"status": "error", "tool": name, "message": str(e)}

    # === Встроенные реализации инструментов ===

    @staticmethod
    def _read_file(path: str) -> str:
        p = Path(path)
        if not p.exists():
            return f"Файл не найден: {path}"
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    @staticmethod
    def _write_file(path: str, content: str) -> str:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Записано {len(content)} символов в {path}"

    @staticmethod
    def _list_directory(path: str = ".") -> List[str]:
        p = Path(path)
        if not p.exists():
            return [f"Папка не найдена: {path}"]
        return [f"{'[DIR] ' if item.is_dir() else ''}{item.name}" for item in p.iterdir()]

    @staticmethod
    def _run_command(command: str) -> str:
        try:
            result = subprocess.run(
                command, shell=True, capture_output=True,
                text=True, timeout=30
            )
            output = result.stdout
            if result.stderr:
                output += f"\nSTDERR: {result.stderr}"
            if result.returncode != 0:
                output += f"\nExit code: {result.returncode}"
            return output or "Команда выполнена без вывода"
        except subprocess.TimeoutExpired:
            return "Таймаут выполнения команды"
        except Exception as e:
            return f"Ошибка: {str(e)}"

    @staticmethod
    def _search_web(query: str) -> str:
        return (
            f"Поиск в интернете не настроен. Запрос: {query}. "
            "Настройте поисковый API (Google, Bing, DuckDuckGo) для включения."
        )


class AgentToolbelt:
    """
    Набор инструментов конкретного агента.
    Агент может использовать только инструменты из своего набора.
    """

    def __init__(self, agent_name: str, tool_names: Optional[List[str]] = None,
                 registry: Optional[ToolRegistry] = None):
        self.agent_name = agent_name
        self.registry = registry or ToolRegistry()
        self.enabled_tools: List[str] = tool_names or []
        self.tool_usage_history: List[Dict] = []

    def add_tool(self, tool_name: str):
        if tool_name not in self.enabled_tools:
            self.enabled_tools.append(tool_name)

    def remove_tool(self, tool_name: str):
        if tool_name in self.enabled_tools:
            self.enabled_tools.remove(tool_name)

    def get_available_tools(self) -> List[Dict]:
        """Вернуть схемы инструментов для передачи в LLM."""
        available = []
        for name in self.enabled_tools:
            tool = self.registry.get_tool(name)
            if tool:
                available.append(tool.to_dict())
        return available

    def execute(self, tool_name: str, **kwargs) -> Dict:
        """Выполнить инструмент и записать в историю."""
        if tool_name not in self.enabled_tools:
            return {
                "status": "error",
                "message": f"Инструмент {tool_name} не доступен агенту {self.agent_name}"
            }
        result = self.registry.execute_tool(tool_name, **kwargs)
        self.tool_usage_history.append({
            "tool": tool_name,
            "kwargs": kwargs,
            "result": result,
            "agent": self.agent_name
        })
        return result

    def get_status(self) -> Dict:
        return {
            "agent": self.agent_name,
            "enabled_tools": self.enabled_tools,
            "tools_count": len(self.enabled_tools),
            "usage_count": len(self.tool_usage_history)
        }


def create_tool_registry() -> ToolRegistry:
    return ToolRegistry()


def create_agent_toolbelt(agent_name: str, tool_names: Optional[List[str]] = None,
                          registry: Optional[ToolRegistry] = None) -> AgentToolbelt:
    return AgentToolbelt(agent_name, tool_names, registry)
