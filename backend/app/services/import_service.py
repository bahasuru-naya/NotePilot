import html
import io
import os
from pathlib import Path

from docx import Document
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from app.core.config import get_settings

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


async def extract_document_content(file: UploadFile) -> tuple[str, str]:
    """
    Validate uploaded file type/size and safely extract plain text -> semantic HTML.
    Returns (title, html_content).
    """
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    raw_filename = os.path.basename(file.filename or "imported_note.txt")
    ext = Path(raw_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: .pdf, .docx, .txt, .md",
        )

    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
        )

    title = Path(raw_filename).stem.replace("_", " ").replace("-", " ").strip() or "Imported Note"

    try:
        if ext in {".txt", ".md"}:
            text = data.decode("utf-8", errors="replace")
        elif ext == ".pdf":
            reader = PdfReader(io.BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            text = "\n\n".join(p.strip() for p in pages if p.strip())
        elif ext == ".docx":
            doc = Document(io.BytesIO(data))
            text = "\n\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
        else:
            text = ""
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not parse uploaded document content.",
        )

    paragraphs = [line.strip() for line in text.splitlines() if line.strip()]
    html_content = "".join(f"<p>{html.escape(p)}</p>" for p in paragraphs) or "<p></p>"
    return title[:255], html_content
