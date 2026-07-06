from __future__ import annotations

import json
import re

from anthropic import Anthropic
from sqlalchemy.orm import Session

from app.config import settings
from app.models.entity_extraction import EntityExtraction
from app.models.enums import EntityType, Modality
from app.services.intelligence import _ENTITY_MODEL, _ENTITY_SYSTEM

_anthropic_client: Anthropic | None = None

_VALID_ENTITY_TYPES = {e.value for e in EntityType}


def _get_client() -> Anthropic:
    global _anthropic_client
    if _anthropic_client is None:
        _anthropic_client = Anthropic(api_key=settings.anthropic_api_key)
    return _anthropic_client


def _parse_entity_json(raw: str) -> list[dict]:
    """
    Parse the model's entity JSON output, stripping markdown fences if present.

    Args:
        raw (str): The model's raw text response.

    Returns:
        list[dict]: Parsed list of entity dicts; empty list on any parse error.

    Notes:
        The model is instructed to return bare JSON but sometimes wraps the
        output in ```json fences. This function strips them before parsing.
    """
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
    try:
        data = json.loads(cleaned)
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass
    return []


def extract_entities_from_text(
    db: Session, uploaded_file_id: int, text: str
) -> list[EntityExtraction]:
    """
    Extract named entities from text via Claude and persist them to the database.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row these entities belong to.
        text (str): The plain text to extract from.

    Returns:
        list[EntityExtraction]: The newly created EntityExtraction rows.
            Returns an empty list for blank input or parse failures.

    Notes:
        Entities with an unrecognised entity_type are silently skipped.
        Existing entity rows for the same file are NOT de-duplicated —
        callers should clear prior extractions before re-running if needed.
        Requires ANTHROPIC_API_KEY to be set.
    """
    stripped = text.strip()
    if not stripped:
        return []

    client = _get_client()
    response = client.messages.create(
        model=_ENTITY_MODEL,
        max_tokens=2048,
        system=_ENTITY_SYSTEM,
        messages=[{"role": "user", "content": stripped[:8000]}],
    )
    raw = next(
        (block.text for block in response.content if hasattr(block, "text")), ""
    )
    parsed = _parse_entity_json(raw)

    entities: list[EntityExtraction] = []
    for item in parsed:
        raw_type = str(item.get("entity_type", "")).lower()
        value = str(item.get("value", "")).strip()
        confidence = item.get("confidence")
        if raw_type not in _VALID_ENTITY_TYPES or not value:
            continue
        entity = EntityExtraction(
            uploaded_file_id=uploaded_file_id,
            entity_type=EntityType(raw_type),
            value=value[:512],
            confidence=float(confidence) if confidence is not None else None,
        )
        entities.append(entity)

    if entities:
        db.add_all(entities)
        db.commit()
        for e in entities:
            db.refresh(e)

    return entities


def extract_entities_for_file(
    db: Session,
    uploaded_file_id: int,
    storage_path: str,
    modality: Modality,
) -> list[EntityExtraction]:
    """
    Extract entities for an uploaded file, dispatching text extraction by modality.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row's primary key.
        storage_path (str): Path to the stored file on disk.
        modality (Modality): The file's modality.

    Returns:
        list[EntityExtraction]: Created EntityExtraction rows; empty for PCAP
            or files with no extractable text.

    Notes:
        Text extraction reuses the same self-contained helpers as language_id
        to avoid pulling in vectorstore at import time.
    """
    from pathlib import Path  # noqa: PLC0415

    text = ""
    if modality == Modality.DOCUMENT:
        path = Path(storage_path)
        ext = path.suffix.lower()
        if ext == ".txt":
            text = path.read_text(encoding="utf-8", errors="ignore")
        elif ext == ".pdf":
            from pypdf import PdfReader  # noqa: PLC0415

            reader = PdfReader(str(path))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif ext == ".docx":
            from docx import Document as DocxDocument  # noqa: PLC0415

            doc = DocxDocument(str(path))
            text = "\n".join(p.text for p in doc.paragraphs)
    elif modality in (Modality.AUDIO, Modality.VIDEO):
        from app.services.embeddings.audio import transcribe_audio  # noqa: PLC0415

        segments = transcribe_audio(storage_path)
        text = " ".join(s["text"] for s in segments)

    return extract_entities_from_text(db, uploaded_file_id, text)
