"""
Vector store abstract base
============================
Common interface; only Chroma implements it today.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings


class BaseVectorStore(ABC):
    """Abstract vector store."""

    @abstractmethod
    def __init__(self, collection_name: str, embedding_function: Embeddings, **kwargs):
        """Initialize the store."""
        pass

    @abstractmethod
    def add_documents(
        self,
        documents: List[Document],
        ids: Optional[List[str]] = None,
    ) -> None:
        """Add documents; ids must match documents length and document_chunks.id for vector cleanup on delete."""
        pass

    @abstractmethod
    def delete(self, ids: List[str]) -> None:
        """Delete vectors by id."""
        pass

    @abstractmethod
    def as_retriever(self, **kwargs: Any):
        """Return a retriever."""
        pass

    @abstractmethod
    def similarity_search(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> List[Document]:
        """Similarity search."""
        pass

    @abstractmethod
    def similarity_search_with_score(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> List[Document]:
        """Similarity search with scores."""
        pass

    @abstractmethod
    def delete_collection(self) -> None:
        """Drop the entire collection."""
        pass

    @abstractmethod
    def count(self) -> int:
        """Document count in the collection."""
        pass