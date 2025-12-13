from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ChunkModel(BaseModel):
    chunk_id: str
    text: str
    page: int
    doc_id: str
    doc_name: str
    score: Optional[float] = None
    section: Optional[str] = None
    doc_type: Optional[str] = None
    partner: Optional[str] = None
    sector: Optional[str] = None
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None


class DocumentMetadata(BaseModel):
    doc_id: str
    filename: str
    path: str
    pages: Optional[int] = None
    chunk_count: Optional[int] = None
    doc_type: Optional[str] = None  # "offre", "convention", "ngbss", "catalogue"
    partner: Optional[str] = None
    sector: Optional[str] = None
    validity_start: Optional[datetime] = None
    validity_end: Optional[datetime] = None
    linked_offer_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UploadResponse(BaseModel):
    message: str
    doc_id: str
    filename: str


class ChatRequest(BaseModel):
    query: str
    top_k: int = 4
    session_id: Optional[str] = None
    doc_type: Optional[str] = None
    sector: Optional[str] = None
    partner: Optional[str] = None


class ChatSource(BaseModel):
    doc_id: str
    doc_name: str
    page: int
    chunk_id: str
    score: Optional[float] = None
    file_url: Optional[str] = None
    download_url: Optional[str] = None


class OfferSuggestion(BaseModel):
    title: str
    doc_id: str
    doc_name: str
    page: int
    reason: str


class ChatResponse(BaseModel):
    answer: str
    sources: List[ChatSource]
    offers: List[OfferSuggestion] = []
    steps: List[str] = []
    direction: str = "ltr"  # "rtl" for Arabic answers to help client layout


class SearchResponseItem(BaseModel):
    doc_id: str
    doc_name: str
    page: int
    chunk_id: str
    snippet: str
    score: float


class DocumentDetailResponse(BaseModel):
    metadata: DocumentMetadata
    chunks: List[ChunkModel]
