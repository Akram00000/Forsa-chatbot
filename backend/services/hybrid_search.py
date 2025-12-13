"""
Hybrid search: semantic (vector) + keyword/fuzzy + filters.
Enhanced keyword matching for finding all occurrences.
"""
import re
import unicodedata
from typing import List, Dict, Any, Set
from rapidfuzz import fuzz

from models.document import ChunkModel
from services.vectorstore import VectorStore
from services import metadata as metadata_store


def normalize_text(text: str) -> str:
    """Normalize text for better matching (remove accents, lowercase)."""
    # Normalize unicode characters
    text = unicodedata.normalize('NFD', text)
    # Remove diacritics/accents
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return text.lower().strip()


def keyword_in_text(keyword: str, text: str) -> bool:
    """Check if keyword appears in text (case-insensitive, accent-insensitive)."""
    norm_keyword = normalize_text(keyword)
    norm_text = normalize_text(text)
    return norm_keyword in norm_text


def count_keyword_occurrences(keyword: str, text: str) -> int:
    """Count how many times keyword appears in text."""
    norm_keyword = normalize_text(keyword)
    norm_text = normalize_text(text)
    if not norm_keyword:
        return 0
    return norm_text.count(norm_keyword)


class HybridSearchService:
    def __init__(self, vectorstore: VectorStore):
        self.vectorstore = vectorstore

    def search(self, query_embedding: List[float], raw_query: str, top_k: int = 10, filters: Dict[str, Any] | None = None):
        filters = filters or {}
        MIN_RELEVANCE_THRESHOLD = 0.20  # Lowered for better recall
        
        # 1. Get semantic search results (get more to have a larger pool)
        where = {k: v for k, v in filters.items() if v}
        semantic = self.vectorstore.similarity_search(query_embedding, top_k=top_k * 5, where=where or None)
        
        # 2. Also do direct keyword search in stored chunks
        # Get all chunks and filter by keyword (for smaller datasets)
        all_chunks = self._get_all_chunks_with_keyword(raw_query, filters=filters)
        
        # 3. Merge semantic and keyword results
        seen_chunk_ids: Set[str] = set()
        merged_chunks: List[ChunkModel] = []
        
        # Add semantic results first
        for ch in semantic:
            if ch.chunk_id not in seen_chunk_ids:
                seen_chunk_ids.add(ch.chunk_id)
                merged_chunks.append(ch)
        
        # Add keyword-matched chunks that weren't in semantic results
        for ch in all_chunks:
            if ch.chunk_id not in seen_chunk_ids:
                seen_chunk_ids.add(ch.chunk_id)
                # Give keyword matches a base score
                ch.score = 0.5  # Moderate base score for keyword matches
                merged_chunks.append(ch)
        
        # 4. Calculate keyword match scores and boost
        query_words = [w.strip() for w in raw_query.lower().split() if len(w.strip()) >= 2]
        
        for ch in merged_chunks:
            base_score = ch.score or 0
            keyword_score = 0
            
            # Check for keyword matches in text
            text_lower = normalize_text(ch.text)
            
            # Exact phrase match gets highest boost
            if normalize_text(raw_query) in text_lower:
                keyword_score += 0.4
            
            # Individual word matches
            words_found = 0
            for word in query_words:
                norm_word = normalize_text(word)
                if norm_word in text_lower:
                    words_found += 1
                    # Count occurrences for additional boost
                    occurrences = count_keyword_occurrences(word, ch.text)
                    keyword_score += min(0.05 * occurrences, 0.15)  # Cap per-word boost
            
            # Boost based on percentage of query words found
            if query_words:
                word_coverage = words_found / len(query_words)
                keyword_score += word_coverage * 0.2
            
            # Metadata fuzzy matching (filename, category)
            meta_score = max(
                fuzz.partial_ratio(raw_query.lower(), (ch.doc_name or "").lower()) / 100,
                fuzz.partial_ratio(raw_query.lower(), (ch.doc_type or "").lower()) / 100,
            )
            if meta_score > 0.5:
                keyword_score += meta_score * 0.1
            
            # Combine scores
            ch.score = min(1.0, base_score + keyword_score)
        
        # 5. Filter by minimum threshold
        filtered = [ch for ch in merged_chunks if (ch.score or 0) >= MIN_RELEVANCE_THRESHOLD]
        
        # 6. Sort by score descending
        filtered.sort(key=lambda c: c.score or 0, reverse=True)
        
        return filtered[:top_k]
    
    def _get_all_chunks_with_keyword(self, keyword: str, filters: Dict[str, Any] | None = None) -> List[ChunkModel]:
        """Get all chunks that contain the keyword (direct text search)."""
        filters = filters or {}
        try:
            # Get all chunks from vectorstore
            all_res = self.vectorstore.collection.get(
                include=["metadatas", "documents"]
            )
            
            if not all_res or not all_res.get("ids"):
                return []
            
            chunks: List[ChunkModel] = []
            ids = all_res.get("ids", [])
            metadatas = all_res.get("metadatas", [])
            documents = all_res.get("documents", [])
            
            for cid, meta, doc in zip(ids, metadatas, documents):
                # Apply metadata filters if provided
                if filters:
                    match = True
                    for key, val in filters.items():
                        if val is None:
                            continue
                        if str(meta.get(key, "")).lower() != str(val).lower():
                            match = False
                            break
                    if not match:
                        continue
                # Check if keyword is in the document text
                if keyword_in_text(keyword, doc or ""):
                    chunks.append(
                        ChunkModel(
                            chunk_id=cid,
                            text=doc or "",
                            page=meta.get("page", 0) if meta else 0,
                            doc_id=meta.get("doc_id", "") if meta else "",
                            doc_name=meta.get("doc_name", "") if meta else "",
                            section=meta.get("section") if meta else None,
                            doc_type=meta.get("doc_type") if meta else None,
                            partner=meta.get("partner") if meta else None,
                            sector=meta.get("sector") if meta else None,
                            score=0.5,  # Base score for keyword match
                        )
                    )
            
            return chunks
        except Exception as e:
            print(f"Error in keyword search: {e}")
            return []

    def keyword_search(self, keyword: str, top_k: int = 20) -> List[ChunkModel]:
        """Direct keyword search without semantic component."""
        chunks = self._get_all_chunks_with_keyword(keyword)
        
        # Score by number of occurrences
        for ch in chunks:
            occurrences = count_keyword_occurrences(keyword, ch.text)
            ch.score = min(1.0, 0.3 + (occurrences * 0.1))
        
        # Sort by score
        chunks.sort(key=lambda c: c.score or 0, reverse=True)
        
        return chunks[:top_k]
