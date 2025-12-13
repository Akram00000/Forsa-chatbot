"""
OCR helpers using Tesseract. Designed for NGBSS diagrams/images.
"""
from typing import List
import os
from pathlib import Path
import pytesseract
from PIL import Image
import io
import logging

logger = logging.getLogger(__name__)

DEFAULT_TESSDATA_DIR = Path(r"C:\Program Files\Tesseract-OCR\tessdata")
_warned_no_tessdata = False
_warned_missing_langs = False


def _find_tessdata_dir() -> Path | None:
    """Return a tessdata directory if it exists, else None."""
    candidates = []

    env_prefix = os.environ.get("TESSDATA_PREFIX")
    if env_prefix:
        env_path = Path(env_prefix)
        # Prefer an explicit tessdata subfolder first, then the provided path
        candidates.append(env_path / "tessdata")
        candidates.append(env_path)

    candidates.append(DEFAULT_TESSDATA_DIR)
    candidates.append(DEFAULT_TESSDATA_DIR.parent / "tessdata")

    for c in candidates:
        if c.exists() and c.is_dir():
            return c
    return None


def _ensure_tessdata_prefix() -> Path | None:
    """
    Ensure Tesseract knows where its language data lives on Windows installs.
    Uses TESSDATA_PREFIX if set, otherwise tries the default install path.
    Returns the resolved tessdata directory or None if not found.
    """
    tessdata_dir = _find_tessdata_dir()
    if not tessdata_dir:
        return None

    # Keep TESSDATA_PREFIX pointed directly at the tessdata folder to avoid
    # Windows quoting issues when pytesseract builds the CLI arguments.
    if os.environ.get("TESSDATA_PREFIX") != str(tessdata_dir):
        os.environ["TESSDATA_PREFIX"] = str(tessdata_dir)
        logger.info(f"[OCR] Set TESSDATA_PREFIX={tessdata_dir}")
    return tessdata_dir


def _lang_candidates() -> List[str | None]:
    """Return preferred OCR language fallbacks."""
    langs = []
    env_langs = os.getenv("TESSERACT_LANGS")
    if env_langs:
        langs.append(env_langs)
    langs.extend(["fra+ara", "fra", "ara", "eng", None])
    seen = set()
    deduped = []
    for lang in langs:
        if lang in seen:
            continue
        seen.add(lang)
        deduped.append(lang)
    return deduped


def ocr_images_to_text(images: List[bytes]) -> List[str]:
    texts: List[str] = []
    global _warned_no_tessdata, _warned_missing_langs

    tessdata_dir = _ensure_tessdata_prefix()
    if not tessdata_dir:
        if not _warned_no_tessdata:
            logger.warning("[OCR] tessdata directory not found. Skipping OCR for images.")
            _warned_no_tessdata = True
        return texts

    # Discover installed languages (.traineddata files) to avoid noisy failures.
    installed_langs = {p.stem for p in tessdata_dir.glob("*.traineddata")}
    if not installed_langs:
        if not _warned_missing_langs:
            logger.warning(f"[OCR] No traineddata files found in {tessdata_dir}. Skipping OCR.")
            _warned_missing_langs = True
        return texts

    lang_order = _lang_candidates()

    for img_bytes in images:
        try:
            img = Image.open(io.BytesIO(img_bytes))
            if img.width * img.height < 5000:
                continue  # skip tiny images
            ocr_text = None
            for lang in lang_order:
                # Skip lang combos if files are missing
                if lang:
                    parts = lang.split("+")
                    if not all(part in installed_langs for part in parts):
                        continue
                try:
                    kwargs = {"lang": lang} if lang else {}
                    # Rely on TESSDATA_PREFIX; avoid passing --tessdata-dir with quotes,
                    # which can be misinterpreted by the Windows tesseract binary.
                    ocr_text = pytesseract.image_to_string(img, **kwargs)
                    if ocr_text.strip():
                        break
                except pytesseract.TesseractError as te:
                    logger.warning(f"[OCR] Tesseract error (lang={lang or 'auto'}): {te}")
                    continue
            if ocr_text and ocr_text.strip():
                texts.append(ocr_text.strip())
        except Exception as e:
            logger.warning(f"[OCR] Failed OCR on image: {e}")
    return texts
