"""
Chat API
========
Chat CRUD and send-message streaming RAG responses (SSE for useChat).
"""

from typing import Any, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from starlette.requests import Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_active_ai_runtime
from app.core.exceptions import BadRequestError, ResourceNotFoundError
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai_runtime import AiRuntimeSettings
from app.schemas.chat import (
    ChatCreate,
    ChatResponse,
    StreamMessagesRequest,
)
from app.shared.ai_runtime_context import reset_ai_runtime_token, set_ai_runtime_token
from app.modules.chat import (
    batch_delete_chats,
    create_chat,
    delete_chat,
    get_chat,
    get_stream_context,
    list_chats,
)
from app.modules.chat.rag_service import _sse_step_line, generate_response

router = APIRouter()

_BATCH_DELETE_CHATS_MAX = 100


class BatchDeleteChatsRequest(BaseModel):
    """Batch delete chats request body."""

    chat_ids: List[int]


@router.post("", response_model=ChatResponse)
def create_chat_endpoint(
    *,
    db: Session = Depends(get_db),
    chat_in: ChatCreate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Create chat; all knowledge bases must belong to the user."""
    try:
        return create_chat(db, current_user.id, chat_in)
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.get("", response_model=List[ChatResponse])
def list_chats_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """List user's chats (paginated)."""
    return list_chats(db, current_user.id, skip=skip, limit=limit)


@router.post("/batch-delete")
def batch_delete_chats_endpoint(
    *,
    db: Session = Depends(get_db),
    body: BatchDeleteChatsRequest,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Batch delete chats (cascade messages)."""
    try:
        return batch_delete_chats(
            db, current_user.id, body.chat_ids, _BATCH_DELETE_CHATS_MAX
        )
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e


@router.get("/{chat_id}", response_model=ChatResponse)
def get_chat_endpoint(
    *,
    db: Session = Depends(get_db),
    chat_id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Single chat detail."""
    try:
        return get_chat(db, current_user.id, chat_id)
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e


@router.post("/{chat_id}/messages")
async def create_message_endpoint(
    *,
    request: Request,
    db: Session = Depends(get_db),
    chat_id: int,
    body: StreamMessagesRequest,
    current_user: User = Depends(get_current_user),
    rt: AiRuntimeSettings = Depends(require_active_ai_runtime),
) -> StreamingResponse:
    """
    Send message and stream RAG answer (SSE).

    Flow: inject deps → validate chat ownership → stream SSE → reset runtime token.
    """

    try:
        _, knowledge_base_ids, messages, rag_options = get_stream_context(
            db, current_user.id, chat_id, body
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e
    except BadRequestError as e:
        raise HTTPException(status_code=400, detail=e.detail) from e

    async def disconnect_check() -> bool:
        return await request.is_disconnected()

    async def response_stream():
        tok = set_ai_runtime_token(rt)
        try:
            yield _sse_step_line("stream_open", "Stream connected; starting processing…")
            async for chunk in generate_response(
                query=body.messages[-1].content,
                messages=messages,
                knowledge_base_ids=knowledge_base_ids,
                chat_id=chat_id,
                db=db,
                client_disconnected=disconnect_check,
                rag_options=rag_options,
            ):
                yield chunk
        finally:
            reset_ai_runtime_token(tok)

    return StreamingResponse(
        response_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/{chat_id}")
def delete_chat_endpoint(
    *,
    db: Session = Depends(get_db),
    chat_id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """Delete chat."""
    try:
        delete_chat(db, current_user.id, chat_id)
        return {"status": "success"}
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.detail) from e