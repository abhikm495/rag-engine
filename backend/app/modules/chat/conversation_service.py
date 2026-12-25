"""
Chat CRUD and streaming message validation
==========================================
Routes own SSE; this layer wraps ORM access and business rules.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ResourceNotFoundError
from app.models.chat import Chat
from app.modules.chat.repository import ChatRepository
from app.schemas.chat import ChatCreate, StreamMessagesRequest


def create_chat(db: Session, user_id: int, chat_in: ChatCreate) -> Chat:
    """Create chat and link knowledge bases; 400 if any KB missing or not owned."""
    repo = ChatRepository(db)
    kbs = repo.list_knowledge_bases_for_user(chat_in.knowledge_base_ids, user_id)
    if len(kbs) != len(chat_in.knowledge_base_ids):
        raise BadRequestError("One or more knowledge bases were not found")

    chat = Chat(title=chat_in.title, user_id=user_id)
    chat.knowledge_bases = kbs
    repo.add_chat(chat)
    db.commit()
    db.refresh(chat)
    return chat


def list_chats(
    db: Session, user_id: int, skip: int = 0, limit: int = 100
) -> List[Chat]:
    """List current user's chats with pagination."""
    return ChatRepository(db).list_chats_for_user(user_id, skip=skip, limit=limit)


def batch_delete_chats(
    db: Session, user_id: int, chat_ids: List[int], max_batch: int
) -> dict:
    """Batch delete chats; 400 if any chat missing or not owned."""
    raw_ids = list(dict.fromkeys(chat_ids))  # dedupe, preserve order
    ids = [i for i in raw_ids if i > 0]
    if not ids:
        raise BadRequestError("Provide at least one valid chat_id")
    if len(ids) > max_batch:
        raise BadRequestError(f"At most {max_batch} chats can be deleted per request")

    repo = ChatRepository(db)
    chats = repo.get_chats_by_ids_for_user(ids, user_id)
    deleted_ids = [c.id for c in chats]
    for c in chats:
        repo.delete_chat(c)
    db.commit()
    not_found = [i for i in ids if i not in deleted_ids]
    return {"deleted": deleted_ids, "not_found": not_found}


def get_chat(db: Session, user_id: int, chat_id: int) -> Chat:
    """Get one chat by id."""
    chat = ChatRepository(db).get_by_id_for_user(chat_id, user_id)
    if not chat:
        raise ResourceNotFoundError("Chat not found")
    return chat


def get_stream_context(
    db: Session, user_id: int, chat_id: int, body: StreamMessagesRequest
) -> Tuple[Chat, List[int], Dict[str, Any], Any]:
    """
    Validate message body; return chat, KB ids, messages dict for generate_response, rag_options.
    """
    chat = ChatRepository(db).get_with_knowledge_bases(chat_id, user_id)
    if not chat:
        raise ResourceNotFoundError("Chat not found")
    if not body.messages:
        raise BadRequestError("messages must not be empty")
    last = body.messages[-1]
    if last.role != "user":
        raise BadRequestError("The last message must be from the user")
    kb_ids = [kb.id for kb in chat.knowledge_bases]
    messages_dict = {
        "messages": [{"role": m.role, "content": m.content} for m in body.messages]
    }
    return chat, kb_ids, messages_dict, body.rag_options


def delete_chat(db: Session, user_id: int, chat_id: int) -> None:
    """Delete one chat."""
    repo = ChatRepository(db)
    chat = repo.get_by_id_for_user(chat_id, user_id)
    if not chat:
        raise ResourceNotFoundError("Chat not found")
    repo.delete_chat(chat)
    db.commit()