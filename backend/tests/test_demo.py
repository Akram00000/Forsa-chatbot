"""End-to-end checks on the fictional demo corpus, in retrieval-only mode (no LLM key needed).

Run from backend/: pytest. Set SENTENCE_MODEL_NAME to a smaller model to speed things up, e.g.
sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2.
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("LLM_PROVIDER", "none")
os.environ.setdefault("CHROMA_COLLECTION", "smart_offer_finder_tests")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    import app as backend
    with TestClient(backend.app) as c:  # runs the startup hook, which ingests the demo documents
        yield c


def test_health_reports_retrieval_only(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["llm"].startswith("none") and h["chunks"] > 0


def test_french_question_cites_the_right_document(client):
    r = client.post("/api/chat", json={"query": "Quel est le prix de la Fibre 300 Mbps ?"}).json()
    assert "3 600" in r["answer"]
    assert any("Fibre Maison" in s["doc_name"] for s in r["sources"])


def test_procedure_question(client):
    r = client.post("/api/chat", json={"query": "Quels sont les frais de résiliation pendant l'engagement ?"}).json()
    assert "50 %" in r["answer"] and r["sources"]


def test_arabic_question_answers_in_arabic(client):
    r = client.post("/api/chat", json={"query": "متى يجب دفع الفاتورة؟"}).json()
    assert r["direction"] == "rtl"
    assert any("الدفع" in s["doc_name"] or "Paiement" in s["doc_name"] for s in r["sources"])


def test_keyword_search_finds_exact_offer_names(client):
    hits = client.get("/api/search/keyword", params={"q": "4G Box Illimitée"}).json()
    assert hits and "4G Box" in hits[0]["doc_name"]


def test_documents_and_file_download(client):
    docs = client.get("/api/documents").json()
    assert len(docs) >= 10
    for d in docs:  # includes the Arabic file names
        r = client.get(f"/api/documents/{d['doc_id']}/file")
        assert r.status_code == 200 and len(r.content) > 500
