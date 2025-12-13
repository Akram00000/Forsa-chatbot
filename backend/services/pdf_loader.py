import logging
import os
import uuid
from pathlib import Path
from typing import List, Tuple

import fitz  # PyMuPDF
import tiktoken

from models.document import ChunkModel, DocumentMetadata
from services import metadata as metadata_store
from services.embedding import EmbeddingService
from services.vectorstore import VectorStore

logger = logging.getLogger(__name__)


class PDFIngestor:
    def __init__(self, embedding: EmbeddingService, vectorstore: VectorStore):
        self.embedding = embedding
        self.vectorstore = vectorstore
        base_data = Path(__file__).resolve().parent.parent / "data"
        self.pdf_dir = base_data / "pdf"
        self.dump_dir = base_data / "chunks"
        self.pdf_dir.mkdir(parents=True, exist_ok=True)
        self.dump_dir.mkdir(parents=True, exist_ok=True)
        self.encoding = tiktoken.get_encoding("cl100k_base")

    def _detect_document_type(self, filename: str, first_page_text: str) -> str:
        """Detect document type based on filename and content."""
        filename_lower = filename.lower()
        text_lower = first_page_text.lower()[:500]  # Check first 500 chars
        
        # Check filename patterns
        if "offre" in filename_lower or "promo" in filename_lower:
            return "offre"
        if "convention" in filename_lower:
            return "convention"
        if "ngbss" in filename_lower or "bss" in filename_lower:
            return "ngbss"
        if "catalogue" in filename_lower or "depot" in filename_lower or "depôt" in filename_lower:
            return "catalogue"
        
        # Check content patterns
        if any(word in text_lower for word in ["offre", "promotion", "tarif", "prix", "forfait"]):
            if "convention" not in text_lower:
                return "offre"
        if any(word in text_lower for word in ["convention collective", "droits du travail", "congé", "salaire"]):
            return "convention"
        if any(word in text_lower for word in ["ngbss", "bss", "api", "architecture", "configuration"]):
            return "ngbss"
        if any(word in text_lower for word in ["catalogue", "équipement", "dépôt-vente", "router", "modem"]):
            return "catalogue"
        
        return None  # Unknown type

    def ingest_pdf(self, pdf_path: Path) -> DocumentMetadata:
        import time
        total_start = time.time()
        logger.info(f"[PDF] Ingesting PDF: {pdf_path.name}")
        try:
            logger.info("[STEP 1/6] Opening PDF file...")
            doc = fitz.open(pdf_path)
            logger.info(f"[OK] PDF opened successfully")
            
            logger.info("[STEP 2/6] Extracting text from pages...")
            extract_start = time.time()
            pages_text = []
            for i, page in enumerate(doc, 1):
                page_text = page.get_text("text")
                pages_text.append(page_text)
                if i % 10 == 0 or i == 1:
                    logger.info(f"[PROGRESS] Extracted text from page {i}/{len(doc)}...")
            extract_time = time.time() - extract_start
            logger.info(f"[OK] Extracted text from {len(pages_text)} pages in {extract_time:.2f}s")
            
            doc_id = uuid.uuid4().hex
            logger.info(f"[INFO] Generated document ID: {doc_id}")
            
            # Detect document type
            logger.info("[STEP 3/6] Detecting document type...")
            doc_type = self._detect_document_type(pdf_path.name, pages_text[0] if pages_text else "")
            logger.info(f"[OK] Detected document type: {doc_type or 'unknown'}")
            
            logger.info("[STEP 4/6] Creating chunks from pages...")
            chunk_start = time.time()
            chunks = self._create_chunks(pages_text, doc_id=doc_id, doc_name=pdf_path.name)
            chunk_time = time.time() - chunk_start
            avg_chunks = len(chunks)/len(pages_text) if pages_text else 0
            logger.info(f"[OK] Created {len(chunks)} chunks in {chunk_time:.2f}s (avg {avg_chunks:.1f} chunks/page)")
            
            if len(chunks) > 0:
                logger.info(f"[STEP 5/6] Generating embeddings for {len(chunks)} chunks...")
                embed_start = time.time()
                chunk_texts = [chunk.text for chunk in chunks]
                logger.info(f"[INFO] Prepared {len(chunk_texts)} chunk texts for embedding (total chars: {sum(len(t) for t in chunk_texts)})")
                embeddings = self.embedding.embed_passages(chunk_texts)
                embed_time = time.time() - embed_start
                logger.info(f"[OK] Generated {len(embeddings)} embeddings in {embed_time:.1f}s (avg {embed_time/len(chunks):.3f}s/chunk)")
            else:
                logger.warning("[WARN] No chunks to embed!")
                embeddings = []
            
            logger.info("[STEP 6/6] Adding chunks to vector store...")
            vector_start = time.time()
            self.vectorstore.add_chunks(doc_id, pdf_path.name, chunks, embeddings)
            vector_time = time.time() - vector_start
            logger.info(f"[OK] Chunks added to vector store in {vector_time:.2f}s")
            
            logger.info("[SAVE] Saving extracted text dump...")
            dump_start = time.time()
            self._dump_text(doc_id, pages_text)
            dump_time = time.time() - dump_start
            logger.info(f"[OK] Text dump saved in {dump_time:.2f}s")
            
            meta = DocumentMetadata(
                doc_id=doc_id,
                filename=pdf_path.name,
                path=str(pdf_path),
                pages=len(pages_text),
                chunk_count=len(chunks),
                doc_type=doc_type,
            )
            logger.info("[SAVE] Saving document metadata...")
            metadata_store.upsert_document(meta)
            total_time = time.time() - total_start
            logger.info(f"[OK] PDF ingestion complete: {pdf_path.name}")
            logger.info(f"[SUMMARY] ID: {doc_id}, Type: {doc_type}, Pages: {len(pages_text)}, Chunks: {len(chunks)}, Total time: {total_time:.1f}s")
            return meta
        except Exception as e:
            logger.error(f"[ERROR] Error ingesting PDF {pdf_path.name}: {e}", exc_info=True)
            raise

    def ingest_new_pdfs(self) -> List[DocumentMetadata]:
        metas: List[DocumentMetadata] = []
        pdf_files = list(self.pdf_dir.glob("*.pdf"))
        logger.info(f"[INGEST] Found {len(pdf_files)} PDF file(s) in directory")
        
        for pdf_file in pdf_files:
            logger.info(f"[INGEST] Checking PDF: {pdf_file.name}")
            existing = metadata_store.get_by_path(str(pdf_file))
            
            if existing:
                # Check if chunks actually exist in vector store
                logger.info(f"[INGEST] PDF exists in metadata (ID: {existing.doc_id}), checking vector store...")
                chunks_in_store = self.vectorstore.get_chunks_for_doc(existing.doc_id)
                
                if len(chunks_in_store) > 0:
                    logger.info(f"[INGEST] PDF {pdf_file.name} already has {len(chunks_in_store)} chunks in vector store, skipping")
                    continue
                else:
                    logger.warning(f"[INGEST] PDF {pdf_file.name} in metadata but NO chunks in vector store! Re-ingesting...")
                    # Delete old metadata and re-ingest
                    # Note: We'll create a new doc_id, old one will be orphaned but that's okay
            else:
                logger.info(f"[INGEST] New PDF found: {pdf_file.name}")
            
            try:
                meta = self.ingest_pdf(pdf_file)
                metas.append(meta)
            except Exception as e:
                logger.error(f"[ERROR] Failed to ingest {pdf_file.name}: {e}", exc_info=True)
                continue
        
        return metas

    def _dump_text(self, doc_id: str, pages_text: List[str]) -> None:
        dump_path = self.dump_dir / f"{doc_id}.txt"
        joined = "\n\n".join([f"--- Page {i+1} ---\n{txt}" for i, txt in enumerate(pages_text)])
        dump_path.write_text(joined, encoding="utf-8")

    def _token_len(self, text: str) -> int:
        """Calculate token length. Cached for performance."""
        if not text:
            return 0
        try:
            return len(self.encoding.encode(text))
        except Exception as e:
            logger.warning(f"[WARN] Token calculation error: {e}, using word count estimate")
            return len(text.split())  # Fallback to word count

    def _create_chunks(
        self, pages_text: List[str], doc_id: str, doc_name: str, chunk_size: int = 800, overlap: int = 150
    ) -> List[ChunkModel]:
        import time
        chunk_start = time.time()
        chunks: List[ChunkModel] = []
        total_pages = len(pages_text)
        logger.info(f"[CHUNK] Starting chunking: {total_pages} pages, target: {chunk_size} tokens/chunk, overlap: {overlap}")
        
        for page_idx, page_text in enumerate(pages_text, start=1):
            page_start = time.time()
            logger.info(f"[CHUNK] Processing page {page_idx}/{total_pages}...")
            
            # Split into words
            logger.debug(f"[CHUNK] Page {page_idx}: Splitting text into words...")
            words = page_text.split()
            word_count = len(words)
            logger.info(f"[CHUNK] Page {page_idx}: {word_count} words, {len(page_text)} characters")
            
            if word_count == 0:
                logger.warning(f"[CHUNK] Page {page_idx}: Empty page, skipping")
                continue
            
            start = 0
            page_chunks = 0
            iteration = 0
            max_iterations = word_count * 2  # Safety limit
            
            logger.debug(f"[CHUNK] Page {page_idx}: Starting chunk creation loop...")
            while start < len(words):
                iteration += 1
                if iteration > max_iterations:
                    logger.error(f"[ERROR] Page {page_idx}: Exceeded max iterations ({max_iterations}), breaking loop")
                    break
                
                if iteration % 100 == 0:
                    logger.debug(f"[CHUNK] Page {page_idx}: Iteration {iteration}, start={start}/{word_count}, chunks_created={page_chunks}")
                
                # Find end of chunk - use binary search approach for efficiency
                end = start
                current_tokens = 0
                token_check_iterations = 0
                max_token_checks = min(len(words) - start, chunk_size * 3)  # Reasonable limit
                last_token_time = time.time()
                
                # Quick estimate: try adding words in larger steps first
                estimated_words_per_token = 0.75  # Rough estimate
                estimated_end = min(start + int(chunk_size / estimated_words_per_token), len(words))
                
                logger.debug(f"[CHUNK] Page {page_idx}, Chunk {page_chunks+1}: Finding chunk end (start={start}, estimated_end={estimated_end}, max_checks={max_token_checks})...")
                
                # First, try to jump ahead if we have many words
                if estimated_end > start + 10:
                    test_range = words[start:estimated_end]
                    if test_range:
                        test_tokens = self._token_len(" ".join(test_range))
                        if test_tokens < chunk_size:
                            end = estimated_end
                            current_tokens = test_tokens
                            logger.debug(f"[CHUNK] Page {page_idx}: Jumped ahead to {end} (tokens={test_tokens})")
                
                # Now fine-tune from current position
                while end < len(words) and current_tokens < chunk_size:
                    token_check_iterations += 1
                    
                    # Safety check
                    if token_check_iterations > max_token_checks:
                        logger.warning(f"[WARN] Page {page_idx}: Token check loop exceeded limit ({max_token_checks}), using current position")
                        break
                    
                    # Performance check - warn if token calculation is taking too long
                    if token_check_iterations % 50 == 0:
                        elapsed_since_last = time.time() - last_token_time
                        if elapsed_since_last > 1.0:  # More than 1 second
                            logger.warning(f"[WARN] Page {page_idx}: Token calculation slow (iteration {token_check_iterations}, {elapsed_since_last:.2f}s)")
                    
                    # Calculate tokens for current range
                    word_range = words[start : end + 1]
                    if not word_range:
                        logger.debug(f"[CHUNK] Page {page_idx}: Empty word range at end={end}")
                        break
                    
                    token_calc_start = time.time()
                    current_tokens = self._token_len(" ".join(word_range))
                    token_calc_time = time.time() - token_calc_start
                    
                    if token_calc_time > 0.5:  # Log slow token calculations
                        logger.warning(f"[WARN] Page {page_idx}: Slow token calc ({token_calc_time:.2f}s) for {len(word_range)} words")
                    
                    last_token_time = time.time()
                    
                    if current_tokens > chunk_size:
                        logger.debug(f"[CHUNK] Page {page_idx}: Reached chunk size ({current_tokens} > {chunk_size})")
                        break
                    
                    end += 1
                    
                    # Safety: if we've added many words but tokens haven't increased much, something might be wrong
                    if end - start > chunk_size * 2 and current_tokens < chunk_size // 2:
                        logger.warning(f"[WARN] Page {page_idx}: Many words ({end-start}) but few tokens ({current_tokens}), breaking")
                        break
                
                # Extract chunk words
                chunk_words = words[start:end]
                if not chunk_words:
                    logger.warning(f"[WARN] Page {page_idx}: No words in chunk, breaking")
                    break
                
                # Create chunk with better context preservation
                chunk_text = " ".join(chunk_words)
                
                # Add page context to chunk for better retrieval
                # Include page number in text for better semantic matching
                chunk_text_with_context = f"[Page {page_idx}] {chunk_text}"
                
                chunk_id = f"{doc_id}_{uuid.uuid4().hex[:8]}"
                actual_tokens = self._token_len(chunk_text_with_context)
                
                logger.debug(f"[CHUNK] Page {page_idx}, Chunk {page_chunks+1}: Created chunk (tokens={actual_tokens}, words={len(chunk_words)}, chars={len(chunk_text)})")
                
                chunks.append(
                    ChunkModel(
                        chunk_id=chunk_id,
                        text=chunk_text_with_context,  # Use text with page context
                        page=page_idx,
                        doc_id=doc_id,
                        doc_name=doc_name,
                    )
                )
                page_chunks += 1
                
                # Move start considering overlap
                new_start = end - overlap if end - overlap > 0 else end
                if new_start == start:
                    logger.debug(f"[CHUNK] Page {page_idx}: Start position unchanged ({start}), breaking")
                    break
                if new_start >= len(words):
                    logger.debug(f"[CHUNK] Page {page_idx}: Reached end of words ({new_start} >= {len(words)}), breaking")
                    break
                
                start = new_start
            
            page_time = time.time() - page_start
            logger.info(f"[OK] Page {page_idx}: Created {page_chunks} chunks in {page_time:.2f}s (iterations: {iteration})")
        
        total_time = time.time() - chunk_start
        logger.info(f"[OK] Chunking complete: {len(chunks)} total chunks from {total_pages} pages in {total_time:.2f}s")
        return chunks
