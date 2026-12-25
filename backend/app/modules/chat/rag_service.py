"""
RAG chat service (core)
=======================
Native path: vector retrieval → context → streaming LLM → Base64 citation payload.
Optional steps via ``RagOrchestrator`` and ``rag_options`` (query transform, multi-query,
hybrid, rerank, parent-child expand).

Flow:
1. Persist user message and placeholder assistant message
2. Open vector stores for KBs that have documents
3. Run modular retrieval (default: plain vector top_k)
4. QA prompt with [citation:N]
5. Stream Base64 context then answer chunks
6. Save full assistant content
"""

import json
import logging
import base64
from typing import List, AsyncGenerator, Any, Awaitable, Callable, Optional

import httpx
from openai import APIConnectionError, APITimeoutError
from sqlalchemy.orm import Session
from langchain_core.prompts import (
    ChatPromptTemplate,
    MessagesPlaceholder,
)
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.output_parsers import StrOutputParser

from app.models.chat import Message
from app.models.knowledge import KnowledgeBase, Document
from app.shared.vector_store import VectorStoreFactory
from app.shared.embedding.embedding_factory import EmbeddingsFactory
from app.shared.llm.llm_factory import LLMFactory
from app.schemas.rag_pipeline import RagPipelineOptions
from app.modules.chat.rag.context import RagContext
from app.modules.chat.rag.orchestrator import RagOrchestrator

logger = logging.getLogger(__name__)


def _sse_step_line(step_id: str, label: str) -> str:
    """SSE RAG pipeline steps (parsed separately from text chunks)."""
    payload = {"step": {"id": step_id, "label": label}}
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n"

_CANCELLED_SUFFIX = "\n\n(Generation stopped)"
_STOPPED_ONLY = "(Generation stopped)"


def _deepest_cause(exc: BaseException) -> BaseException:
    """Return innermost exception."""
    cur: BaseException = exc
    while getattr(cur, "__cause__", None) is not None:
        cur = cur.__cause__  # type: ignore[assignment]
    return cur


def _is_llm_connection_error(exc: BaseException) -> bool:
    """OpenAI/httpx transport failure (not API error body)."""
    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        return True
    cur: Optional[BaseException] = exc
    while cur is not None:
        if isinstance(
            cur,
            (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
                httpx.WriteTimeout,
                httpx.PoolTimeout,
            ),
        ):
            return True
        cur = cur.__cause__
    return False


def _format_rag_user_message(exc: BaseException) -> str:
    """Map LLM errors to user-facing messages (no stack traces)."""
    root = _deepest_cause(exc)
    if isinstance(exc, APIConnectionError) or isinstance(root, httpx.ConnectError):
        return (
            "Cannot reach the model service (network unreachable or TLS failure). Check:"
            "1) Whether the API Base in model settings is reachable from this host;"
            "2) Whether HTTP_PROXY / HTTPS_PROXY are needed;"
            "3) Whether a system or corporate proxy blocks the HTTPS request."
        )
    if isinstance(exc, APITimeoutError) or isinstance(
        root, (httpx.TimeoutException, httpx.ConnectTimeout)
    ):
        return "Connection to the model service timed out; retry or check network and API URL."
    return f"Error while generating the answer: {exc}"


def _format_docs(docs: List[Any]) -> str:
    """Format retrieved documents into context string"""
    return "\n\n".join(
        f"[citation:{i+1}]\n{doc.page_content}" for i, doc in enumerate(docs)
    )


def _serialize_context(context_docs: List[Any]) -> str:
    """Serialize context documents to Base64 JSON"""
    serializable = [
        {"page_content": doc.page_content, "metadata": dict(doc.metadata or {})}
        for doc in context_docs
    ]
    # default=str: datetime etc. in metadata must not break JSON serialization
    return json.dumps({"context": serializable}, ensure_ascii=False, default=str)


def _stream_chunk_to_text(chunk: Any) -> str:
    """Normalize streaming chunks to plain text."""
    if chunk is None:
        return ""
    if isinstance(chunk, str):
        return chunk
    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                t = block.get("text")
                if t is not None:
                    parts.append(str(t))
                else:
                    parts.append(str(block))
            else:
                parts.append(str(block))
        return "".join(parts)
    return str(chunk)


async def generate_response(
    query: str,
    messages: dict,
    knowledge_base_ids: List[int],
    chat_id: int,
    db: Session,
    client_disconnected: Optional[Callable[[], Awaitable[bool]]] = None,
    rag_options: Optional[RagPipelineOptions] = None,
) -> AsyncGenerator[str, None]:
    """
    Generate streaming RAG response

    rag_options:
        Default when None: top_k=4, no query rewrite, first KB with vectors only.
    """

    async def _client_gone() -> bool:
        """Whether the client disconnected"""
        if client_disconnected is None:
            return False
        try:
            return await client_disconnected()
        except Exception:
            return False

    stream_finished_ok = False
    opts = rag_options or RagPipelineOptions()

    try:
        # 1. Persist user and placeholder assistant messages
        user_message = Message(content=query, role="user", chat_id=chat_id)
        db.add(user_message)
        db.commit()

        bot_message = Message(content="", role="assistant", chat_id=chat_id)
        db.add(bot_message)
        db.commit()

        yield _sse_step_line("persist", "Messages saved; preparing knowledge base retrieval…")

        # 2. Load KBs and vector stores (only KBs with ingested documents)
        knowledge_bases = (
            db.query(KnowledgeBase)
            .filter(KnowledgeBase.id.in_(knowledge_base_ids))
            .all()
        )

        embeddings = EmbeddingsFactory.create()

        kb_ids_for_store: List[int] = []
        vector_stores: List[Any] = []
        for kb in knowledge_bases:
            documents = (
                db.query(Document).filter(Document.knowledge_base_id == kb.id).all()
            )
            if documents:
                vector_store = VectorStoreFactory.create(
                    collection_name=f"kb_{kb.id}",
                    embedding_function=embeddings,
                )
                logger.debug("Collection %s document count: %d", f"kb_{kb.id}", vector_store.count())
                kb_ids_for_store.append(kb.id)
                vector_stores.append(vector_store)

        if not vector_stores:
            yield _sse_step_line("no_index", "No vector index available (no processed documents in knowledge base)")
            error_msg = "I have no knowledge base to answer your question."
            yield f"data: {json.dumps({'text': error_msg}, ensure_ascii=False)}\n"
            yield "data: [DONE]\n"  # end marker
            bot_message.content = error_msg  # type: ignore
            db.commit()
            stream_finished_ok = True
            return

        yield _sse_step_line(
            "load_index",
            f"Connected to {len(vector_stores)} knowledge base embedding indexes; starting retrieval pipeline…",
        )

        llm = LLMFactory.create()

        qa_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are given a user question, and please write clean, concise and accurate answer to the question. "
                    "You will be given a set of related contexts to the question, which are numbered sequentially starting from 1. "
                    "Each context has an implicit reference number based on its position in the array (first context is 1, second is 2, etc.). "
                    "Please use these contexts and cite them using the format [citation:x] at the end of each sentence where applicable. "
                    "Your answer must be correct, accurate and written by an expert using an unbiased and professional tone. "
                    "Please limit to 1024 tokens. Do not give any information that is not related to the question, and do not repeat. "
                    "Say 'information is missing on' followed by the related topic, if the given context do not provide sufficient information. "
                    "If a sentence draws from multiple contexts, please list all applicable citations, like [citation:1][citation:2]. "
                    "Other than code and specific names and citations, your answer must be written in the same language as the question. "
                    "Be concise.\n\n{context}\n\n"
                    "Remember: Cite contexts by their position number (1 for first context, 2 for second, etc.) and don't blindly "
                    "repeat the contexts verbatim.",
                ),
                MessagesPlaceholder("chat_history"),
                ("human", "{question}"),
            ]
        )

        answer_chain = qa_prompt | llm | StrOutputParser()

        chat_history = []
        for message in messages["messages"]:
            if message["role"] == "user":
                chat_history.append(HumanMessage(content=message["content"]))
            elif message["role"] == "assistant":
                if "__LLM_RESPONSE__" in message["content"]:
                    message["content"] = message["content"].split("__LLM_RESPONSE__")[
                        -1
                    ]
                chat_history.append(AIMessage(content=message["content"]))

        if await _client_gone():
            bot_message.content = _STOPPED_ONLY  # type: ignore
            db.commit()
            yield "data: [DONE]\n"
            return

        # 3. Modular retrieval (optional rewrite / multi-route / multi-KB / hybrid / parent-child / rerank)
        ctx = RagContext(
            query=query,
            messages=messages,
            chat_history=chat_history,
            knowledge_base_ids=knowledge_base_ids,
            db=db,
            knowledge_bases=knowledge_bases,
            kb_ids_for_store=kb_ids_for_store,
            vector_stores=vector_stores,
            options=opts,
        )
        async for step_id, step_label in RagOrchestrator.iter_retrieval_pipeline(ctx):
            if await _client_gone():
                bot_message.content = _STOPPED_ONLY  # type: ignore
                db.commit()
                yield "data: [DONE]\n"
                return
            yield _sse_step_line(step_id, step_label)

        retrieved_docs = ctx.retrieved_docs

        yield _sse_step_line(
            "compose",
            f"Retrieved {len(retrieved_docs)} chunks; building context and generating answer…",
        )

        full_response = ""
        base64_context = base64.b64encode(
            _serialize_context(retrieved_docs).encode()
        ).decode()
        separator = "__LLM_RESPONSE__"
        if await _client_gone():
            bot_message.content = _STOPPED_ONLY  # type: ignore
            db.commit()
            yield "data: [DONE]\n"
            return

        yield f"data: {json.dumps({'text': base64_context + separator}, ensure_ascii=False)}\n"
        full_response += base64_context + separator

        async for chunk in answer_chain.astream(
            {
                "context": _format_docs(retrieved_docs),
                "question": query,
                "chat_history": chat_history,
            }
        ):
            if await _client_gone():
                if full_response.strip():
                    bot_message.content = full_response + _CANCELLED_SUFFIX  # type: ignore
                else:
                    bot_message.content = _STOPPED_ONLY  # type: ignore
                db.commit()
                yield "data: [DONE]\n"
                return
            piece = _stream_chunk_to_text(chunk)
            if not piece:
                continue
            full_response += piece
            try:
                yield f"data: {json.dumps({'text': piece}, ensure_ascii=False)}\n"
            except (GeneratorExit, ConnectionError, BrokenPipeError, OSError):
                if full_response.strip():
                    bot_message.content = full_response + _CANCELLED_SUFFIX  # type: ignore
                else:
                    bot_message.content = _STOPPED_ONLY  # type: ignore
                db.commit()
                raise

        bot_message.content = full_response  # type: ignore
        db.commit()
        stream_finished_ok = True

    except Exception as e:
        error_message = _format_rag_user_message(e)
        if _is_llm_connection_error(e):
            logger.warning("RAG LLM connection failed: %s", e)
        else:
            logger.exception("RAG response generation failed")
        yield f"data: {json.dumps({'text': error_message}, ensure_ascii=False)}\n"

        db.commit()
        if "bot_message" in locals():
            bot_message.content = error_message  # type: ignore
            db.commit()
    finally:
        if (
            not stream_finished_ok
            and "bot_message" in locals()
            and bot_message is not None
        ):
            content = getattr(bot_message, "content", None)
            if content is None or (isinstance(content, str) and not content.strip()):
                try:
                    bot_message.content = _STOPPED_ONLY  # type: ignore
                    db.commit()
                except Exception:
                    logger.exception("Failed to write interrupted placeholder message")
        db.close()
