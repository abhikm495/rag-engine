"""
Vector store factory
====================
MVP: Chroma only — builds ``ChromaVectorStore`` from collection name and embeddings.
"""

from typing import Any

from langchain_core.embeddings import Embeddings

from .chroma import ChromaVectorStore


class VectorStoreFactory:
    """Create Chroma vector store instances (sole backend)."""

    @classmethod
    def create(
        cls,
        collection_name: str,
        embedding_function: Embeddings,
        **kwargs: Any,
    ) -> ChromaVectorStore:
        """
        Args:
            collection_name: Usually ``kb_{id}``
            embedding_function: LangChain Embeddings
            **kwargs: Extra args for Chroma implementation
        """
        return ChromaVectorStore(
            collection_name=collection_name,
            embedding_function=embedding_function,
            **kwargs,
        )