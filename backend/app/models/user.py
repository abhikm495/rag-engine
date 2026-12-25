"""
User model
==========
ORM mapping for the users table.

Table: users
Each user may own many knowledge bases and chats.
"""

from sqlalchemy import Boolean, Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship

from app.models.base import Base, TimestampMixin

# Late import to avoid cycle with LlmEmbeddingConfig; used for foreign_keys only
from app.models.llm_embedding_config import LlmEmbeddingConfig


class User(Base, TimestampMixin):
    """
    User entity.

    Fields:
    - id: primary key
    - email: unique, used for registration
    - username: unique, login and JWT sub
    - hashed_password: bcrypt hash (never store plain text)
    - is_active: account enabled flag
    - is_superuser: admin flag

    Relationships:
    - knowledge_bases: KBs created by this user
    - chats: chats owned by this user
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)

    active_llm_embedding_config_id = Column(
        Integer,
        ForeignKey("llm_embedding_configs.id", ondelete="SET NULL"),
        nullable=True,
    )

    knowledge_bases = relationship("KnowledgeBase", back_populates="user")
    chats = relationship("Chat", back_populates="user")
    # Two FKs to llm_embedding_configs (user_id + active_llm_embedding_config_id);
    # this relationship must use user_id explicitly.
    llm_embedding_configs = relationship(
        LlmEmbeddingConfig,
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys=[LlmEmbeddingConfig.user_id],
    )