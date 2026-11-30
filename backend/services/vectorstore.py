import os
from pathlib import Path
from typing import List, Optional

import chromadb
from chromadb.api.types import Documents, Embeddings, Metadatas

from models.document import ChunkModel


class VectorStore:
    def __init__(self):
        host = os.getenv("CHROMA_HOST", "").strip()
        port = os.getenv("CHROMA_PORT", "").strip()
        self.collection_name = os.getenv("CHROMA_COLLECTION", "smart_offer_finder")
        
        # Use embedded mode if CHROMA_HOST is not set or empty
        if not host or not port:
            # Embedded mode - store data locally
            base_dir = Path(__file__).resolve().parent.parent / "data" / "chroma"
            base_dir.mkdir(parents=True, exist_ok=True)
            self.client = chromadb.PersistentClient(path=str(base_dir), settings=chromadb.Settings(anonymized_telemetry=False))
            print(f"✅ Using ChromaDB embedded mode (data stored in {base_dir})")
        else:
            # Server mode
            port_int = int(port)
            self.client = chromadb.HttpClient(host=host, port=port_int, settings=chromadb.Settings(anonymized_telemetry=False))
            print(f"✅ Using ChromaDB server mode ({host}:{port_int})")
        
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"}
        )

    def add_chunks(
        self,
        doc_id: str,
        doc_name: str,
        chunks: List[ChunkModel],
        embeddings: List[List[float]],
        meta: dict | None = None,
    ) -> None:
        ids = [chunk.chunk_id for chunk in chunks]
        documents: Documents = [chunk.text for chunk in chunks]
        metadatas: Metadatas = []
        for chunk in chunks:
            # Build metadata dict, filtering out None values (ChromaDB doesn't accept None)
            chunk_meta = {
                "doc_id": doc_id,
                "doc_name": doc_name,
                "page": chunk.page,
                "chunk_id": chunk.chunk_id,
            }
            # Add optional fields only if they are not None
            if chunk.section is not None:
                chunk_meta["section"] = chunk.section
            if meta:
                if meta.get("doc_type") is not None:
                    chunk_meta["doc_type"] = meta["doc_type"]
                if meta.get("partner") is not None:
                    chunk_meta["partner"] = meta["partner"]
                if meta.get("sector") is not None:
                    chunk_meta["sector"] = meta["sector"]
                if meta.get("validity_start") is not None:
                    chunk_meta["validity_start"] = meta["validity_start"]
                if meta.get("validity_end") is not None:
                    chunk_meta["validity_end"] = meta["validity_end"]
            metadatas.append(chunk_meta)
        self.collection.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=documents)

    def similarity_search(
        self, query_embedding: List[float], top_k: int = 5, where: Optional[dict] = None
    ) -> List[ChunkModel]:
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=["metadatas", "documents", "distances"],
        )
        chunks: List[ChunkModel] = []
        if not results or not results.get("ids"):
            return chunks

        metadatas = results.get("metadatas", [[]])[0]
        documents = results.get("documents", [[]])[0]
        distances = results.get("distances", [[]])[0]
        ids = results.get("ids", [[]])[0]

        for meta, doc, dist, cid in zip(metadatas, documents, distances, ids):
            score = 1 - dist if dist is not None else None
            chunks.append(
                ChunkModel(
                    chunk_id=cid,
                    text=doc,
                    page=meta.get("page", 0),
                    doc_id=meta.get("doc_id", ""),
                    doc_name=meta.get("doc_name", ""),
                    score=score,
                    section=meta.get("section"),
                    doc_type=meta.get("doc_type"),
                    partner=meta.get("partner"),
                    sector=meta.get("sector"),
                )
            )
        return chunks

    def get_chunks_for_doc(self, doc_id: str) -> List[ChunkModel]:
        res = self.collection.get(where={"doc_id": doc_id}, include=["metadatas", "documents"])
        chunks: List[ChunkModel] = []
        if not res or not res.get("ids"):
            return chunks
        metadatas = res.get("metadatas", [])
        documents = res.get("documents", [])
        ids = res.get("ids", [])
        for cid, meta, doc in zip(ids, metadatas, documents):
            chunks.append(
                ChunkModel(
                    chunk_id=cid,
                    text=doc,
                    page=meta.get("page", 0),
                    doc_id=meta.get("doc_id", ""),
                    doc_name=meta.get("doc_name", ""),
                    section=meta.get("section"),
                    doc_type=meta.get("doc_type"),
                    partner=meta.get("partner"),
                    sector=meta.get("sector"),
                )
            )
        return chunks
    
    def count_chunks(self) -> int:
        """Get total number of chunks in the collection."""
        try:
            res = self.collection.get(limit=1)  # Just check if collection exists and has data
            if res and res.get("ids"):
                # Get count by querying all (with limit, but we just want to know if there's data)
                all_res = self.collection.get()
                return len(all_res.get("ids", [])) if all_res else 0
            return 0
        except Exception:
            return 0
    
    def delete_chunks_for_doc(self, doc_id: str) -> int:
        """Delete all chunks for a document. Returns the number of chunks deleted."""
        try:
            # First get the chunks to count them
            res = self.collection.get(where={"doc_id": doc_id}, include=["metadatas"])
            if not res or not res.get("ids"):
                return 0
            
            chunk_ids = res["ids"]
            count = len(chunk_ids)
            
            # Delete the chunks
            self.collection.delete(ids=chunk_ids)
            return count
        except Exception as e:
            print(f"Error deleting chunks for doc {doc_id}: {e}")
            return 0
