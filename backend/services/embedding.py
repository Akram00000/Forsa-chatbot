import logging
import os
from typing import List

import numpy as np
import requests
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self):
        # Default to sentence-transformers (fast, reliable, uses Hugging Face models)
        self.backend = os.getenv("EMBEDDING_BACKEND", "sentence-transformers")
        self.model_name = os.getenv("SENTENCE_MODEL_NAME", "BAAI/bge-m3")  # Strong multilingual retriever
        self._model = None
        self.use_bge = "bge" in self.model_name.lower()
        self.bge_query_prefix = os.getenv("BGE_QUERY_PREFIX", "query: ")
        self.bge_passage_prefix = os.getenv("BGE_PASSAGE_PREFIX", "passage: ")
        
        if self.backend == "sentence-transformers":
            logger.info(f"[EMBED] Loading sentence-transformers model: {self.model_name}...")
            try:
                self._model = SentenceTransformer(self.model_name)
                logger.info(f"[OK] SentenceTransformer model loaded: {self.model_name}")
                logger.info(f"[INFO] Model dimension: {self._model.get_sentence_embedding_dimension()}")
            except Exception as e:
                logger.error(f"[ERROR] Failed to load sentence-transformers model: {e}", exc_info=True)
                raise
        else:
            logger.warning(f"[WARN] Unknown embedding backend: {self.backend}. Using sentence-transformers.")
            self.backend = "sentence-transformers"
            self._model = SentenceTransformer(self.model_name)

    def _encode_texts(self, texts: List[str], prefix: str | None = None) -> List[List[float]]:
        import time
        total = len(texts)
        logger.info(f"[EMBED] Starting embedding generation for {total} text(s) using {self.backend} ({self.model_name})")
        
        # Handle empty list case
        if total == 0:
            logger.warning("[EMBED] No texts to embed, returning empty list")
            return []

        payload = texts
        if prefix:
            payload = [f"{prefix}{t}" for t in texts]

        start_time = time.time()
        embeddings = self._model.encode(
            payload,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=total > 10,
            batch_size=32,
        )
        elapsed = time.time() - start_time
        avg_time = elapsed / total if total > 0 else 0
        logger.info(f"[OK] Generated {len(embeddings)} embeddings in {elapsed:.1f}s (avg {avg_time:.3f}s/text, shape: {embeddings.shape})")
        return embeddings.tolist()

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        # Default: treat as passages/doc chunks
        prefix = self.bge_passage_prefix if self.use_bge else None
        return self._encode_texts(texts, prefix=prefix)

    def embed_text(self, text: str) -> List[float]:
        return self.embed_texts([text])[0]

    def embed_passages(self, texts: List[str]) -> List[List[float]]:
        prefix = self.bge_passage_prefix if self.use_bge else None
        return self._encode_texts(texts, prefix=prefix)

    def embed_query(self, text: str) -> List[float]:
        texts = [text]
        prefix = self.bge_query_prefix if self.use_bge else None
        return self._encode_texts(texts, prefix=prefix)[0]

