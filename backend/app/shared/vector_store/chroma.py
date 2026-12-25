"""
ChromaDB vector store
=====================
HTTP client to a ChromaDB service.
"""

import logging
from typing import List, Any, Optional
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_chroma import Chroma
import chromadb
from app.core.config import settings

from .base import BaseVectorStore

logger = logging.getLogger(__name__)


class ChromaVectorStore(BaseVectorStore):
    """Chroma vector store implementation."""

    def __init__(self, collection_name: str, embedding_function: Embeddings, **kwargs):
        chroma_client = chromadb.HttpClient(
            host=settings.CHROMA_DB_HOST,
            port=settings.CHROMA_DB_PORT,
        )

        self._store = Chroma(
            client=chroma_client,
            collection_name=collection_name,
            embedding_function=embedding_function,
        )

    def add_documents(
        self, documents: List[Document], ids: Optional[List[str]] = None
    ) -> None:
        """
        Add documents to Chroma.

        Args:
            documents: LangChain Document list
            ids: Point ids matching documents length and document_chunks.id

        Note:
            Batched uploads (batch_size 10) for embedding API limits.
        """
        if ids is not None and len(ids) != len(documents):
            raise ValueError("ids length must match documents length")
        batch_size = 10
        for i in range(0, len(documents), batch_size):
            batch = documents[i : i + batch_size]
            batch_ids = ids[i : i + batch_size] if ids else None
            logger.debug(f"Adding batch {i // batch_size + 1}: {len(batch)} documents")
            if batch_ids is not None:
                self._store.add_documents(batch, ids=batch_ids)
            else:
                self._store.add_documents(batch)

    def delete(self, ids: List[str]) -> None:
        """Delete documents from Chroma."""
        self._store.delete(ids)

    def as_retriever(self, **kwargs: Any):
        """Return retriever interface."""
        return self._store.as_retriever(**kwargs)

    def similarity_search(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> List[Document]:
        """Similarity search in Chroma."""
        return self._store.similarity_search(query, k=k, **kwargs)

    def similarity_search_with_score(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> List[Document]:
        """Similarity search with scores in Chroma."""
        return self._store.similarity_search_with_score(query, k=k, **kwargs) # type: ignore

    def delete_collection(self) -> None:
        """Delete the entire collection."""
        self._store._client.delete_collection(self._store._collection.name)

    def count(self) -> int:
        """Count documents in the collection."""
        return self._store._collection.count()