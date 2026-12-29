"""
Векторная память JARVIS (chromadb + sentence-transformers).
Семантический поиск по истории разговоров.
"""

from pathlib import Path
from typing import Dict, List, Optional


class VectorMemory:
    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger
        config = brain.config.get("vector_memory", {})
        self.enabled = config.get("enabled", True)
        self.persist_dir = Path(config.get("persist_dir", "data/vector_memory"))
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = config.get("collection_name", "jarvis_memory")
        self.embedding_model = config.get("embedding_model", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
        self.top_k = config.get("top_k", 5)
        self.threshold = config.get("threshold", 0.35)

        self._client = None
        self._collection = None
        self._embedder = None
        self._available = False
        self._init_attempted = False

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
        try:
            import chromadb
            self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        except Exception as e:
            self.logger.warning(f"chromadb недоступен: {e}")
            return
        try:
            self._embedder = self._load_embedder(self.embedding_model)
        except Exception as e:
            self.logger.warning(f"sentence-transformers недоступен: {e}")
            self._embedder = None
            return
        if self._client and self._embedder:
            try:
                self._collection = self._client.get_or_create_collection(
                    name=self.collection_name, metadata={"hnsw:space": "cosine"}
                )
                self._available = True
            except Exception as e:
                self.logger.error(f"Ошибка коллекции: {e}")

    def is_available(self) -> bool:
        self._ensure_initialized()
        return self._available and self._collection is not None

    def _embed(self, texts: List[str]):
        if self._embedder is None:
            return None
        return self._embedder.encode(texts, normalize_embeddings=True).tolist()

    def add_memory(self, text: str, metadata: Optional[Dict] = None) -> Dict:
        if not self.is_available():
            return {"status": "error", "message": "Недоступна"}
        try:
            import hashlib
            from datetime import datetime
            mem_id = hashlib.md5(f"{text}{datetime.now().isoformat()}".encode()).hexdigest()
            self._collection.add(
                documents=[text], embeddings=self._embed([text]),
                metadatas=[metadata or {}], ids=[mem_id]
            )
            return {"status": "ok", "id": mem_id}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def search(self, query: str, top_k: Optional[int] = None) -> List[Dict]:
        if not self.is_available():
            return []
        k = top_k or self.top_k
        try:
            results = self._collection.query(
                query_embeddings=self._embed([query]), n_results=k,
                include=["documents", "metadatas", "distances"]
            )
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            dists = results.get("distances", [[]])[0]
            out = []
            for doc, meta, dist in zip(docs, metas, dists):
                sim = 1.0 - dist
                if sim >= self.threshold:
                    out.append({"text": doc, "metadata": meta or {}, "similarity": round(sim, 3)})
            return out
        except Exception as e:
            self.logger.error(f"Ошибка поиска: {e}")
            return []

    def get_context_for_query(self, query: str, top_k: Optional[int] = None) -> str:
        memories = self.search(query, top_k=top_k)
        if not memories:
            return ""
        return "\n".join(f"[Воспоминание {m['similarity']}] {m['text']}" for m in memories)

    def get_status(self) -> Dict:
        return {
            "status": "ok", "enabled": self.enabled, "available": self.is_available(),
            "persist_dir": str(self.persist_dir), "embedding_model": self.embedding_model,
        }


def create_vector_memory(brain):
    return VectorMemory(brain)
