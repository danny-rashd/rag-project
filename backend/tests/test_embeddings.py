import hashlib
import math
import random
import struct
import wave

import cv2
import numpy as np
import pytest
from qdrant_client.http.models import FieldCondition, Filter, MatchValue
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import TEXT_EMBEDDING_DIM, VIDEO_EMBEDDING_DIM, VOICEPRINT_EMBEDDING_DIM
from app.database import Base
from app.services.embeddings import text as text_embeddings
from app.services.embeddings.audio import embed_and_store_audio
from app.services.embeddings.text import chunk_text, embed_and_store_document, extract_document_text
from app.services.embeddings.video import embed_and_store_video
from app.vectorstore import client as qdrant_client

TEST_DATABASE_URL = "sqlite:///:memory:"


def _qdrant_available() -> bool:
    try:
        qdrant_client.get_collections()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _qdrant_available(),
    reason="Qdrant is not reachable at settings.qdrant_url; start it with `docker compose up -d`",
)


def _fake_embedding(text: str, dim: int) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    seed = int.from_bytes(digest[:8], "little")
    rng = random.Random(seed)
    return [rng.uniform(-1, 1) for _ in range(dim)]


@pytest.fixture(autouse=True)
def mock_text_embeddings(monkeypatch):
    """Avoid hitting the paid OpenAI API in the automated test suite."""

    def fake_embed_text_chunks(chunks: list[str]) -> list[list[float]]:
        return [_fake_embedding(chunk, TEXT_EMBEDDING_DIM) for chunk in chunks]

    monkeypatch.setattr(text_embeddings, "embed_text_chunks", fake_embed_text_chunks)


@pytest.fixture()
def db_session():
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def uploaded_file_id() -> int:
    # Large random id keeps test points from colliding with any real demo data.
    return random.randint(10_000_000, 99_999_999)


def _cleanup_collection(collection: str, file_id: int) -> None:
    qdrant_client.delete(
        collection_name=collection,
        points_selector=Filter(
            must=[FieldCondition(key="uploaded_file_id", match=MatchValue(value=file_id))]
        ),
    )


def _points_for_file(collection: str, file_id: int):
    results, _ = qdrant_client.scroll(
        collection_name=collection,
        scroll_filter=Filter(
            must=[FieldCondition(key="uploaded_file_id", match=MatchValue(value=file_id))]
        ),
        limit=100,
        with_payload=True,
        with_vectors=True,
    )
    return results


def _write_tone_wav(path, duration_seconds: float = 1.0, framerate: int = 16000) -> None:
    with wave.open(str(path), "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(framerate)
        for i in range(int(framerate * duration_seconds)):
            value = int(3000 * math.sin(2 * math.pi * 440 * i / framerate))
            wav_file.writeframes(struct.pack("<h", value))


def _write_tiny_video(path, num_frames: int = 10) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5.0, (320, 240))
    for i in range(num_frames):
        frame = np.full((240, 320, 3), (i * 15) % 255, dtype=np.uint8)
        cv2.putText(
            frame, "HELLO WORLD", (30, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3
        )
        writer.write(frame)
    writer.release()


# --- text ---


def test_chunk_text_splits_long_text_with_overlap():
    text = "word " * 1000
    chunks = chunk_text(text, chunk_size=100, overlap=20)
    assert len(chunks) > 1
    assert all(len(chunk) <= 100 for chunk in chunks)


def test_chunk_text_empty_input_returns_no_chunks():
    assert chunk_text("   ") == []


def test_extract_document_text_txt(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello from a text file")
    assert extract_document_text(str(path)) == "hello from a text file"


def test_extract_document_text_docx(tmp_path):
    from docx import Document

    path = tmp_path / "notes.docx"
    document = Document()
    document.add_paragraph("hello from a docx file")
    document.save(str(path))

    assert "hello from a docx file" in extract_document_text(str(path))


def test_extract_document_text_unsupported_extension(tmp_path):
    path = tmp_path / "notes.exe"
    path.write_bytes(b"binary")
    with pytest.raises(ValueError):
        extract_document_text(str(path))


def test_embed_and_store_document_creates_retrievable_points(tmp_path, uploaded_file_id):
    path = tmp_path / "notes.txt"
    path.write_text("hello from phase six")

    count = embed_and_store_document(uploaded_file_id, str(path))
    assert count == 1

    try:
        points = _points_for_file("text", uploaded_file_id)
        assert len(points) == 1
        assert len(points[0].vector) == TEXT_EMBEDDING_DIM
        assert points[0].payload["uploaded_file_id"] == uploaded_file_id
        assert points[0].payload["text"] == "hello from phase six"
    finally:
        _cleanup_collection("text", uploaded_file_id)


def test_embed_and_store_document_empty_text_stores_nothing(tmp_path, uploaded_file_id):
    path = tmp_path / "empty.txt"
    path.write_text("   ")

    count = embed_and_store_document(uploaded_file_id, str(path))
    assert count == 0
    assert _points_for_file("text", uploaded_file_id) == []


# --- audio ---


def test_embed_and_store_audio_creates_voiceprint(db_session, tmp_path, uploaded_file_id):
    path = tmp_path / "tone.wav"
    _write_tone_wav(path)

    voice_print_ref = embed_and_store_audio(db_session, uploaded_file_id, str(path))

    assert voice_print_ref.id is not None
    assert voice_print_ref.uploaded_file_id == uploaded_file_id

    try:
        retrieved = qdrant_client.retrieve(
            collection_name="voiceprints",
            ids=[voice_print_ref.qdrant_point_id],
            with_payload=True,
            with_vectors=True,
        )
        assert len(retrieved) == 1
        assert len(retrieved[0].vector) == VOICEPRINT_EMBEDDING_DIM
        assert retrieved[0].payload["uploaded_file_id"] == uploaded_file_id
    finally:
        _cleanup_collection("voiceprints", uploaded_file_id)
        _cleanup_collection("audio", uploaded_file_id)


# --- video ---


def test_embed_and_store_video_creates_retrievable_frame_points(db_session, tmp_path, uploaded_file_id):
    path = tmp_path / "clip.avi"
    _write_tiny_video(path)

    face_refs = embed_and_store_video(db_session, uploaded_file_id, str(path))
    assert isinstance(face_refs, list)  # synthetic footage has no real face; empty is expected

    try:
        points = _points_for_file("video_frames", uploaded_file_id)
        assert len(points) > 0
        assert len(points[0].vector) == VIDEO_EMBEDDING_DIM
        assert points[0].payload["uploaded_file_id"] == uploaded_file_id
        assert "HELLO WORLD" in points[0].payload["ocr_text"]
    finally:
        _cleanup_collection("video_frames", uploaded_file_id)
        _cleanup_collection("faces", uploaded_file_id)
