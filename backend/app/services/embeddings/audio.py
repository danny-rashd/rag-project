import uuid

from faster_whisper import WhisperModel
from resemblyzer import VoiceEncoder, preprocess_wav
from sqlalchemy.orm import Session

from app.config import ASR_MODEL_SIZE
from app.models.voice_print_ref import VoicePrintRef
from app.services.embeddings import text as text_embeddings
from app.vectorstore import client as qdrant_client

_whisper_model: WhisperModel | None = None
_voice_encoder: VoiceEncoder | None = None


def _get_whisper_model() -> WhisperModel:
    global _whisper_model
    if _whisper_model is None:
        _whisper_model = WhisperModel(ASR_MODEL_SIZE, device="cpu", compute_type="int8")
    return _whisper_model


def _get_voice_encoder() -> VoiceEncoder:
    global _voice_encoder
    if _voice_encoder is None:
        _voice_encoder = VoiceEncoder()
    return _voice_encoder


def transcribe_audio(storage_path: str) -> list[dict[str, float | str]]:
    """
    Transcribe an audio file into timestamped segments.

    Args:
        storage_path (str): Path to the stored audio file on disk.

    Returns:
        list[dict[str, float | str]]: Segments with "start", "end", "text"
            keys, in chronological order. Empty list for silent/empty audio.

    Notes:
        Uses faster-whisper running on CPU — the local substitute for
        parakeet-ctc-0.6b documented in SPECS.md.
    """
    model = _get_whisper_model()
    segments, _info = model.transcribe(storage_path)
    return [
        {"start": segment.start, "end": segment.end, "text": segment.text.strip()}
        for segment in segments
        if segment.text.strip()
    ]


def embed_voice(storage_path: str) -> list[float]:
    """
    Compute a speaker (voice-print) embedding for an audio file.

    Args:
        storage_path (str): Path to the stored audio file on disk.

    Returns:
        list[float]: A 256-dimensional speaker embedding for the whole file.

    Notes:
        Uses Resemblyzer's pretrained voice encoder — the local substitute
        for a dedicated speaker-embedding model documented in SPECS.md.
        Embeds the entire utterance; no per-speaker diarization.
    """
    wav = preprocess_wav(storage_path)
    return _get_voice_encoder().embed_utterance(wav).tolist()


def embed_and_store_audio(db: Session, uploaded_file_id: int, storage_path: str) -> VoicePrintRef:
    """
    Transcribe, embed, and store an audio file's content and voice print.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row this audio belongs to.
        storage_path (str): Path to the stored audio file on disk.

    Returns:
        VoicePrintRef: The created voice-print reference row.

    Notes:
        Stores per-segment transcript embeddings in the "audio" Qdrant
        collection (for unified semantic search) and the whole-file voice
        embedding in "voiceprints" (for voice-print matching). person_id
        is left unset — identity resolution happens in later phases.
    """
    segments = transcribe_audio(storage_path)
    if segments:
        vectors = text_embeddings.embed_text_chunks([segment["text"] for segment in segments])
        audio_points = [
            {
                "id": str(uuid.uuid4()),
                "vector": vector,
                "payload": {
                    "uploaded_file_id": uploaded_file_id,
                    "start": segment["start"],
                    "end": segment["end"],
                    "text": segment["text"],
                },
            }
            for segment, vector in zip(segments, vectors)
        ]
        qdrant_client.upsert(collection_name="audio", points=audio_points)

    voice_vector = embed_voice(storage_path)
    voice_point_id = str(uuid.uuid4())
    qdrant_client.upsert(
        collection_name="voiceprints",
        points=[
            {
                "id": voice_point_id,
                "vector": voice_vector,
                "payload": {"uploaded_file_id": uploaded_file_id},
            }
        ],
    )

    voice_print_ref = VoicePrintRef(
        uploaded_file_id=uploaded_file_id,
        qdrant_point_id=voice_point_id,
    )
    db.add(voice_print_ref)
    db.commit()
    db.refresh(voice_print_ref)
    return voice_print_ref
