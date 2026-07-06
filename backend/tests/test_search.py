import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.entity_extraction import EntityExtraction
from app.models.enums import EntityType, FileStatus, Modality
from app.models.uploaded_file import UploadedFile
from app.services.search import search_keyword

TEST_DATABASE_URL = "sqlite:///:memory:"


def _check_qdrant() -> bool:
    try:
        from qdrant_client import QdrantClient

        from app.config import settings

        c = QdrantClient(url=settings.qdrant_url, timeout=2)
        c.get_collections()
        return True
    except Exception:
        return False


_qdrant_ok = _check_qdrant()
_skip_if_no_qdrant = pytest.mark.skipif(
    not _qdrant_ok,
    reason="Qdrant not reachable; start with docker compose up -d",
)


@pytest.fixture()
def db_session():
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def _make_file(db_session, filename: str) -> UploadedFile:
    f = UploadedFile(
        filename=filename,
        modality=Modality.DOCUMENT,
        storage_path=f"/tmp/{filename}",
        size_bytes=1024,
        status=FileStatus.COMPLETED,
    )
    db_session.add(f)
    db_session.commit()
    db_session.refresh(f)
    return f


# --- keyword search (no Qdrant needed) ---


def test_keyword_search_matches_filename(db_session):
    _make_file(db_session, "annual_report_2024.pdf")
    _make_file(db_session, "meeting_notes.txt")

    results = search_keyword(db_session, "annual_report")
    assert len(results) == 1
    assert results[0]["match_type"] == "filename"
    assert results[0]["value"] == "annual_report_2024.pdf"


def test_keyword_search_is_case_insensitive(db_session):
    _make_file(db_session, "Financial_Summary.pdf")

    results = search_keyword(db_session, "financial")
    assert len(results) == 1

    results_upper = search_keyword(db_session, "FINANCIAL")
    assert len(results_upper) == 1


def test_keyword_search_returns_entity_matches(db_session):
    uploaded = _make_file(db_session, "transcript.txt")
    entity = EntityExtraction(
        uploaded_file_id=uploaded.id,
        entity_type=EntityType.PERSON,
        value="John Smith",
        confidence=0.95,
    )
    db_session.add(entity)
    db_session.commit()

    results = search_keyword(db_session, "John Smith")
    entity_results = [r for r in results if r["match_type"] == "entity"]
    assert len(entity_results) == 1
    assert entity_results[0]["value"] == "John Smith"
    assert entity_results[0]["entity_type"] == EntityType.PERSON.value


def test_keyword_search_no_match_returns_empty(db_session):
    _make_file(db_session, "report.pdf")
    results = search_keyword(db_session, "nonexistent_xyz_keyword")
    assert results == []


def test_keyword_search_deduplicates_filename_hits(db_session):
    _make_file(db_session, "data_data_data.txt")
    results = search_keyword(db_session, "data")
    filename_results = [r for r in results if r["match_type"] == "filename"]
    assert len(filename_results) == 1


def test_keyword_search_respects_top_k(db_session):
    for i in range(10):
        _make_file(db_session, f"report_{i}.pdf")
    results = search_keyword(db_session, "report", top_k=3)
    assert len(results) <= 3


# --- vector search (Qdrant required) ---


@_skip_if_no_qdrant
def test_text_search_returns_list():
    from app.services.search import search_text

    results = search_text("test query", top_k=5)
    assert isinstance(results, list)


@_skip_if_no_qdrant
def test_audio_search_returns_list():
    from app.services.search import search_audio

    results = search_audio("test audio query", top_k=5)
    assert isinstance(results, list)


@_skip_if_no_qdrant
def test_video_frame_search_returns_list():
    from app.services.search import search_video_frames

    results = search_video_frames("a person standing", top_k=5)
    assert isinstance(results, list)
