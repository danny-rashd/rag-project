from __future__ import annotations

from anthropic import Anthropic
from sqlalchemy.orm import Session

from app.config import settings
from app.models.enums import Modality
from app.models.uploaded_file import UploadedFile
from app.services.intelligence import _SUMMARIZE_MODEL, _SUMMARIZE_SYSTEM

_anthropic_client: Anthropic | None = None


def _get_client() -> Anthropic:
    global _anthropic_client
    if _anthropic_client is None:
        _anthropic_client = Anthropic(api_key=settings.anthropic_api_key)
    return _anthropic_client


def _read_text(storage_path: str, modality: Modality) -> str:
    """
    Extract text from a file for summarization, dispatching by modality.

    Args:
        storage_path (str): Path to the stored file on disk.
        modality (Modality): The file's modality.

    Returns:
        str: Extracted plain text. Empty for PCAP or unreadable files.

    Notes:
        DOCUMENT: uses self-contained extraction (no vectorstore dependency).
        AUDIO/VIDEO: imports faster-whisper lazily to avoid startup cost.
        PCAP: returns "" — deferred per CLAUDE.md.
    """
    from pathlib import Path

    if modality == Modality.DOCUMENT:
        path = Path(storage_path)
        ext = path.suffix.lower()
        if ext == ".txt":
            return path.read_text(encoding="utf-8", errors="ignore")
        if ext == ".pdf":
            from pypdf import PdfReader  # noqa: PLC0415

            reader = PdfReader(str(path))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        if ext == ".docx":
            from docx import Document as DocxDocument  # noqa: PLC0415

            doc = DocxDocument(str(path))
            return "\n".join(p.text for p in doc.paragraphs)
        return ""

    if modality in (Modality.AUDIO, Modality.VIDEO):
        from app.services.embeddings.audio import transcribe_audio  # noqa: PLC0415

        segments = transcribe_audio(storage_path)
        return " ".join(s["text"] for s in segments)

    return ""


def summarize_text(text: str, max_length_chars: int = 8000) -> str:
    """
    Summarize a plain-text string using Claude.

    Args:
        text (str): The text to summarize.
        max_length_chars (int): Truncation limit sent to the model (avoids
            exceeding context limits for very large documents).

    Returns:
        str: The model-generated summary. Returns "" for blank input.

    Notes:
        Truncates input at max_length_chars before sending. Requires
        ANTHROPIC_API_KEY to be set. Uses a short, direct system prompt
        to keep the summary concise and factual.
    """
    stripped = text.strip()
    if not stripped:
        return ""
    truncated = stripped[:max_length_chars]
    client = _get_client()
    response = client.messages.create(
        model=_SUMMARIZE_MODEL,
        max_tokens=1024,
        system=_SUMMARIZE_SYSTEM,
        messages=[{"role": "user", "content": truncated}],
    )
    return next(
        (block.text for block in response.content if hasattr(block, "text")), ""
    )


def summarize_file(db: Session, uploaded_file_id: int) -> str:
    """
    Summarize the content of an uploaded file.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row's primary key.

    Returns:
        str: The model-generated summary, or "" if the file is missing or
            has no extractable text (e.g. silent audio, PCAP).

    Notes:
        Dispatches to _read_text by modality, then calls summarize_text.
        No caching — each call re-runs the model. For production, add a
        summary cache column to UploadedFile.
    """
    uploaded_file = db.get(UploadedFile, uploaded_file_id)
    if uploaded_file is None:
        return ""
    text = _read_text(uploaded_file.storage_path, uploaded_file.modality)
    return summarize_text(text)
