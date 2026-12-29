"""
JARVIS - RAG System (Retrieval-Augmented Generation)
Позволяет агентам получать контекст из подключённых источников данных
и отвечать на вопросы на основе собственных документов.
"""

import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any

from agents.data_connectors import DataConnectorManager
from agents.document_processor import DocumentProcessor, create_document_processor


class RAGSystem:
    """
    Система поиска релевантных документов для агентов.
    Использует векторное хранилище chromadb для семантического поиска.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.persist_dir = Path(self.config.get("persist_dir", "data/rag_memory"))
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = self.config.get("collection_name", "jarvis_rag")
        self.top_k = self.config.get("top_k", 5)
        self.threshold = self.config.get("threshold", 0.35)
        self.embedding_model_name = self.config.get(
            "embedding_model",
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        )
        self.enabled = bool(self.config.get("enabled", True))

        self._client = None
        self._collection = None
        self._embedder = None
        self._available = False
        self._init_attempted = False
        self._init_error = None
        # Инициализация ленивая: chromadb/sentence-transformers тяжелые и
        # не должны грузиться/пытаться скачать модель при создании агентов.

    def _ensure_initialized(self):
        if self._init_attempted:
            return
        self._init_attempted = True
        if not self.enabled:
            return
        self._init()

    @staticmethod
    def _load_embedder(model_name: str):
        """Загрузить SentenceTransformer только из локального кэша (без сети)."""
        import inspect
        import os
        from sentence_transformers import SentenceTransformer
        try:
            params = inspect.signature(SentenceTransformer.__init__).parameters
        except Exception:
            params = {}
        if "local_files_only" in params:
            return SentenceTransformer(model_name, local_files_only=True)
        old = os.environ.get("HF_HUB_OFFLINE")
        os.environ["HF_HUB_OFFLINE"] = "1"
        try:
            return SentenceTransformer(model_name)
        finally:
            if old is None:
                os.environ.pop("HF_HUB_OFFLINE", None)
            else:
                os.environ["HF_HUB_OFFLINE"] = old

    def _init(self):
        """Инициализация chromadb и embedding модели (офлайн, с перехватом ошибок)."""
        try:
            import chromadb
            self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        except Exception as e:
            self._client = None
            self._init_error = f"chromadb: {e}"
            return

        try:
            self._embedder = self._load_embedder(self.embedding_model_name)
        except Exception as e:
            self._embedder = None
            self._init_error = f"sentence-transformers: {e}"
            return

        if self._client and self._embedder:
            try:
                self._collection = self._client.get_or_create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"}
                )
                self._available = True
            except Exception as e:
                self._collection = None
                self._init_error = f"collection: {e}"

    def is_available(self) -> bool:
        self._ensure_initialized()
        return self._available and self._collection is not None

    def _embed(self, texts: List[str]):
        if self._embedder is None:
            return None
        return self._embedder.encode(texts, normalize_embeddings=True).tolist()

    def add_document(self, doc_id: str, text: str, metadata: Optional[Dict] = None) -> Dict:
        """Добавить документ в векторное хранилище."""
        if not self.is_available():
            return {"status": "error", "message": "RAG система недоступна"}
        try:
            embeddings = self._embed([text])
            self._collection.add(
                documents=[text],
                embeddings=embeddings,
                metadatas=[metadata or {}],
                ids=[doc_id]
            )
            return {"status": "ok", "id": doc_id}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def add_documents(self, documents: List[Dict]) -> Dict:
        """Добавить несколько документов."""
        if not self.is_available():
            return {"status": "error", "message": "RAG система недоступна"}
        try:
            ids = []
            texts = []
            metadatas = []
            for doc in documents:
                ids.append(doc.get("id", hashlib.md5(doc.get("content", "").encode()).hexdigest()[:16]))
                texts.append(doc.get("content", ""))
                metadatas.append(doc.get("metadata", {}))

            if texts:
                embeddings = self._embed(texts)
                self._collection.add(
                    documents=texts,
                    embeddings=embeddings,
                    metadatas=metadatas,
                    ids=ids
                )
            return {"status": "ok", "added": len(ids)}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def search(self, query: str, top_k: Optional[int] = None) -> List[Dict]:
        """Семантический поиск релевантных документов."""
        if not self.is_available():
            return []
        k = top_k or self.top_k
        try:
            results = self._collection.query(
                query_embeddings=self._embed([query]),
                n_results=k,
                include=["documents", "metadatas", "distances"]
            )
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            dists = results.get("distances", [[]])[0]
            out = []
            for doc, meta, dist in zip(docs, metas, dists):
                similarity = 1.0 - dist
                if similarity >= self.threshold:
                    out.append({
                        "text": doc,
                        "metadata": meta or {},
                        "similarity": round(similarity, 3),
                        "distance": round(dist, 3)
                    })
            return out
        except Exception:
            return []

    def get_context(self, query: str, top_k: Optional[int] = None) -> str:
        """Получить текстовый контекст из релевантных документов."""
        results = self.search(query, top_k=top_k)
        if not results:
            return ""
        parts = [f"[Релевантность {r['similarity']}] {r['text']}" for r in results]
        return "\n".join(parts)

    def get_status(self) -> Dict:
        return {
            "status": "ok",
            "available": self.is_available(),
            "error": self._init_error,
            "persist_dir": str(self.persist_dir),
            "collection": self.collection_name,
            "embedding_model": self.embedding_model_name,
            "top_k": self.top_k,
            "threshold": self.threshold
        }


class AgentRAG:
    """
    RAG-помощник для конкретного агента.
    Объединяет векторный поиск с данными из коннекторов.
    """

    def __init__(self, agent_name: str, config: Optional[Dict] = None, connector_manager=None):
        self.agent_name = agent_name
        self.config = config or {}
        self.rag = RAGSystem(config)
        self.connector_manager = connector_manager

    def ingest_from_connectors(self, query: Optional[str] = None, top_k: int = 10) -> Dict:
        """Загрузить документы из коннекторов в RAG хранилище."""
        if not self.connector_manager:
            return {"status": "error", "message": "Менеджер коннекторов не подключён"}

        results = self.connector_manager.search_all(query or "", top_k=top_k)
        documents = []
        for result in results:
            documents.append({
                "id": f"{result.get('source_connector', 'unknown')}_{result.get('id', '')}",
                "content": result.get("content", result.get("name", "")),
                "metadata": {
                    "connector": result.get("source_connector"),
                    "name": result.get("name"),
                    "path": result.get("path"),
                    "agent": self.agent_name
                }
            })

        if documents:
            return self.rag.add_documents(documents)
        return {"status": "ok", "added": 0}

    def get_context_for_query(self, query: str) -> str:
        """Получить контекст из RAG для запроса."""
        return self.rag.get_context(query)

    def get_status(self) -> Dict:
        return {
            "agent": self.agent_name,
            "rag": self.rag.get_status()
        }


def create_rag_system(config: Optional[Dict] = None) -> RAGSystem:
    return RAGSystem(config)


def create_agent_rag(agent_name: str, config: Optional[Dict] = None, connector_manager=None) -> AgentRAG:
    return AgentRAG(agent_name, config, connector_manager)
