"""
Chat data access
================
Queries for Chat and M2M knowledge base validation.
"""

from __future__ import annotations

from typing import List, Optional, Sequence

from sqlalchemy.orm import Session, joinedload

from app.models.chat import Chat
from app.models.knowledge import KnowledgeBase


class ChatRepository:
    """Chat repository."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_knowledge_bases_for_user(
        self, kb_ids: Sequence[int], user_id: int
    ) -> List[KnowledgeBase]:
        """Return KBs owned by user whose ids are in kb_ids."""
        if not kb_ids:
            return []
        return (
            self.db.query(KnowledgeBase)
            .filter(
                KnowledgeBase.id.in_(kb_ids),
                KnowledgeBase.user_id == user_id,
            )
            .all()
        )

    def add_chat(self, chat: Chat) -> None:
        self.db.add(chat)

    def list_chats_for_user(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> List[Chat]:
        return (
            self.db.query(Chat)
            .filter(Chat.user_id == user_id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_chats_by_ids_for_user(
        self, chat_ids: Sequence[int], user_id: int
    ) -> List[Chat]:
        if not chat_ids:
            return []
        return (
            self.db.query(Chat)
            .filter(Chat.id.in_(chat_ids), Chat.user_id == user_id)
            .all()
        )

    def get_by_id_for_user(self, chat_id: int, user_id: int) -> Optional[Chat]:
        return (
            self.db.query(Chat)
            .filter(Chat.id == chat_id, Chat.user_id == user_id)
            .first()
        )

    def get_with_knowledge_bases(self, chat_id: int, user_id: int) -> Optional[Chat]:
        return (
            self.db.query(Chat)
            .options(joinedload(Chat.knowledge_bases))
            .filter(Chat.id == chat_id, Chat.user_id == user_id)
            .first()
        )

    def delete_chat(self, chat: Chat) -> None:
        self.db.delete(chat)