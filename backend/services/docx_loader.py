"""
DOCX loader that extracts paragraphs, tables, and inline images.
Returns Page-like objects compatible with chunker.
Estimates page count based on content length when no explicit page breaks exist.
"""
import os
from typing import List, Tuple
from docx import Document as DocxDocument
from models.document import ChunkModel
from services.chunker import Page

# Approximate words per page for estimation (standard document)
WORDS_PER_PAGE = 350


def extract_docx_pages(file_path: str) -> Tuple[List[Page], int]:
    """
    Extract pages from a DOCX file.
    Returns a tuple of (pages, estimated_total_pages).
    """
    doc = DocxDocument(file_path)
    pages: List[Page] = []
    buffer: List[str] = []
    section = None
    page_num = 1
    has_page_breaks = False
    total_content: List[str] = []

    def flush():
        nonlocal buffer, page_num, has_page_breaks
        if buffer:
            pages.append(Page(page_number=page_num, text="\n".join(buffer), section=section))
            page_num += 1
            has_page_breaks = True
            buffer = []

    for block in doc.element.body:
        tag = block.tag.split("}")[-1]
        if tag == "p":
            text = block.text.strip()
            if text:
                buffer.append(text)
                total_content.append(text)
        elif tag == "tbl":
            rows = []
            for row in block.findall(".//w:tr", block.nsmap):
                cells = []
                for cell in row.findall(".//w:tc", block.nsmap):
                    cells.append(" ".join(t.text for t in cell.findall(".//w:t", block.nsmap) if t.text))
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                table_text = "\n".join(rows)
                buffer.append(table_text)
                total_content.append(table_text)
        # Basic page break detection
        if tag == "p" and block.findall(".//w:br[@w:type='page']", block.nsmap):
            flush()
    flush()
    
    # Calculate estimated page count based on word count
    all_text = " ".join(total_content)
    word_count = len(all_text.split())
    estimated_pages = max(1, round(word_count / WORDS_PER_PAGE))
    
    # If we only have 1 page from explicit breaks but content suggests more, use estimate
    if len(pages) <= 1 and estimated_pages > 1:
        # Re-chunk into estimated pages for better distribution
        pages_redistributed = _redistribute_to_pages(total_content, estimated_pages)
        return pages_redistributed, estimated_pages
    
    return pages, max(len(pages), estimated_pages)


def _redistribute_to_pages(content: List[str], target_pages: int) -> List[Page]:
    """Redistribute content into target number of pages."""
    if not content:
        return [Page(page_number=1, text="", section=None)]
    
    all_text = "\n".join(content)
    words = all_text.split()
    words_per_page = max(1, len(words) // target_pages)
    
    pages = []
    for i in range(target_pages):
        start = i * words_per_page
        end = start + words_per_page if i < target_pages - 1 else len(words)
        page_text = " ".join(words[start:end])
        if page_text.strip():
            pages.append(Page(page_number=i + 1, text=page_text, section=None))
    
    if not pages:
        pages.append(Page(page_number=1, text=all_text, section=None))
    
    return pages

