import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import MAX_UPLOAD_SIZE_BYTES, UPLOAD_SUBDIR, settings
from app.models.enums import FileStatus, Modality
from app.models.uploaded_file import UploadedFile

EXTENSION_MODALITY_MAP: dict[str, Modality] = {
    ".mp3": Modality.AUDIO,
    ".wav": Modality.AUDIO,
    ".mp4": Modality.VIDEO,
    ".avi": Modality.VIDEO,
    ".pdf": Modality.DOCUMENT,
    ".docx": Modality.DOCUMENT,
    ".txt": Modality.DOCUMENT,
    ".pcap": Modality.PCAP,
}


class UnsupportedFileTypeError(ValueError):
    pass


class FileTooLargeError(ValueError):
    pass


def resolve_modality(filename: str) -> Modality:
    """
    Determine the modality of an uploaded file from its extension.

    Args:
        filename (str): The original uploaded filename.

    Returns:
        Modality: The modality matching the file's extension.

    Notes:
        Raises UnsupportedFileTypeError if the extension isn't in
        EXTENSION_MODALITY_MAP. PCAP files resolve to Modality.PCAP but are
        not processed further — see CLAUDE.md ethics/scope guardrails.
    """
    extension = Path(filename).suffix.lower()
    modality = EXTENSION_MODALITY_MAP.get(extension)
    if modality is None:
        supported = ", ".join(sorted(EXTENSION_MODALITY_MAP))
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{extension or filename}'. Supported extensions: {supported}"
        )
    return modality


def store_file(filename: str, content: bytes) -> tuple[str, int]:
    """
    Persist uploaded file content to the demo data directory.

    Args:
        filename (str): The original uploaded filename, used only to
            determine the file extension for the stored copy.
        content (bytes): The raw file content.

    Returns:
        tuple[str, int]: The stored file's path and size in bytes.

    Notes:
        Raises FileTooLargeError if content exceeds MAX_UPLOAD_SIZE_BYTES.
        Stored under settings.data_dir/UPLOAD_SUBDIR with a generated
        unique name to avoid filename collisions.
    """
    size_bytes = len(content)
    if size_bytes > MAX_UPLOAD_SIZE_BYTES:
        limit_mb = MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
        raise FileTooLargeError(f"File exceeds the {limit_mb}MB upload limit")

    upload_dir = Path(settings.data_dir) / UPLOAD_SUBDIR
    upload_dir.mkdir(parents=True, exist_ok=True)

    extension = Path(filename).suffix.lower()
    stored_name = f"{uuid.uuid4().hex}{extension}"
    storage_path = upload_dir / stored_name
    storage_path.write_bytes(content)
    return str(storage_path), size_bytes


def ingest_upload(db: Session, filename: str, content: bytes) -> UploadedFile:
    """
    Validate, store, and record a newly uploaded file.

    Args:
        db (Session): An active SQLAlchemy session.
        filename (str): The original uploaded filename.
        content (bytes): The raw file content.

    Returns:
        UploadedFile: The created row, with status FileStatus.UPLOADED.

    Notes:
        Raises UnsupportedFileTypeError or FileTooLargeError before any
        file is written or any row is created. Embedding/processing
        pipelines that advance status beyond UPLOADED are built in Phase 6.
    """
    modality = resolve_modality(filename)
    storage_path, size_bytes = store_file(filename, content)
    uploaded_file = UploadedFile(
        filename=filename,
        modality=modality,
        storage_path=storage_path,
        size_bytes=size_bytes,
        status=FileStatus.UPLOADED,
    )
    db.add(uploaded_file)
    db.commit()
    db.refresh(uploaded_file)
    return uploaded_file


def list_uploaded_files(db: Session) -> list[UploadedFile]:
    """
    List all uploaded files, most recent first.

    Args:
        db (Session): An active SQLAlchemy session.

    Returns:
        list[UploadedFile]: All uploaded file rows ordered by upload time
            descending.

    Notes:
        No pagination yet — fine at demo data volumes.
    """
    return db.query(UploadedFile).order_by(UploadedFile.uploaded_at.desc()).all()
