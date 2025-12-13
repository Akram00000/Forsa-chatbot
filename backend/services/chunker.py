"""
Chunking utilities for PDF/DOCX pages with token-aware splitting and smart merges.
"""

from typing import List, Iterable
import uuid
import tiktoken

from models.document import ChunkModel

ENCODER = tiktoken.get_encoding("cl100k_base")


class Page:
    def __init__(self, page_number: int, text: str, section: str | None = None):
        self.page_number = page_number
        self.text = text
        self.section = section


def _token_len(text: str) -> int:
    return len(ENCODER.encode(text))


def chunk_tokens(
    pages: Iterable[Page],
    chunk_size: int = 480,
    overlap: int = 120,
) -> List[ChunkModel]:
    """Token-based chunking preserving page context."""
    chunks: List[ChunkModel] = []
    for page in pages:
        words = page.text.split()
        start = 0
        while start < len(words):
            end = min(len(words), start + chunk_size)
            while end < len(words) and _token_len(" ".join(words[start:end])) > chunk_size and end > start:
                end -= 1
            text = " ".join(words[start:end])
            chunks.append(
                ChunkModel(
                    chunk_id=str(uuid.uuid4()),
                    text=text,
                    page=page.page_number,
                    doc_id="",  # filled later
                    doc_name="",
                    section=page.section,
                )
            )
            if end == len(words):
                break
            start = max(end - overlap, start + 1)
    return chunks
