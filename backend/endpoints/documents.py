import logging
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse

from models.document import DocumentDetailResponse, DocumentMetadata, UploadResponse
from services import metadata as metadata_store
from services.ingestion import IngestionService
from services.vectorstore import VectorStore
from services.storage import StorageService
from services.categorization import VALID_CATEGORIES

logger = logging.getLogger(__name__)
router = APIRouter()


def get_ingestor(request: Request) -> IngestionService:
    return request.app.state.ingestion_service


def get_storage(request: Request) -> StorageService:
    return request.app.state.storage_service


def get_vectorstore(request: Request) -> VectorStore:
    return request.app.state.vectorstore


@router.get("/categories", response_model=list[str])
def list_categories():
    """List all available document categories."""
    logger.info("📋 List categories endpoint called")
    return VALID_CATEGORIES


@router.get("/documents", response_model=list[DocumentMetadata])
def list_documents(category: str | None = Query(None, description="Filter by category")):
    logger.info(f"📋 List documents endpoint called (category filter: {category})")
    try:
        docs = metadata_store.list_documents()
        if category:
            docs = [d for d in docs if d.doc_type == category]
        logger.info(f"✅ Returning {len(docs)} documents")
        return docs
    except Exception as e:
        logger.error(f"❌ Error listing documents: {e}", exc_info=True)
        raise


@router.get("/documents/{doc_id}", response_model=DocumentDetailResponse)
def document_detail(doc_id: str, vectorstore: VectorStore = Depends(get_vectorstore)):
    logger.info(f"📄 Document detail endpoint called: doc_id={doc_id}")
    try:
        meta = metadata_store.get_document(doc_id)
        if not meta:
            logger.warning(f"⚠️  Document not found: {doc_id}")
            raise HTTPException(status_code=404, detail="Document not found")
        chunks = vectorstore.get_chunks_for_doc(doc_id)
        logger.info(f"✅ Returning document detail with {len(chunks)} chunks")
        return DocumentDetailResponse(metadata=meta, chunks=chunks)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error getting document detail: {e}", exc_info=True)
        raise


@router.get("/documents/{doc_id}/file")
def document_file(doc_id: str):
    logger.info(f"📥 File download requested: doc_id={doc_id}")
    meta = metadata_store.get_document(doc_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Document not found")
    file_path = Path(meta.path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File missing on server")
    media_type = "application/pdf" if file_path.suffix.lower() == ".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    # RFC 5987 encoding so Arabic or accented file names do not break the (latin-1) HTTP header.
    from urllib.parse import quote
    ascii_name = file_path.name.encode("ascii", "ignore").decode() or "document" + file_path.suffix
    headers = {"Content-Disposition": f"inline; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(file_path.name)}"}
    return FileResponse(path=file_path, media_type=media_type, headers=headers)


@router.post("/upload", response_model=UploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    folder: str | None = None,
    ingestor: IngestionService = Depends(get_ingestor),
    storage: StorageService = Depends(get_storage),
):
    logger.info(f"📤 Upload endpoint called: filename={file.filename}, size={file.size if hasattr(file, 'size') else 'unknown'}")
    try:
        # Validate file extension
        if not file.filename.lower().endswith((".pdf", ".docx")):
            logger.warning(f"⚠️  Invalid file type: {file.filename}")
            raise HTTPException(status_code=400, detail="Only PDF or DOCX files are supported")
        
        # Clean filename: strip Word temporary lock file prefix (~$)
        clean_filename = file.filename
        if clean_filename.startswith("~$"):
            clean_filename = clean_filename[2:]  # Remove ~$ prefix
            logger.info(f"📝 Cleaned filename: {file.filename} -> {clean_filename}")
        
        # Strip hidden file prefix (.)
        if clean_filename.startswith("."):
            clean_filename = clean_filename[1:]
            logger.info(f"📝 Removed hidden prefix from filename")
        
        content = await file.read()
        
        # Check minimum file size (temp files are usually very small)
        if len(content) < 1000:  # Less than 1KB is suspicious
            logger.warning(f"⚠️  File too small ({len(content)} bytes): {file.filename}")
            raise HTTPException(
                status_code=400, 
                detail=f"Le fichier est trop petit ({len(content)} octets). Veuillez vérifier que vous avez sélectionné le bon fichier."
            )
        
        logger.info(f"✅ File received: {len(content)} bytes")
        saved_path = storage.save(clean_filename, content, subdir=folder)
        meta = await ingestor.ingest_path(Path(saved_path))
        logger.info(f"✅ Upload and ingestion complete: {meta.filename} (ID: {meta.doc_id}, Category: {meta.doc_type})")
        return UploadResponse(message="Uploaded and ingested", doc_id=meta.doc_id, filename=meta.filename)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error uploading PDF: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du traitement du fichier: {str(e)}")


@router.post("/upload-zip", response_model=dict)
async def upload_zip(
    file: UploadFile = File(...),
    ingestor: IngestionService = Depends(get_ingestor),
    storage: StorageService = Depends(get_storage),
):
    """Upload a ZIP file containing multiple documents (nested folders supported)."""
    import zipfile
    import tempfile
    import shutil
    import os

    logger.info(f"📦 ZIP Upload endpoint called: filename={file.filename}")
    
    if not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="File must be a ZIP archive (.zip)")

    try:
        # Create a temporary directory for extraction
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            zip_path = temp_path / "upload.zip"
            
            # Save the uploaded ZIP file
            content = await file.read()
            zip_path.write_bytes(content)
            
            extract_dir = temp_path / "extracted"
            extract_dir.mkdir()
            
            # Extract ZIP contents
            logger.info("📦 Extracting ZIP file...")
            try:
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    # Manually extract files to handle long paths on Windows
                    for member in zip_ref.infolist():
                        # Skip directories
                        if member.is_dir():
                            continue
                            
                        # Get original path parts
                        original_path = Path(member.filename)
                        filename = original_path.name
                        
                        # Handle extremely long filenames by truncating if needed
                        # Windows MAX_PATH is ~260 chars. We leave some buffer.
                        if len(str(extract_dir / member.filename)) > 240:
                            logger.warning(f"⚠️ Filename too long, truncating: {filename}")
                            # Keep extension, hash name or truncate to ensure uniqueness and length safety
                            name_part = filename.rsplit('.', 1)[0]
                            ext_part = filename.rsplit('.', 1)[1] if '.' in filename else ''
                            
                            # Truncate name to 50 chars + hash to keep unique
                            import hashlib
                            name_hash = hashlib.md5(name_part.encode()).hexdigest()[:8]
                            safe_name = f"{name_part[:50]}_{name_hash}.{ext_part}" if ext_part else f"{name_part[:50]}_{name_hash}"
                            
                            # Flatten structure for these edge cases to avoid deep nesting issues
                            target_path = extract_dir / safe_name
                        else:
                            target_path = extract_dir / member.filename
                        
                        # Ensure dir exists
                        target_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        # Copy content
                        with zip_ref.open(member) as source, open(target_path, "wb") as target:
                            shutil.copyfileobj(source, target)
                            
            except zipfile.BadZipFile:
                raise HTTPException(status_code=400, detail="Invalid or corrupted ZIP file")
            
            logger.info(f"📦 ZIP extracted to {extract_dir}. Starting batch ingestion...")
            
            # Ingest all files in the extracted directory
            # recursive=True is handled by ingest_directory using rglob
            ingested_docs = await ingestor.ingest_directory(extract_dir, enable_ocr=False)
            
            count = len(ingested_docs)
            logger.info(f"✅ Batch ingestion complete. Processed {count} documents.")
            
            return {
                "message": f"Successfully processed {count} documents from ZIP archive.",
                "count": count,
                "documents": [
                    {"doc_id": d.doc_id, "filename": d.filename, "category": d.doc_type} 
                    for d in ingested_docs
                ]
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error processing ZIP upload: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing ZIP: {str(e)}")


@router.patch("/documents/{doc_id}/category")
async def update_category(
    doc_id: str,
    category: str = Query(..., description="Category to assign"),
):
    """Update document category manually."""
    logger.info(f"📝 Update category endpoint called: doc_id={doc_id}, category={category}")
    try:
        from services.categorization import VALID_CATEGORIES
        
        if category not in VALID_CATEGORIES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid category. Must be one of: {', '.join(VALID_CATEGORIES)}"
            )
        
        meta = metadata_store.get_document(doc_id)
        if not meta:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Update category
        meta.doc_type = category
        meta.updated_at = datetime.utcnow()
        metadata_store.upsert_document(meta)
        
        logger.info(f"✅ Category updated: {doc_id} -> {category}")
        return {"message": "Category updated successfully", "doc_id": doc_id, "category": category}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error updating category: {e}", exc_info=True)
        raise


@router.delete("/documents/{doc_id}")
async def delete_document(
    doc_id: str,
    delete_file: bool = Query(False, description="Also delete the file from disk"),
    vectorstore: VectorStore = Depends(get_vectorstore),
):
    """Delete a document from the system."""
    logger.info(f"🗑️ Delete document endpoint called: doc_id={doc_id}, delete_file={delete_file}")
    try:
        # Get document metadata first
        meta = metadata_store.get_document(doc_id)
        if not meta:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Delete from vector store
        chunks_deleted = vectorstore.delete_chunks_for_doc(doc_id)
        logger.info(f"✅ Deleted {chunks_deleted} chunks from vector store")
        
        # Delete from metadata store
        deleted = metadata_store.delete_document(doc_id)
        if not deleted:
            logger.warning(f"⚠️  Document not found in metadata store: {doc_id}")
        
        # Optionally delete the file
        file_deleted = False
        if delete_file and meta.path:
            file_path = Path(meta.path)
            if file_path.exists():
                file_path.unlink()
                file_deleted = True
                logger.info(f"✅ Deleted file from disk: {file_path}")
        
        logger.info(f"✅ Document deleted: {doc_id}")
        return {
            "message": "Document deleted successfully",
            "doc_id": doc_id,
            "chunks_deleted": chunks_deleted,
            "file_deleted": file_deleted
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error deleting document: {e}", exc_info=True)
        raise
