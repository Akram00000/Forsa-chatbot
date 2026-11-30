# Smart Offer Finder

Multilingual retrieval-augmented generation (RAG) assistant for Algérie Télécom support agents. It answers questions about offers and procedures in Arabic and French from internal documents, and every answer cites its source.

## Demo

Run hybrid retrieval over sample support policies and inspect the cited answer. The demo uses fictional documents.

[Open the case study and interactive demo](https://portfolio-main-akram00000s-projects.vercel.app/work/forsa-rag)

## Key concepts

- **Document ingestion:** PDF, DOCX and scanned pages (OCR) are chunked with metadata such as category, page and source.
- **Hybrid retrieval:** dense multilingual embeddings are fused with accent- and script-normalised keyword and fuzzy matching, so exact offer names are never missed.
- **Grounded generation:** the LLM answers only from retrieved chunks and cites them.

## Tech stack

Python · FastAPI · LangChain · ChromaDB · bge-m3 embeddings · DeepSeek API · PyMuPDF · React · TypeScript · Docker
