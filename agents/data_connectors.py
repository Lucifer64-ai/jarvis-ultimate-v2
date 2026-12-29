"""
JARVIS - Data Connectors
Подключение агентов к внешним источникам данных (OpenJarvis стиль):
- Google Drive
- Локальные документы (папка на диске)
- Текстовые файлы, PDF, Markdown
Агенты могут получать доступ к этим источникам для контекста и RAG.
"""

import os
import json
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any


class DataConnector:
    """Базовый класс для коннекторов источников данных."""

    def __init__(self, name: str, config: Optional[Dict] = None):
        self.name = name
        self.config = config or {}
        self.enabled = self.config.get("enabled", True)
        self.documents: List[Dict] = []  # загруженные документы
        self.last_sync: Optional[str] = None

    def sync(self) -> Dict:
        """Синхронизация данных из источника."""
        raise NotImplementedError

    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """Поиск по документам источника."""
        raise NotImplementedError

    def get_status(self) -> Dict:
        return {
            "name": self.name,
            "type": self.__class__.__name__,
            "enabled": self.enabled,
            "documents_count": len(self.documents),
            "last_sync": self.last_sync
        }


class LocalDocumentConnector(DataConnector):
    """Коннектор к локальной папке с документами."""

    def __init__(self, name: str = "local_documents", config: Optional[Dict] = None):
        super().__init__(name, config)
        self.folder_path = Path(self.config.get("folder_path", "data/documents"))
        self.supported_extensions = self.config.get(
            "supported_extensions",
            [".txt", ".md", ".pdf", ".docx", ".json", ".csv"]
        )
        self.recursive = self.config.get("recursive", True)

    def sync(self) -> Dict:
        """Сканирует локальную папку и индексирует документы."""
        if not self.enabled:
            return {"status": "error", "message": "Коннектор отключён"}

        self.folder_path.mkdir(parents=True, exist_ok=True)
        self.documents = []

        pattern = "**/*" if self.recursive else "*"
        for file_path in self.folder_path.glob(pattern):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in self.supported_extensions:
                continue

            try:
                stat = file_path.stat()
                doc = {
                    "id": hashlib.md5(str(file_path).encode()).hexdigest()[:16],
                    "path": str(file_path),
                    "name": file_path.name,
                    "extension": file_path.suffix.lower(),
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "content": "",  # заполняется процессором документов
                    "connector": self.name
                }
                self.documents.append(doc)
            except Exception as e:
                # пропускаем недоступные файлы
                continue

        self.last_sync = datetime.now().isoformat()
        return {
            "status": "ok",
            "connector": self.name,
            "documents_found": len(self.documents),
            "folder": str(self.folder_path)
        }

    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """Простой текстовый поиск по именам и содержимому документов."""
        query_lower = query.lower()
        results = []
        for doc in self.documents:
            score = 0
            text_to_search = f"{doc['name']} {doc.get('content', '')}".lower()
            if query_lower in text_to_search:
                score = text_to_search.count(query_lower)
            if score > 0:
                results.append({**doc, "relevance_score": score})
        results.sort(key=lambda x: x["relevance_score"], reverse=True)
        return results[:top_k]


class GoogleDriveConnector(DataConnector):
    """Коннектор к Google Drive (через Google API)."""

    def __init__(self, name: str = "google_drive", config: Optional[Dict] = None):
        super().__init__(name, config)
        self.credentials_path = self.config.get("credentials_path", "config/google_credentials.json")
        self.token_path = self.config.get("token_path", "config/google_token.json")
        self.folder_ids = self.config.get("folder_ids", [])
        self.service = None

    def _init_service(self):
        """Инициализация Google Drive API сервиса."""
        try:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            from google.auth.transport.requests import Request
            from google_auth_oauthlib.flow import InstalledAppFlow

            creds = None
            if Path(self.token_path).exists():
                creds = Credentials.from_authorized_user_file(self.token_path, ["https://www.googleapis.com/auth/drive.readonly"])
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    if not Path(self.credentials_path).exists():
                        return False
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_path, ["https://www.googleapis.com/auth/drive.readonly"]
                    )
                    creds = flow.run_local_server(port=0)
                with open(self.token_path, "w") as token:
                    token.write(creds.to_json())

            self.service = build("drive", "v3", credentials=creds)
            return True
        except ImportError:
            # google-api-python-client не установлен
            return False
        except Exception:
            return False

    def sync(self) -> Dict:
        """Синхронизация файлов из Google Drive."""
        if not self.enabled:
            return {"status": "error", "message": "Коннектор отключён"}

        if not self._init_service():
            return {
                "status": "error",
                "message": "Google Drive API недоступен. Установите google-api-python-client и настройте учетные данные."
            }

        try:
            self.documents = []
            query_parts = ["mimeType != 'application/vnd.google-apps.folder'"]
            if self.folder_ids:
                folder_query = " or ".join([f"'{fid}' in parents" for fid in self.folder_ids])
                query_parts.append(f"({folder_query})")
            query = " and ".join(query_parts)

            results = self.service.files().list(
                q=query,
                pageSize=100,
                fields="files(id, name, mimeType, size, modifiedTime)"
            ).execute()

            for item in results.get("files", []):
                doc = {
                    "id": item["id"],
                    "path": f"google_drive://{item['id']}",
                    "name": item["name"],
                    "extension": Path(item["name"]).suffix.lower(),
                    "size": int(item.get("size", 0)),
                    "modified": item.get("modifiedTime", datetime.now().isoformat()),
                    "content": "",
                    "connector": self.name
                }
                self.documents.append(doc)

            self.last_sync = datetime.now().isoformat()
            return {
                "status": "ok",
                "connector": self.name,
                "documents_found": len(self.documents)
            }
        except Exception as e:
            return {"status": "error", "message": f"Ошибка Google Drive: {str(e)}"}

    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """Поиск по именам файлов Google Drive."""
        query_lower = query.lower()
        results = []
        for doc in self.documents:
            if query_lower in doc["name"].lower():
                results.append({**doc, "relevance_score": 1})
        return results[:top_k]


class DataConnectorManager:
    """Менеджер всех коннекторов источников данных."""

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.connectors: Dict[str, DataConnector] = {}
        self._register_default_connectors()

    def _register_default_connectors(self):
        """Регистрация коннекторов из конфига."""
        connectors_config = self.config.get("data_connectors", {})
        for name, cfg in connectors_config.items():
            if cfg.get("type") == "google_drive":
                self.register_connector(GoogleDriveConnector(name, cfg))
            else:
                self.register_connector(LocalDocumentConnector(name, cfg))

    def register_connector(self, connector: DataConnector):
        self.connectors[connector.name] = connector

    def get_connector(self, name: str) -> Optional[DataConnector]:
        return self.connectors.get(name)

    def sync_all(self) -> List[Dict]:
        """Синхронизация всех коннекторов."""
        results = []
        for connector in self.connectors.values():
            results.append(connector.sync())
        return results

    def search_all(self, query: str, top_k: int = 5) -> List[Dict]:
        """Поиск по всем подключённым источникам."""
        all_results = []
        for connector in self.connectors.values():
            if not connector.enabled:
                continue
            for result in connector.search(query, top_k=top_k):
                result["source_connector"] = connector.name
                all_results.append(result)
        all_results.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        return all_results[:top_k]

    def list_connectors(self) -> List[Dict]:
        return [c.get_status() for c in self.connectors.values()]


def create_data_connector_manager(config: Optional[Dict] = None) -> DataConnectorManager:
    return DataConnectorManager(config)
