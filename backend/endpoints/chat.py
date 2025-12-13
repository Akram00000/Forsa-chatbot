import logging

from fastapi import APIRouter, Depends, Request

from models.document import ChatRequest, ChatResponse
from services.rag import RAGService

logger = logging.getLogger(__name__)
router = APIRouter()


def get_rag(request: Request) -> RAGService:
    return request.app.state.rag_service


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, rag: RAGService = Depends(get_rag)) -> ChatResponse:
    logger.info(f"💬 Chat endpoint called: query='{payload.query[:100]}...', top_k={payload.top_k}")
    try:
        filters = {
            "doc_type": payload.doc_type,
            "sector": payload.sector,
            "partner": payload.partner,
        }
        response = rag.chat(
            payload.query,
            payload.top_k,
            session_id=payload.session_id,
            filters={k: v for k, v in filters.items() if v},
        )
        logger.info(f"✅ Chat endpoint completed successfully")
        return response
    except Exception as e:
        logger.error(f"❌ Chat endpoint error: {e}", exc_info=True)
        raise

