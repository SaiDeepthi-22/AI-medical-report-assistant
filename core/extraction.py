"""Upload validation and text extraction (PDF text layer, OCR for images / scanned PDFs, TXT)."""
from __future__ import annotations

import io
import os
from pathlib import Path

import pdfplumber
from PIL import Image, ImageOps

from . import config

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}
MIN_TEXT_CHARS = 20


class ExtractionError(Exception):
    """Raised with a user-friendly message when a file cannot be accepted or read."""


def validate_upload(filename: str, data: bytes) -> str:
    """Check size, extension and file signature. Returns 'pdf', 'image' or 'text'."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ExtractionError("Unsupported file type. Upload a PDF, JPG, PNG or TXT file.")
    if not data:
        raise ExtractionError("The uploaded file is empty.")
    limit = config.max_upload_mb() * 1024 * 1024
    if len(data) > limit:
        raise ExtractionError(f"File is too large. The limit is {config.max_upload_mb()} MB.")
    if ext == ".pdf":
        if not data.startswith(b"%PDF"):
            raise ExtractionError("This file is not a valid PDF.")
        return "pdf"
    if ext == ".png":
        if not data.startswith(b"\x89PNG"):
            raise ExtractionError("This file is not a valid PNG image.")
        return "image"
    if ext in (".jpg", ".jpeg"):
        if not data.startswith(b"\xff\xd8"):
            raise ExtractionError("This file is not a valid JPG image.")
        return "image"
    if b"\x00" in data[:2048]:
        raise ExtractionError("This does not look like a plain-text file.")
    return "text"


def _configure_tesseract():
    import pytesseract

    cmd = config.tesseract_cmd()
    if not cmd:
        default_win = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        if os.name == "nt" and os.path.exists(default_win):
            cmd = default_win
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    return pytesseract


def _preprocess(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img).convert("L")
    if min(img.size) < 1000:  # small scans OCR badly; upscale
        scale = 1000 / min(img.size)
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    return ImageOps.autocontrast(img)


def ocr_image(img: Image.Image) -> str:
    pytesseract = _configure_tesseract()
    try:
        return pytesseract.image_to_string(_preprocess(img), config="--psm 6")
    except pytesseract.TesseractNotFoundError as exc:
        raise ExtractionError(
            "Tesseract OCR is not installed or not found. Install it (see README) or set "
            "TESSERACT_CMD in your .env file. PDFs with selectable text and TXT files work "
            "without OCR."
        ) from exc


def _extract_pdf(data: bytes) -> tuple[str, str]:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = pdf.pages[: config.MAX_PDF_PAGES]
            text = "\n".join((p.extract_text() or "") for p in pages)
            if len(text.strip()) >= MIN_TEXT_CHARS:
                return text, "pdf-text"
            # scanned PDF: render pages and OCR them
            ocr_parts = [ocr_image(p.to_image(resolution=200).original) for p in pages]
            return "\n".join(ocr_parts), "pdf-ocr"
    except ExtractionError:
        raise
    except Exception as exc:  # corrupted / encrypted PDFs
        raise ExtractionError(
            "Could not read this PDF (it may be corrupted or password-protected)."
        ) from exc


def extract_text(filename: str, data: bytes) -> tuple[str, str, str]:
    """Return (text, file_type, method). Raises ExtractionError on any problem."""
    file_type = validate_upload(filename, data)
    if file_type == "pdf":
        text, method = _extract_pdf(data)
    elif file_type == "image":
        try:
            img = Image.open(io.BytesIO(data))
            img.load()
        except Exception as exc:
            raise ExtractionError("Could not open this image file.") from exc
        text, method = ocr_image(img), "ocr"
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        method = "text"
    text = text.replace("\x00", "").strip()
    if len(text) < MIN_TEXT_CHARS:
        raise ExtractionError(
            "No readable text was found in this file. For photos, use a sharp, well-lit image."
        )
    return text, file_type, method
