from pathlib import Path

from faster_whisper import WhisperModel
from langdetect import LangDetectException, detect_langs

from app.config import ASR_MODEL_SIZE, LANGUAGE_DETECTION_SAMPLE_CHARS
from app.models.enums import Modality

_whisper_model: WhisperModel | None = None


def _get_whisper_model() -> WhisperModel:
    global _whisper_model
    if _whisper_model is None:
        _whisper_model = WhisperModel(ASR_MODEL_SIZE, device="cpu", compute_type="int8")
    return _whisper_model


def _read_document_text(
    storage_path: str, max_chars: int = LANGUAGE_DETECTION_SAMPLE_CHARS
) -> str:
    """
    Extract a plain-text sample from a document file for language detection.

    Args:
        storage_path (str): Path to the file on disk.
        max_chars (int): Stop extracting once this many characters are gathered.
            Language is uniform across a document, so a small leading sample is
            enough and avoids reading every page of large files.

    Returns:
        str: Extracted text, truncated to roughly max_chars; empty string for
            unrecognised file types.

    Notes:
        Intentionally self-contained (no vectorstore dependency) so
        language detection tests remain hermetic. Supports .txt, .pdf,
        and .docx; any other extension silently returns "". For PDF and DOCX,
        extraction stops early once max_chars is reached instead of processing
        every page/paragraph.
    """
    path = Path(storage_path)
    ext = path.suffix.lower()
    if ext == ".txt":
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            return fh.read(max_chars)
    if ext == ".pdf":
        from pypdf import PdfReader  # noqa: PLC0415

        reader = PdfReader(str(path))
        parts: list[str] = []
        total = 0
        for page in reader.pages:
            parts.append(page.extract_text() or "")
            total += len(parts[-1])
            if total >= max_chars:
                break
        return "\n".join(parts)[:max_chars]
    if ext == ".docx":
        from docx import Document as DocxDocument  # noqa: PLC0415

        doc = DocxDocument(str(path))
        parts = []
        total = 0
        for p in doc.paragraphs:
            parts.append(p.text)
            total += len(p.text)
            if total >= max_chars:
                break
        return "\n".join(parts)[:max_chars]
    return ""


def detect_language_from_audio(storage_path: str) -> dict[str, str | float]:
    """
    Detect the primary language of an audio or video file.

    Args:
        storage_path (str): Path to the stored audio/video file on disk.

    Returns:
        dict[str, str | float]: {"language": BCP-47 code, "confidence": float 0–1}.

    Notes:
        Uses faster-whisper's built-in language detection, which analyses
        the first ~30 s of audio without performing a full transcription.
        The segment generator returned by model.transcribe is not consumed —
        only info.language and info.language_probability are read.
    """
    model = _get_whisper_model()
    _, info = model.transcribe(storage_path, beam_size=1)
    return {
        "language": info.language,
        "confidence": round(float(info.language_probability), 4),
    }


def detect_language_from_text(text: str) -> dict[str, str | float]:
    """
    Detect the primary language of a plain-text string.

    Args:
        text (str): The text to identify; should contain at least a few words.

    Returns:
        dict[str, str | float]: {"language": BCP-47 code, "confidence": float 0–1}.
            Returns {"language": "unknown", "confidence": 0.0} for blank or
            unidentifiable input.

    Notes:
        Uses the langdetect library (Google language-detection algorithm).
        Results can be non-deterministic; seed DetectorFactory before calling
        if reproducibility is required.
    """
    stripped = text.strip()
    if not stripped:
        return {"language": "unknown", "confidence": 0.0}
    try:
        results = detect_langs(stripped)
        if not results:
            return {"language": "unknown", "confidence": 0.0}
        top = results[0]
        return {"language": top.lang, "confidence": round(float(top.prob), 4)}
    except LangDetectException:
        return {"language": "unknown", "confidence": 0.0}


def detect_language_for_file(
    storage_path: str, modality: Modality
) -> dict[str, str | float]:
    """
    Detect the primary language of an uploaded file, dispatching by modality.

    Args:
        storage_path (str): Path to the stored file on disk.
        modality (Modality): The file's modality enum value.

    Returns:
        dict[str, str | float]: {"language": BCP-47 code, "confidence": float 0–1}.

    Notes:
        DOCUMENT files use self-contained text extraction + langdetect.
        AUDIO and VIDEO files use faster-whisper's built-in language detection.
        PCAP files always return unknown — PCAP processing is deferred (see CLAUDE.md).
    """
    if modality == Modality.DOCUMENT:
        text = _read_document_text(storage_path)
        return detect_language_from_text(text)
    if modality in (Modality.AUDIO, Modality.VIDEO):
        return detect_language_from_audio(storage_path)
    return {"language": "unknown", "confidence": 0.0}
