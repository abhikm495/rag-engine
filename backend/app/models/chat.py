"""
Chat and message models
=======================
ORM for Chat and Message.

Concepts:
- A Chat links to one or more KnowledgeBase instances
- A Chat has many Messages
- Message.role is "user" or "assistant"

Chat ↔ KnowledgeBase is many-to-many via chat_knowledge_bases.
"""

from sqlalchemy import Column, Integer, String, ForeignKey, Boolean, Table
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin

# M2M association: chats ↔ knowledge_bases (Table, not a mapped class)
chat_knowledge_bases = Table(
    "chat_knowledge_bases",
    Base.metadata,
    Column("chat_id", Integer, ForeignKey("chats.id"), primary_key=True),
    Column(
        "knowledge_base_id", Integer, ForeignKey("knowledge_bases.id"), primary_key=True
    ),
)


class Chat(Base, TimestampMixin):
    """
    Chat session.

    Fields:
    - id, title, user_id

    Relationships:
    - messages, user, knowledge_bases (M2M)
    """

    __tablename__ = "chats"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    messages = relationship(
        "Message", back_populates="chat", cascade="all, delete-orphan"
    )
    user = relationship("User", back_populates="chats")
    knowledge_bases = relationship(
        "KnowledgeBase", secondary=chat_knowledge_bases, backref="chats"
    )


class Message(Base, TimestampMixin):
    """
    Chat message.

    Fields:
    - content: user text, or for assistant: Base64 cited context + "__LLM_RESPONSE__" + answer
    - role: "user" or "assistant"
    - chat_id

    LONGTEXT for long assistant payloads including embedded context.
    """

    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(LONGTEXT, nullable=False)
    role = Column(String(50), nullable=False)
    chat_id = Column(Integer, ForeignKey("chats.id"), nullable=False)

    chat = relationship("Chat", back_populates="messages")