import logging
import re

from fastapi import APIRouter, Depends, Query, Request

from models.document import SearchResponseItem
from services.rag import RAGService
from services.hybrid_search import HybridSearchService
from services.embedding import EmbeddingService

logger = logging.getLogger(__name__)
router = APIRouter()


def get_rag(request: Request) -> RAGService:
    return request.app.state.rag_service


def get_hybrid(request: Request) -> HybridSearchService:
    return request.app.state.hybrid_search


def get_embedding(request: Request) -> EmbeddingService:
    return request.app.state.embedding_service


def highlight_keyword(text: str, keyword: str, max_length: int = 400) -> str:
    """Extract a snippet around the keyword with context."""
    if not keyword or not text:
        return text[:max_length]
    
    # Find keyword position (case-insensitive)
    lower_text = text.lower()
    lower_keyword = keyword.lower()
    pos = lower_text.find(lower_keyword)
    
    if pos == -1:
        return text[:max_length]
    
    # Get context around the keyword
    start = max(0, pos - 100)
    end = min(len(text), pos + len(keyword) + 200)
    
    snippet = text[start:end]
    
    # Add ellipsis if truncated
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    
    return snippet[:max_length]


@router.get("/search", response_model=list[SearchResponseItem])
def search(
    q: str = Query(..., description="Search query"),
    top_k: int = Query(10, ge=1, le=50),
    doc_type: str | None = Query(None),
    sector: str | None = Query(None),
    partner: str | None = Query(None),
    hybrid: HybridSearchService = Depends(get_hybrid),
    embed: EmbeddingService = Depends(get_embedding),
):
    """Hybrid search: combines semantic and keyword matching."""
    logger.info(f"🔍 Search endpoint called: q='{q[:50]}...', top_k={top_k}")
    try:
        query_emb = embed.embed_text(q)
        filters = {"doc_type": doc_type, "sector": sector, "partner": partner}
        filters = {k: v for k, v in filters.items() if v}
        results = hybrid.search(query_emb, q, top_k=top_k, filters=filters)
        response: list[SearchResponseItem] = []
        for chunk in results:
            # Get snippet with keyword highlighted/contextual
            snippet = highlight_keyword(chunk.text, q)
            response.append(
                SearchResponseItem(
                    doc_id=chunk.doc_id,
                    doc_name=chunk.doc_name,
                    page=chunk.page,
                    chunk_id=chunk.chunk_id,
                    snippet=snippet,
                    score=chunk.score or 0.0,
                )
            )
        logger.info(f"✅ Search endpoint returning {len(response)} results")
        return response
    except Exception as e:
        logger.error(f"❌ Error in search endpoint: {e}", exc_info=True)
        raise


@router.get("/search/keyword", response_model=list[SearchResponseItem])
def keyword_search(
    q: str = Query(..., description="Keyword to search for"),
    top_k: int = Query(20, ge=1, le=100),
    hybrid: HybridSearchService = Depends(get_hybrid),
):
    """Pure keyword search: finds all chunks containing the exact keyword."""
    logger.info(f"🔑 Keyword search endpoint called: q='{q}', top_k={top_k}")
    try:
        results = hybrid.keyword_search(q, top_k=top_k)
        response: list[SearchResponseItem] = []
        for chunk in results:
            # Get snippet with keyword in context
            snippet = highlight_keyword(chunk.text, q)
            response.append(
                SearchResponseItem(
                    doc_id=chunk.doc_id,
                    doc_name=chunk.doc_name,
                    page=chunk.page,
                    chunk_id=chunk.chunk_id,
                    snippet=snippet,
                    score=chunk.score or 0.0,
                )
            )
        logger.info(f"✅ Keyword search returning {len(response)} results for '{q}'")
        return response
    except Exception as e:
        logger.error(f"❌ Error in keyword search: {e}", exc_info=True)
        raise
