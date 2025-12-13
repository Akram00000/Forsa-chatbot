import logging
import os
import sys
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request

from models.document import DocumentMetadata
from services import metadata as metadata_store
from services.embedding import EmbeddingService
from services.ingestion import IngestionService
from services.storage import StorageService
from services.hybrid_search import HybridSearchService
from services.rag import RAGService
from services.vectorstore import VectorStore

# Load environment variables from .env if present
load_dotenv()

# Configure logging
# Create handlers with proper encoding
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
# Try to set UTF-8 encoding for console (may not work on all Windows terminals)
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except (AttributeError, ValueError):
    pass  # Fallback to default encoding

file_handler = logging.FileHandler("backend.log", encoding='utf-8')
file_handler.setLevel(logging.INFO)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[console_handler, file_handler],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="SMART OFFER FINDER API", version="1.0.0")

# Initialise core services (simple singleton style)
logger.info("Initializing services...")
try:
    embedding_service = EmbeddingService()
    logger.info(f"[OK] EmbeddingService initialized with backend: {embedding_service.backend}")
except Exception as e:
    logger.error(f"[ERROR] Failed to initialize EmbeddingService: {e}", exc_info=True)
    raise

try:
    vectorstore = VectorStore()
    logger.info("[OK] VectorStore initialized")
except Exception as e:
    logger.error(f"[ERROR] Failed to initialize VectorStore: {e}", exc_info=True)
    raise

try:
    storage_service = StorageService()
    ingestion_service = IngestionService(embedding_service, vectorstore)
    hybrid_search = HybridSearchService(vectorstore)
    logger.info("[OK] IngestionService, StorageService, HybridSearch initialized")
except Exception as e:
    logger.error(f"[ERROR] Failed to initialize ingestion/hybrid services: {e}", exc_info=True)
    raise

try:
    rag_service = RAGService(embedding_service, vectorstore, hybrid_search)
    if rag_service.use_deepseek:
        logger.info(f"[OK] RAGService initialized with DeepSeek API: {rag_service.deepseek_model}")
    elif rag_service.use_gemini:
        logger.info(f"[OK] RAGService initialized with Gemini API: {rag_service.gemini_model}")
    elif rag_service.use_local:
        logger.info(f"[OK] RAGService initialized with local model: {rag_service.hf_model}")
    else:
        logger.info(f"[OK] RAGService initialized with Hugging Face API: {rag_service.hf_model}")
except Exception as e:
    logger.error(f"[ERROR] Failed to initialize RAGService: {e}", exc_info=True)
    raise

# Make services available through app.state so routers can depend on them
app.state.embedding_service = embedding_service
app.state.vectorstore = vectorstore
app.state.storage_service = storage_service
app.state.ingestion_service = ingestion_service
app.state.hybrid_search = hybrid_search
app.state.rag_service = rag_service


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    import time
    start_time = time.time()
    logger.info(f"🌐 {request.method} {request.url.path} - Client: {request.client.host if request.client else 'unknown'}")
    response = await call_next(request)
    process_time = time.time() - start_time
    logger.info(f"[OK] {request.method} {request.url.path} - Status: {response.status_code} - Time: {process_time:.3f}s")
    return response

# CORS setup to allow local frontends
frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        frontend_origin,
        "http://localhost:3000",
        "http://localhost:4173",
        "http://localhost:8080",  # Vite dev server default port
        "http://localhost:8081",  # Additional dev port
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Dependency helpers
def get_rag_service(request: Request) -> RAGService:
    return request.app.state.rag_service


def get_ingestion_service(request: Request) -> IngestionService:
    return request.app.state.ingestion_service


def get_hybrid_search(request: Request) -> HybridSearchService:
    return request.app.state.hybrid_search


def get_vectorstore(request: Request) -> VectorStore:
    return request.app.state.vectorstore


# Routers
from endpoints import chat as chat_router  # noqa: E402
from endpoints import documents as documents_router  # noqa: E402
from endpoints import search as search_router  # noqa: E402
from endpoints import bringers as bringers_router  # noqa: E402

# Attach routers with valid dependency providers
app.include_router(chat_router.router, dependencies=[Depends(get_rag_service)])
app.include_router(search_router.router, dependencies=[Depends(get_rag_service)])
app.include_router(documents_router.router, dependencies=[Depends(get_ingestion_service), Depends(get_vectorstore)])
app.include_router(bringers_router.router)


@app.on_event("startup")
def startup_ingest_existing():
    """Log current store state; ingestion is manual via Admin upload."""
    logger.info("=" * 60)
    logger.info("STARTUP: Skipping auto-ingest. Use Admin upload for PDF/DOCX (nested folders supported).")
    logger.info("=" * 60)


@app.get("/health")
def health():
    logger.info("Health check requested")
    return {"status": "ok", "service": "SMART OFFER FINDER API"}


# Entrypoint when running `python app.py`
if __name__ == "__main__":
    # import uvicorn

    # port = int(os.getenv("PORT", "8001"))
    # uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)
    print(os.getenv('TESSDATA_PREFIX'))
