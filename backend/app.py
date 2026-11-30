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

file_handler = logging.FileHandler(Path(__file__).resolve().parent / "backend.log", encoding='utf-8')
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


# Routers: the API lives under /api so the React app can be served from the same origin.
from endpoints import chat as chat_router  # noqa: E402
from endpoints import documents as documents_router  # noqa: E402
from endpoints import search as search_router  # noqa: E402
from endpoints import bringers as bringers_router  # noqa: E402

ALLOW_UPLOADS = os.getenv("ALLOW_UPLOADS", "1") == "1"


def guard_writes(request: Request):
    """On a public demo (ALLOW_UPLOADS=0) the document library is read-only."""
    if request.method in ("POST", "PATCH", "DELETE", "PUT") and not ALLOW_UPLOADS:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Uploads are disabled on this demo instance")


app.include_router(chat_router.router, prefix="/api", dependencies=[Depends(get_rag_service)])
app.include_router(search_router.router, prefix="/api", dependencies=[Depends(get_rag_service)])
app.include_router(documents_router.router, prefix="/api",
                   dependencies=[Depends(get_ingestion_service), Depends(get_vectorstore), Depends(guard_writes)])
app.include_router(bringers_router.router, prefix="/api")


@app.on_event("startup")
async def startup_seed_demo():
    """Ingest the fictional demo documents into an empty store (SEED_DEMO_DATA=0 to skip)."""
    if os.getenv("SEED_DEMO_DATA", "1") != "1":
        return
    from demo.seed import seed_if_empty
    n = await seed_if_empty(ingestion_service, vectorstore)
    logger.info(f"STARTUP: {n} demo documents ingested" if n else "STARTUP: document store already populated")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "SMART OFFER FINDER API", "chunks": vectorstore.count_chunks(),
            "llm": "none (retrieval-only)" if rag_service.retrieval_only else
                   ("deepseek" if rag_service.use_deepseek else "local" if rag_service.use_local else "huggingface"),
            "uploads": ALLOW_UPLOADS}


# The built React app (dist/ at the repository root), with client-side routing.
DIST = Path(os.getenv("FRONTEND_DIST", Path(__file__).resolve().parent.parent / "dist"))
if (DIST / "assets").exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    from fastapi.responses import FileResponse, JSONResponse
    if full_path.startswith("api/"):
        return JSONResponse({"detail": "Not found"}, status_code=404)
    target = DIST / full_path
    if full_path and target.is_file():
        return FileResponse(target)
    if (DIST / "index.html").exists():
        return FileResponse(DIST / "index.html")
    return JSONResponse({"detail": "Frontend not built: run `npm install && npm run build` at the repository root."})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8001")))  # the app object: no second import
