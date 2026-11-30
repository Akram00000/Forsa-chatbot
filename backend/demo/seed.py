"""Build the fictional demo documents (French PDFs, Arabic DOCX) and ingest them when the store is empty."""
import logging
from pathlib import Path

from .content import ARABIC, FRENCH, NOTICE_AR, NOTICE_FR

logger = logging.getLogger(__name__)
# Built into the data folder: ingestion moves each file into its category folder.
DEMO_DIR = Path(__file__).resolve().parent.parent / "data" / "demo_build"


def build_documents(target: Path = DEMO_DIR) -> list[Path]:
    from docx import Document
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    target.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    paths = []
    for name, sections in FRENCH.items():
        path = target / name
        story = [Paragraph(NOTICE_FR, styles["Italic"]), Spacer(1, 12)]
        for i, (title, paragraphs) in enumerate(sections):
            if i:
                story.append(PageBreak())
            story.append(Paragraph(title, styles["Heading1"]))
            story += [Paragraph(p, styles["BodyText"]) for p in paragraphs]
        SimpleDocTemplate(str(path), pagesize=A4, title=name).build(story)
        paths.append(path)
    for name, sections in ARABIC.items():
        path = target / name
        doc = Document()
        doc.add_paragraph(NOTICE_AR)
        for title, paragraphs in sections:
            doc.add_heading(title, level=1)
            for p in paragraphs:
                doc.add_paragraph(p)
        doc.save(str(path))
        paths.append(path)
    return paths


async def seed_if_empty(ingestion_service, vectorstore) -> int:
    """Ingest the demo documents into an empty store; returns the number of documents ingested."""
    if vectorstore.count_chunks() > 0:
        return 0
    paths = build_documents()
    logger.info("[DEMO] Ingesting %d fictional demo documents", len(paths))

    for p in paths:
        await ingestion_service.ingest_path(p, enable_ocr=False)
    return len(paths)
