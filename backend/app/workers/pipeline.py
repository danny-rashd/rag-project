"""
Post-upload processing pipeline.

Called as a FastAPI BackgroundTask immediately after a file is stored.
Steps (each fails gracefully so the others still run):
  1. Extract raw text (documents) or transcript (audio/video)
  2. Embed and store in Qdrant (requires embeddings_api_key + Qdrant)
  3. Extract entities (requires anthropic_api_key)
  4. Check keyword watchlist alerts (always runs if text was extracted)
  5. Mark file status → completed (or failed on unrecoverable error)
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.enums import FileStatus, Modality
from app.models.uploaded_file import UploadedFile

logger = logging.getLogger(__name__)


def _set_status(db: Session, file_id: int, status: FileStatus) -> None:
    db.query(UploadedFile).filter(UploadedFile.id == file_id).update({"status": status})
    db.commit()


def _extract_text(storage_path: str, modality: Modality) -> str:
    """Extract raw text without importing vectorstore."""
    from pathlib import Path

    if modality == Modality.DOCUMENT:
        path = Path(storage_path)
        ext = path.suffix.lower()
        if ext == ".txt":
            return path.read_text(encoding="utf-8", errors="ignore")
        if ext == ".pdf":
            try:
                from pypdf import PdfReader
                reader = PdfReader(str(path))
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except Exception as e:
                logger.warning("PDF extraction failed: %s", e)
                return ""
        if ext == ".docx":
            try:
                from docx import Document
                doc = Document(str(path))
                return "\n".join(p.text for p in doc.paragraphs)
            except Exception as e:
                logger.warning("DOCX extraction failed: %s", e)
                return ""

    if modality in (Modality.AUDIO, Modality.VIDEO):
        try:
            from faster_whisper import WhisperModel
            from app.config import ASR_MODEL_SIZE
            model = WhisperModel(ASR_MODEL_SIZE, device="cpu", compute_type="int8")
            segments, _ = model.transcribe(storage_path)
            return " ".join(seg.text for seg in segments)
        except Exception as e:
            logger.warning("ASR transcription failed: %s", e)
            return ""

    return ""


def _run_embeddings(db: Session, file_id: int, storage_path: str, modality: Modality) -> None:
    if not settings.embeddings_api_key:
        logger.info("file %d: skipping embeddings (no embeddings_api_key)", file_id)
        return
    try:
        if modality == Modality.DOCUMENT:
            from app.services.embeddings.text import embed_and_store_document
            n = embed_and_store_document(file_id, storage_path)
            logger.info("file %d: embedded %d document chunks", file_id, n)
        elif modality == Modality.AUDIO:
            from app.services.embeddings.audio import embed_and_store_audio
            embed_and_store_audio(db, file_id, storage_path)
            logger.info("file %d: embedded audio transcript", file_id)
        elif modality == Modality.VIDEO:
            from app.services.embeddings.video import embed_and_store_video
            embed_and_store_video(db, file_id, storage_path)
            logger.info("file %d: embedded video frames", file_id)
    except Exception as e:
        logger.warning("file %d: embeddings failed (%s) — continuing", file_id, e)


def _run_entity_extraction(db: Session, file_id: int, storage_path: str, modality: Modality) -> None:
    if not settings.anthropic_api_key:
        logger.info("file %d: skipping entity extraction (no anthropic_api_key)", file_id)
        return
    try:
        from app.services.intelligence.entity_extraction import extract_entities_for_file
        entities = extract_entities_for_file(db, file_id, storage_path, modality)
        logger.info("file %d: extracted %d entities", file_id, len(entities))
    except Exception as e:
        logger.warning("file %d: entity extraction failed (%s) — continuing", file_id, e)


def _run_alert_checks(db: Session, file_id: int, text: str) -> None:
    try:
        from app.services.early_warning import check_all_alerts
        alerts = check_all_alerts(db, file_id, text=text, run_vector_checks=False)
        if alerts:
            logger.info("file %d: triggered %d alert(s)", file_id, len(alerts))
    except Exception as e:
        logger.warning("file %d: alert check failed (%s) — continuing", file_id, e)


def process_uploaded_file(file_id: int) -> None:
    """
    Full post-upload processing pipeline for a single file.

    Args:
        file_id (int): Primary key of the UploadedFile row to process.

    Notes:
        Opens its own DB session so it can run as a BackgroundTask.
        Each step catches its own exceptions — a failed embedding step
        does not block entity extraction or alert checks.
        Sets status to PROCESSING at start and COMPLETED at the end,
        or FAILED if the file record cannot be found.
    """
    db = SessionLocal()
    try:
        uploaded = db.query(UploadedFile).filter(UploadedFile.id == file_id).first()
        if not uploaded:
            logger.error("process_uploaded_file: file %d not found", file_id)
            return

        _set_status(db, file_id, FileStatus.PROCESSING)
        db.refresh(uploaded)

        text = _extract_text(uploaded.storage_path, uploaded.modality)
        _run_embeddings(db, file_id, uploaded.storage_path, uploaded.modality)
        _run_entity_extraction(db, file_id, uploaded.storage_path, uploaded.modality)
        _run_alert_checks(db, file_id, text)

        _set_status(db, file_id, FileStatus.COMPLETED)
        logger.info("file %d: processing complete", file_id)
    except Exception as e:
        logger.error("file %d: pipeline failed: %s", file_id, e)
        try:
            _set_status(db, file_id, FileStatus.FAILED)
        except Exception:
            pass
    finally:
        db.close()
