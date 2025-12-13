import sqlite3
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime

from models.document import DocumentMetadata

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "metadata.db"


def _ensure_db():
    """Create table and backfill missing columns without dropping data."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                path TEXT NOT NULL,
                pages INTEGER,
                chunk_count INTEGER,
                doc_type TEXT,
                partner TEXT,
                sector TEXT,
                validity_start TIMESTAMP,
                validity_end TIMESTAMP,
                linked_offer_id TEXT,
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
            """
        )
        # Add missing columns defensively
        for col in [
            ("partner", "TEXT"),
            ("sector", "TEXT"),
            ("validity_start", "TIMESTAMP"),
            ("validity_end", "TIMESTAMP"),
            ("linked_offer_id", "TEXT"),
            ("updated_at", "TIMESTAMP"),
        ]:
            try:
                conn.execute(f"ALTER TABLE documents ADD COLUMN {col[0]} {col[1]}")
            except sqlite3.OperationalError:
                pass
        conn.commit()


def upsert_document(meta: DocumentMetadata, chunk_count: Optional[int] = None) -> None:
    """Insert or update a document metadata row."""
    _ensure_db()
    chunk_count_val = chunk_count if chunk_count is not None else meta.chunk_count
    now = datetime.utcnow().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO documents (
                doc_id, filename, path, pages, chunk_count, doc_type, partner, sector,
                validity_start, validity_end, linked_offer_id, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(doc_id) DO UPDATE SET
                filename=excluded.filename,
                path=excluded.path,
                pages=excluded.pages,
                chunk_count=excluded.chunk_count,
                doc_type=excluded.doc_type,
                partner=excluded.partner,
                sector=excluded.sector,
                validity_start=excluded.validity_start,
                validity_end=excluded.validity_end,
                linked_offer_id=excluded.linked_offer_id,
                updated_at=excluded.updated_at
            """,
            (
                meta.doc_id,
                meta.filename,
                meta.path,
                meta.pages,
                chunk_count_val,
                meta.doc_type,
                meta.partner,
                meta.sector,
                meta.validity_start.isoformat() if meta.validity_start else None,
                meta.validity_end.isoformat() if meta.validity_end else None,
                meta.linked_offer_id,
                meta.created_at.isoformat() if meta.created_at else now,
                now,
            ),
        )
        conn.commit()


def _row_to_meta(row: tuple) -> DocumentMetadata:
    return DocumentMetadata(
        doc_id=row[0],
        filename=row[1],
        path=row[2],
        pages=row[3],
        chunk_count=row[4],
        doc_type=row[5],
        partner=row[6],
        sector=row[7],
        validity_start=datetime.fromisoformat(row[8]) if row[8] else None,
        validity_end=datetime.fromisoformat(row[9]) if row[9] else None,
        linked_offer_id=row[10],
        created_at=datetime.fromisoformat(row[11]) if row[11] else datetime.utcnow(),
        updated_at=datetime.fromisoformat(row[12]) if row[12] else datetime.utcnow(),
    )


def get_document(doc_id: str) -> Optional[DocumentMetadata]:
    _ensure_db()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT doc_id, filename, path, pages, chunk_count, doc_type, partner, sector,
                   validity_start, validity_end, linked_offer_id, created_at, updated_at
            FROM documents WHERE doc_id=?
            """,
            (doc_id,),
        ).fetchone()
    if not row:
        return None
    return _row_to_meta(row)


def get_by_path(path: str) -> Optional[DocumentMetadata]:
    _ensure_db()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT doc_id, filename, path, pages, chunk_count, doc_type, partner, sector,
                   validity_start, validity_end, linked_offer_id, created_at, updated_at
            FROM documents WHERE path=?
            """,
            (path,),
        ).fetchone()
    if not row:
        return None
    return _row_to_meta(row)


def list_documents(filters: Optional[Dict[str, Any]] = None) -> List[DocumentMetadata]:
    _ensure_db()
    filters = filters or {}
    clauses = []
    params = []
    for key in ["doc_type", "partner", "sector"]:
        if filters.get(key):
            clauses.append(f"{key} = ?")
            params.append(filters[key])
    if filters.get("valid_from"):
        clauses.append("validity_start >= ?")
        params.append(filters["valid_from"])
    if filters.get("valid_to"):
        clauses.append("validity_end <= ?")
        params.append(filters["valid_to"])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT doc_id, filename, path, pages, chunk_count, doc_type, partner, sector,
               validity_start, validity_end, linked_offer_id, created_at, updated_at
        FROM documents
        {where}
        ORDER BY created_at DESC
    """
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_meta(r) for r in rows]


def delete_document(doc_id: str) -> bool:
    """Delete a document from metadata store. Returns True if deleted, False if not found."""
    _ensure_db()
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        conn.commit()
        return cursor.rowcount > 0
