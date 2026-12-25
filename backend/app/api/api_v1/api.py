"""
API v1 route aggregation
========================
Registers FastAPI routers for each business module (implementations live in ``app.modules``).

Route layout:
  /api/auth/*            - Auth (register, login, token)
  /api/knowledge-base/*  - Knowledge base CRUD, document upload, processing, retrieval
  /api/chat/*            - Chat CRUD, send messages (streaming RAG responses)
  /api/evaluation/*      - RAG evaluation tasks and results
  /api/llm-configs/*     - User LLM / embedding configuration
"""

from fastapi import APIRouter

from app.modules.auth.routes import router as auth_router
from app.modules.chat.routes import router as chat_router
from app.modules.evaluation.routes import router as evaluation_router
from app.modules.knowledge.routes_documents import router as knowledge_documents_router
from app.modules.knowledge.routes_knowledge_base import router as knowledge_base_router
from app.modules.llm_config.routes import router as llm_config_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(
    knowledge_base_router, prefix="/knowledge-base", tags=["knowledge-base"]
)
api_router.include_router(
    knowledge_documents_router, prefix="/knowledge-base", tags=["knowledge-base"]
)
api_router.include_router(chat_router, prefix="/chat", tags=["chat"])
api_router.include_router(evaluation_router, prefix="/evaluation", tags=["evaluation"])
api_router.include_router(
    llm_config_router,
    prefix="/llm-configs",
    tags=["llm-configs"],
)