"""
Unified ingestion service for PDF/DOCX with OCR, metadata extraction,
chunking, and vector store insertion.
"""
import asyncio
import logging
import os
import shutil
import uuid
from pathlib import Path
from datetime import datetime
from typing import List, Tuple

import fitz
from docx.opc.exceptions import PackageNotFoundError
from langdetect import detect

from models.document import DocumentMetadata, ChunkModel
from services.chunker import Page, chunk_tokens
from services.docx_loader import extract_docx_pages
from services.ocr import ocr_images_to_text
from services.embedding import EmbeddingService
from services.vectorstore import VectorStore
from services import metadata as metadata_store
from services.categorization import CategorizationService, VALID_CATEGORIES

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, embedding: EmbeddingService, vectorstore: VectorStore, base_dir: Path | None = None):
        base_dir = base_dir or Path(__file__).resolve().parent.parent / "data"
        self.base_dir = base_dir
        self.raw_dir = base_dir / "raw"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.embedding = embedding
        self.vectorstore = vectorstore
        self.categorization = CategorizationService()
        
        # Create category folders
        self._create_category_folders()
    
    def _create_category_folders(self):
        """Create folders for each category if they don't exist."""
        for category in VALID_CATEGORIES:
            category_dir = self.raw_dir / category
            category_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"[STORAGE] Category folder ready: {category_dir}")
    
    def _move_to_category_folder(self, file_path: Path, category: str) -> Path:
        """Move file to its category folder and return the new path."""
        if category not in VALID_CATEGORIES:
            logger.warning(f"[STORAGE] Invalid category '{category}', using 'Offres' as fallback")
            category = "Offres"
        
        category_dir = self.raw_dir / category
        category_dir.mkdir(parents=True, exist_ok=True)
        
        new_path = category_dir / file_path.name
        
        # Handle name conflicts
        if new_path.exists() and new_path != file_path:
            base = file_path.stem
            ext = file_path.suffix
            counter = 1
            while new_path.exists():
                new_path = category_dir / f"{base}_{counter}{ext}"
                counter += 1
        
        # Move file if not already in the right place
        if file_path != new_path:
            shutil.move(str(file_path), str(new_path))
            logger.info(f"[STORAGE] Moved file to category folder: {file_path.name} -> {category}/{new_path.name}")
        
        return new_path

    async def ingest_path(self, file_path: Path, enable_ocr: bool = True) -> DocumentMetadata:
        ext = file_path.suffix.lower()
        doc_id = uuid.uuid4().hex
        actual_page_count = 0
        
        if ext == ".pdf":
            pages, images = await self._extract_pdf(file_path, collect_images=enable_ocr)
            actual_page_count = len(pages)
        elif ext == ".docx":
            pages, actual_page_count = extract_docx_pages(str(file_path))
            images = []
        else:
            raise ValueError("Unsupported file type")

        # OCR images when present and enabled
        if enable_ocr and images:
            ocr_texts = ocr_images_to_text(images)
            if ocr_texts:
                pages.append(Page(page_number=len(pages) + 1, text="\n".join(ocr_texts), section="ocr"))

        meta = self._auto_metadata(file_path, pages, doc_id, actual_page_count)
        
        # Move file to category folder based on detected category
        new_file_path = self._move_to_category_folder(file_path, meta.doc_type)
        meta.path = str(new_file_path)
        
        chunks = chunk_tokens(pages, chunk_size=800, overlap=300)
        for ch in chunks:
            ch.doc_id = doc_id
            ch.doc_name = new_file_path.name

        embeddings = await asyncio.get_event_loop().run_in_executor(None, self.embedding.embed_passages, [c.text for c in chunks])
        meta_dict = {
            "doc_type": meta.doc_type,
            "partner": meta.partner,
            "sector": meta.sector,
            "validity_start": meta.validity_start.isoformat() if meta.validity_start else None,
            "validity_end": meta.validity_end.isoformat() if meta.validity_end else None,
        }
        self.vectorstore.add_chunks(doc_id, new_file_path.name, chunks, embeddings, meta=meta_dict)
        metadata_store.upsert_document(meta, chunk_count=len(chunks))
        return meta

    async def ingest_directory(self, root: Path, enable_ocr: bool = True) -> List[DocumentMetadata]:
        metas: List[DocumentMetadata] = []
        for path in root.rglob("*"):
            if not path.is_file():
                continue

            ext = path.suffix.lower()
            if ext not in [".pdf", ".docx"]:
                continue

            # Skip Word temp/lock files that aren't real DOCX packages (e.g., "~$file.docx")
            if path.name.startswith("~$"):
                logger.info(f"[INGEST] Skipping temporary Office file: {path.name}")
                continue

            try:
                metas.append(await self.ingest_path(path, enable_ocr=enable_ocr))
            except PackageNotFoundError:
                logger.warning(f"[INGEST] Skipping invalid DOCX (likely lock/temp file): {path}")
            except Exception as e:
                logger.error(f"[INGEST] Failed {path.name}: {e}", exc_info=True)
        return metas

    async def _extract_pdf(self, pdf_path: Path, collect_images: bool = True) -> Tuple[List[Page], List[bytes]]:
        doc = fitz.open(pdf_path)
        pages: List[Page] = []
        images: List[bytes] = []
        for i, page in enumerate(doc, 1):
            text = page.get_text("text")
            pages.append(Page(page_number=i, text=text))
            if collect_images:
                for img in page.get_images(full=True):
                    xref = img[0]
                    base_image = doc.extract_image(xref)
                    images.append(base_image["image"])
        return pages, images

    def _auto_metadata(self, file_path: Path, pages: List[Page], doc_id: str, actual_page_count: int = 0) -> DocumentMetadata:
        sample = " ".join(p.text[:2000] for p in pages[:5] if p.text)  # Increased sample size for better categorization
        detected_lang = None
        try:
            detected_lang = detect(sample) if sample else "fr"
        except Exception:
            detected_lang = "fr"
        
        # Use categorization service
        doc_type = self.categorization.categorize(file_path.name, sample, detected_lang)
        
        partner = self._guess_partner(sample)
        sector = self._guess_sector(sample)
        validity_start, validity_end = self._guess_validity(sample)
        
        # Use actual_page_count if provided, otherwise fall back to len(pages)
        page_count = actual_page_count if actual_page_count > 0 else len(pages)
        
        return DocumentMetadata(
            doc_id=doc_id,
            filename=file_path.name,
            path=str(file_path),
            pages=page_count,
            doc_type=doc_type,
            partner=partner,
            sector=sector,
            validity_start=validity_start,
            validity_end=validity_end,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

    def _guess_type(self, name: str, text: str | None) -> str | None:
        # This method is deprecated - categorization service handles this now
        # Keeping for backward compatibility if needed
        return None

    def _guess_partner(self, text: str | None) -> str | None:
        if not text:
            return None
        for kw in ["algérie télécom", "algerie telecom", "mobilis", "djezzy", "ooredoo"]:
            if kw in text.lower():
                return kw
        return None

    def _guess_sector(self, text: str | None) -> str | None:
        if not text:
            return None
        for kw in ["entreprise", "professionnel", "residential", "résidentiel", "public", "privé"]:
            if kw in text.lower():
                return kw
        return None

    def _guess_validity(self, text: str | None):
        # Simplified placeholder; can be improved with regex dates
        return None, None
