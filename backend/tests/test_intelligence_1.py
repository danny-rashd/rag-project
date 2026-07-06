import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.enums import EntityType, FileStatus, Modality
from app.models.uploaded_file import UploadedFile
from app.services.intelligence.entity_extraction import (
    _parse_entity_json,
    extract_entities_from_text,
)
from app.services.intelligence.profiling import (
    create_person,
    get_person_profile,
    link_face_to_person,
    list_persons,
)
from app.services.intelligence.summarization import summarize_text

TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture()
def db_session():
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def _make_file(db_session) -> UploadedFile:
    f = UploadedFile(
        filename="test.txt",
        modality=Modality.DOCUMENT,
        storage_path="/tmp/test.txt",
        size_bytes=512,
        status=FileStatus.COMPLETED,
    )
    db_session.add(f)
    db_session.commit()
    db_session.refresh(f)
    return f


# --- profiling ---


def test_create_person_and_get_profile(db_session):
    person = create_person(db_session, "Alice Chen", affiliation="Acme Corp", nationality="SG")
    assert person.id is not None

    profile = get_person_profile(db_session, person.id)
    assert profile is not None
    assert profile["full_name"] == "Alice Chen"
    assert profile["affiliation"] == "Acme Corp"
    assert profile["face_count"] == 0
    assert profile["voiceprint_count"] == 0


def test_get_person_profile_not_found(db_session):
    assert get_person_profile(db_session, 999999) is None


def test_list_persons_returns_all(db_session):
    create_person(db_session, "Bob")
    create_person(db_session, "Carol")
    persons = list_persons(db_session)
    names = {p["full_name"] for p in persons}
    assert "Bob" in names
    assert "Carol" in names


def test_link_face_to_person_not_found(db_session):
    create_person(db_session, "Dave")
    result = link_face_to_person(db_session, face_ref_id=999999, person_id=1)
    assert result is None


# --- summarization (mocked Claude) ---


def test_summarize_text_returns_model_output(monkeypatch):
    import app.services.intelligence.summarization as summ_module

    class _MockBlock:
        text = "This document discusses quarterly earnings."

    class _MockResponse:
        content = [_MockBlock()]

    class _MockMessages:
        def create(self, **kwargs):
            return _MockResponse()

    class _MockClient:
        messages = _MockMessages()

    monkeypatch.setattr(summ_module, "_anthropic_client", _MockClient())

    result = summarize_text("Q3 earnings were strong, driven by product sales...")
    assert "quarterly earnings" in result


def test_summarize_text_empty_input(monkeypatch):
    result = summarize_text("   ")
    assert result == ""


# --- entity extraction (mocked Claude) ---


def test_parse_entity_json_bare():
    raw = '[{"entity_type": "PERSON", "value": "Alice", "confidence": 0.9}]'
    result = _parse_entity_json(raw)
    assert result == [{"entity_type": "PERSON", "value": "Alice", "confidence": 0.9}]


def test_parse_entity_json_with_fences():
    raw = '```json\n[{"entity_type": "LOCATION", "value": "Paris", "confidence": 0.85}]\n```'
    result = _parse_entity_json(raw)
    assert result[0]["value"] == "Paris"


def test_parse_entity_json_invalid_returns_empty():
    assert _parse_entity_json("not json") == []


def test_extract_entities_from_text_persists_rows(db_session, monkeypatch):
    uploaded = _make_file(db_session)

    import app.services.intelligence.entity_extraction as ee_module

    fake_entities = [
        {"entity_type": "person", "value": "John Smith", "confidence": 0.92},
        {"entity_type": "organization", "value": "Acme Corp", "confidence": 0.88},
        {"entity_type": "INVALID_TYPE", "value": "ignored", "confidence": 0.5},
    ]
    raw_json = json.dumps(fake_entities)

    class _MockBlock:
        text = raw_json

    class _MockResponse:
        content = [_MockBlock()]

    class _MockMessages:
        def create(self, **kwargs):
            return _MockResponse()

    class _MockClient:
        messages = _MockMessages()

    monkeypatch.setattr(ee_module, "_anthropic_client", _MockClient())

    entities = extract_entities_from_text(db_session, uploaded.id, "Some text about John Smith at Acme Corp.")
    assert len(entities) == 2
    types = {e.entity_type for e in entities}
    assert EntityType.PERSON in types
    assert EntityType.ORGANIZATION in types


def test_extract_entities_from_text_empty_input(db_session):
    entities = extract_entities_from_text(db_session, 1, "   ")
    assert entities == []
