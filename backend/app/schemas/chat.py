"""
Chat and message Pydantic models
================================
"""

from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

from app.schemas.rag_pipeline import RagPipelineOptions


class MessageBase(BaseModel):
    """Message base fields."""

    content: str
    role: str


class MessageCreate(MessageBase):
    """Create message request body."""

    chat_id: int


class MessageResponse(MessageBase):
    """Message API response."""

    id: int
    chat_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ChatBase(BaseModel):
    """Chat base fields."""

    title: str


class ChatMessageItem(BaseModel):
    """Single chat message (streaming send API)."""

    role: str
    content: str


class StreamMessagesRequest(BaseModel):
    """
    Streaming send-message request body.
    Matches frontend useChat: full message history; last item must be user.
    """

    messages: List[ChatMessageItem]
    rag_options: Optional[RagPipelineOptions] = None


class ChatCreate(ChatBase):
    """Create chat request; requires linked knowledge base ids."""

    knowledge_base_ids: List[int]


class ChatUpdate(ChatBase):
    """Update chat request."""

    knowledge_base_ids: Optional[List[int]] = None


class ChatResponse(ChatBase):
    """Chat API response including messages."""

    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = []
    knowledge_base_ids: List[int] = []

    class Config:
        from_attributes = True