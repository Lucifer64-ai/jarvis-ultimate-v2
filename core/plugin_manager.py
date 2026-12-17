"""
Менеджер плагинов JARVIS с поддержкой маркетплейса.
- Загрузка локальных плагинов из plugins/
- Установка плагинов по URL
- Метаданные плагина (plugin.json)
- Включение/выключение плагинов
"""

import importlib
import importlib.util
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional


class PluginManager:
    """Загрузка и управление плагинами с поддержкой маркетплейса."""

    def __init__(self, brain):
        self.brain = brain
        self.plugins_dir = Path("plugins")
        self.plugins_dir.mkdir(exist_ok=True)
        self.marketplace_dir = Path("plugins/.marketplace")
        self.marketplace_dir.mkdir(exist_ok=True)
        self.loaded: Dict[str, object] = {}
        self.enabled: Dict[str, bool] = {}
        self.metadata: Dict[str, Dict] = {}

    def discover_plugins(self) -> List[str]:
        plugins = []
        for item in self.plugins_dir.iterdir():
            if item.name.startswith("."):
                continue
            if item.is_dir() and (item / "plugin.py").exists():
                plugins.append(item.name)
            elif item.suffix == ".py" and item.name != "__init__.py":
                plugins.append(item.stem)
        return plugins

    def _plugin_dir(self, name: str) -> Path:
        return self.plugins_dir / name

    def _plugin_meta_path(self, name: str) -> Path:
        return self._plugin_dir(name) / "plugin.json"

    def load_plugin(self, name: str) -> Dict:
        try:
            plugin_path = self._plugin_dir(name)
            if plugin_path.is_dir():
                spec = importlib.util.spec_from_file_location(
                    name, str(plugin_path / "plugin.py")
                )
            else:
                spec = importlib.util.spec_from_file_location(
                    name, str(self.plugins_dir / f"{name}.py")
                )

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if hasattr(module, "setup"):
                plugin = module.setup(self.brain)
                self.loaded[name] = plugin
                self.enabled[name] = True
                self.metadata[name] = self._load_metadata(name)
                self.brain.logger.info(f"Плагин '{name}' загружен")
                return {"status": "ok", "name": name}
            else:
                return {"status": "error", "message": "Плагин не имеет функции setup()"}
        except Exception as e:
            self.brain.logger.error(f"Ошибка загрузки плагина {name}: {e}")
            return {"status": "error", "message": str(e)}

    def load_plugins(self) -> List[Dict]:
        results = []
        for name in self.discover_plugins():
            results.append(self.load_plugin(name))
        return results

    def unload_plugin(self, name: str) -> Dict:
        if name in self.loaded:
            plugin = self.loaded[name]
            if hasattr(plugin, "shutdown"):
                try:
                    plugin.shutdown()
                except Exception as e:
                    self.brain.logger.warning(f"Ошибка shutdown плагина {name}: {e}")
            del self.loaded[name]
            self.enabled[name] = False
            return {"status": "ok"}
        return {"status": "error", "message": "Плагин не загружен"}

    def enable_plugin(self, name: str) -> Dict:
        if name not in self.discover_plugins():
            return {"status": "error", "message": "Плагин не найден"}
        if name in self.loaded and self.enabled.get(name):
            return {"status": "ok", "message": "Плагин уже включён"}
        if name in self.loaded and not self.enabled.get(name):
            self.enabled[name] = True
            return {"status": "ok", "message": f"Плагин '{name}' включён"}
        return self.load_plugin(name)

    def disable_plugin(self, name: str) -> Dict:
        if name not in self.loaded:
            return {"status": "error", "message": "Плагин не загружен"}
        self.enabled[name] = False
        return self.unload_plugin(name)

    def _load_metadata(self, name: str) -> Dict:
        meta_path = self._plugin_meta_path(name)
        if meta_path.exists():
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def get_metadata(self, name: str) -> Dict:
        return self.metadata.get(name, {})

    def set_metadata(self, name: str, metadata: Dict) -> Dict:
        plugin_dir = self._plugin_dir(name)
        plugin_dir.mkdir(parents=True, exist_ok=True)
        meta_path = plugin_dir / "plugin.json"
        try:
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
            self.metadata[name] = metadata
            return {"status": "ok", "message": "Метаданные сохранены"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def install_from_url(self, url: str, name: Optional[str] = None) -> Dict:
        """Установить плагин по URL (.py или .zip)."""
        try:
            if name is None:
                name = url.rstrip("/").split("/")[-1].replace(".py", "").replace(".zip", "")

            target = self._plugin_dir(name)
            if target.exists():
                return {"status": "error", "message": f"Плагин '{name}' уже существует"}

            tmp_file = Path(tempfile.gettempdir()) / f"jarvis_plugin_{name}"
            urllib.request.urlretrieve(url, str(tmp_file))

            if url.endswith(".zip"):
                import zipfile
                with zipfile.ZipFile(tmp_file, "r") as zf:
                    zf.extractall(target)
                tmp_file.unlink(missing_ok=True)
            else:
                target.mkdir(parents=True, exist_ok=True)
                shutil.move(str(tmp_file), str(target / "plugin.py"))

            result = self.load_plugin(name)
            if result["status"] == "ok":
                self.metadata[name] = self._load_metadata(name)
                return {
                    "status": "ok", "name": name,
                    "message": f"Плагин '{name}' установлен и загружен",
                }
            return result
        except Exception as e:
            return {"status": "error", "message": f"Ошибка установки плагина: {e}"}

    def uninstall_plugin(self, name: str) -> Dict:
        self.disable_plugin(name)
        plugin_dir = self._plugin_dir(name)
        if plugin_dir.exists():
            shutil.rmtree(plugin_dir, ignore_errors=True)
        elif (self.plugins_dir / f"{name}.py").exists():
            (self.plugins_dir / f"{name}.py").unlink(missing_ok=True)
        self.loaded.pop(name, None)
        self.enabled.pop(name, None)
        self.metadata.pop(name, None)
        return {"status": "ok", "message": f"Плагин '{name}' удалён"}

    def list_plugins(self) -> List[Dict]:
        available = self.discover_plugins()
        result = []
        for name in available:
            meta = self.get_metadata(name)
            result.append({
                "name": name,
                "loaded": name in self.loaded,
                "enabled": self.enabled.get(name, False),
                "version": meta.get("version", "?"),
                "description": meta.get("description", ""),
                "author": meta.get("author", ""),
            })
        return result

    def get_plugin(self, name: str) -> Optional[object]:
        return self.loaded.get(name) if self.enabled.get(name, False) else None


def create_plugin_manager(brain):
    """Фабричная функция для создания менеджера плагинов."""
    return PluginManager(brain)
