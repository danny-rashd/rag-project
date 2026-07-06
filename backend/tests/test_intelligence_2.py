import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.enums import FileStatus, Modality
from app.models.face_ref import FaceRef
from app.models.uploaded_file import UploadedFile
from app.services.intelligence.accompany import (
    find_co_occurrences_in_file,
    get_top_co_appearances,
    list_accompany_relations,
    record_co_appearance,
)
from app.services.intelligence.profiling import create_person
from app.services.intelligence.reporting import (
    SUPPORTED_TEMPLATES,
    generate_report,
    get_report,
    list_reports,
)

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


def _make_file(db_session, filename: str = "test.mp4") -> UploadedFile:
    f = UploadedFile(
        filename=filename,
        modality=Modality.VIDEO,
        storage_path=f"/tmp/{filename}",
        size_bytes=1024,
        status=FileStatus.COMPLETED,
    )
    db_session.add(f)
    db_session.commit()
    db_session.refresh(f)
    return f


def _make_user(db_session):
    from app.models.user import User

    u = User(username="analyst", password_hash="x")
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u


# --- accompany analysis ---


def test_record_co_appearance_creates_edge(db_session):
    alice = create_person(db_session, "Alice")
    bob = create_person(db_session, "Bob")
    f = _make_file(db_session)

    relation = record_co_appearance(db_session, alice.id, bob.id, f.id)
    assert relation.co_appearance_count == 1
    assert sorted([relation.person_a_id, relation.person_b_id]) == sorted([alice.id, bob.id])


def test_record_co_appearance_increments_existing(db_session):
    alice = create_person(db_session, "Alice")
    bob = create_person(db_session, "Bob")
    f1 = _make_file(db_session, "file1.mp4")
    f2 = _make_file(db_session, "file2.mp4")

    record_co_appearance(db_session, alice.id, bob.id, f1.id)
    relation = record_co_appearance(db_session, alice.id, bob.id, f2.id)
    assert relation.co_appearance_count == 2
    assert relation.last_uploaded_file_id == f2.id


def test_record_co_appearance_normalises_order(db_session):
    alice = create_person(db_session, "Alice")
    bob = create_person(db_session, "Bob")
    f = _make_file(db_session)

    r1 = record_co_appearance(db_session, bob.id, alice.id, f.id)
    r2 = record_co_appearance(db_session, alice.id, bob.id, f.id)
    assert r1.id == r2.id
    assert r2.co_appearance_count == 2


def test_find_co_occurrences_in_file(db_session):
    alice = create_person(db_session, "Alice")
    bob = create_person(db_session, "Bob")
    carol = create_person(db_session, "Carol")
    f = _make_file(db_session)

    for person in (alice, bob, carol):
        fr = FaceRef(
            uploaded_file_id=f.id,
            qdrant_point_id=f"pt_{person.id}",
            person_id=person.id,
        )
        db_session.add(fr)
    db_session.commit()

    relations = find_co_occurrences_in_file(db_session, f.id)
    assert len(relations) == 3  # C(3,2) = 3 pairs


def test_find_co_occurrences_ignores_unlinked_faces(db_session):
    alice = create_person(db_session, "Alice")
    f = _make_file(db_session)

    fr_linked = FaceRef(uploaded_file_id=f.id, qdrant_point_id="pt_a", person_id=alice.id)
    fr_unlinked = FaceRef(uploaded_file_id=f.id, qdrant_point_id="pt_b", person_id=None)
    db_session.add_all([fr_linked, fr_unlinked])
    db_session.commit()

    relations = find_co_occurrences_in_file(db_session, f.id)
    assert relations == []


def test_get_top_co_appearances(db_session):
    alice = create_person(db_session, "Alice")
    bob = create_person(db_session, "Bob")
    carol = create_person(db_session, "Carol")
    f = _make_file(db_session)

    record_co_appearance(db_session, alice.id, bob.id, f.id)
    record_co_appearance(db_session, alice.id, bob.id, f.id)
    record_co_appearance(db_session, alice.id, carol.id, f.id)

    top = get_top_co_appearances(db_session, alice.id)
    assert top[0]["other_person_id"] == bob.id
    assert top[0]["co_appearance_count"] == 2


def test_list_accompany_relations(db_session):
    alice = create_person(db_session, "Alice")
    bob = create_person(db_session, "Bob")
    f = _make_file(db_session)
    record_co_appearance(db_session, alice.id, bob.id, f.id)

    relations = list_accompany_relations(db_session)
    assert len(relations) == 1
    assert relations[0]["co_appearance_count"] == 1


# --- reporting ---


def test_supported_templates_not_empty():
    assert len(SUPPORTED_TEMPLATES) > 0
    assert "person_profile" in SUPPORTED_TEMPLATES


def test_generate_report_creates_file_and_row(db_session, tmp_path, monkeypatch):
    user = _make_user(db_session)

    import app.services.intelligence.reporting as rep_module

    class _MockBlock:
        text = "## Intelligence Report\n\nAlice Chen: Affiliation — Acme Corp."

    class _MockResponse:
        content = [_MockBlock()]

    class _MockMessages:
        def create(self, **kwargs):
            return _MockResponse()

    class _MockClient:
        messages = _MockMessages()

    monkeypatch.setattr(rep_module, "_anthropic_client", _MockClient())
    monkeypatch.setattr(rep_module.settings, "data_dir", str(tmp_path))

    report = generate_report(
        db_session,
        "person_profile",
        {"name": "Alice Chen", "affiliation": "Acme Corp"},
        user.id,
    )

    assert report.id is not None
    assert report.template_name == "person_profile"
    assert report.output_path is not None
    import os

    assert os.path.exists(report.output_path)
    content = open(report.output_path).read()
    assert "Intelligence Report" in content


def test_generate_report_unknown_template(db_session):
    user = _make_user(db_session)
    with pytest.raises(ValueError, match="Unknown template"):
        generate_report(db_session, "nonexistent_template", {}, user.id)


def test_list_reports_returns_user_reports(db_session, tmp_path, monkeypatch):
    user = _make_user(db_session)

    import app.services.intelligence.reporting as rep_module

    class _MockBlock:
        text = "Report content"

    class _MockResponse:
        content = [_MockBlock()]

    class _MockMessages:
        def create(self, **kwargs):
            return _MockResponse()

    class _MockClient:
        messages = _MockMessages()

    monkeypatch.setattr(rep_module, "_anthropic_client", _MockClient())
    monkeypatch.setattr(rep_module.settings, "data_dir", str(tmp_path))

    generate_report(db_session, "entity_summary", {"entities": "Alice, Bob"}, user.id)
    generate_report(db_session, "co_appearance", {"pairs": "Alice-Bob: 3"}, user.id)

    reports = list_reports(db_session, user.id)
    assert len(reports) == 2


def test_get_report_not_found(db_session):
    assert get_report(db_session, 999999) is None
