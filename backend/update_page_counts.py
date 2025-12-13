"""
Utility script to update page counts for existing documents in the database.
Run this after the docx_loader fix to update existing DOCX documents.
"""
import sqlite3
from pathlib import Path
try:
    import fitz  # PyMuPDF
except ImportError:
    import pymupdf as fitz
from docx import Document as DocxDocument

DATA_DIR = Path(__file__).resolve().parent / "data"
DB_PATH = DATA_DIR / "metadata.db"

# Approximate words per page for DOCX estimation
WORDS_PER_PAGE = 350


def get_pdf_page_count(file_path: str) -> int:
    """Get actual page count from PDF."""
    try:
        doc = fitz.open(file_path)
        count = len(doc)
        doc.close()
        return count
    except Exception as e:
        print(f"Error reading PDF {file_path}: {e}")
        return 0


def get_docx_page_count(file_path: str) -> int:
    """Estimate page count from DOCX based on word count."""
    try:
        doc = DocxDocument(file_path)
        text_content = []
        
        for block in doc.element.body:
            tag = block.tag.split("}")[-1]
            if tag == "p":
                text = block.text.strip()
                if text:
                    text_content.append(text)
            elif tag == "tbl":
                for row in block.findall(".//w:tr", block.nsmap):
                    for cell in row.findall(".//w:tc", block.nsmap):
                        cell_text = " ".join(t.text for t in cell.findall(".//w:t", block.nsmap) if t.text)
                        if cell_text:
                            text_content.append(cell_text)
        
        all_text = " ".join(text_content)
        word_count = len(all_text.split())
        estimated_pages = max(1, round(word_count / WORDS_PER_PAGE))
        return estimated_pages
    except Exception as e:
        print(f"Error reading DOCX {file_path}: {e}")
        return 1


def update_document_pages():
    """Update page counts for all documents in the database."""
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute("SELECT doc_id, filename, path, pages FROM documents")
    documents = cursor.fetchall()
    
    updated = 0
    for doc_id, filename, path, current_pages in documents:
        file_path = Path(path)
        
        if not file_path.exists():
            print(f"⚠️  File not found: {filename} at {path}")
            continue
        
        ext = file_path.suffix.lower()
        
        if ext == ".pdf":
            new_pages = get_pdf_page_count(str(file_path))
        elif ext == ".docx":
            new_pages = get_docx_page_count(str(file_path))
        else:
            print(f"⏭️  Skipping unsupported file type: {filename}")
            continue
        
        if new_pages != current_pages and new_pages > 0:
            conn.execute(
                "UPDATE documents SET pages = ?, updated_at = datetime('now') WHERE doc_id = ?",
                (new_pages, doc_id)
            )
            print(f"✅ Updated {filename}: {current_pages} -> {new_pages} pages")
            updated += 1
        else:
            print(f"⏭️  No change for {filename}: {current_pages} pages")
    
    conn.commit()
    conn.close()
    
    print(f"\n📊 Summary: Updated {updated} documents out of {len(documents)}")


if __name__ == "__main__":
    print("🔄 Updating document page counts...")
    print("=" * 50)
    update_document_pages()
    print("=" * 50)
    print("✅ Done!")
