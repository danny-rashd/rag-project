import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.enums import AlertStatus, FileStatus, Modality
from app.models.uploaded_file import UploadedFile
from app.services.early_warning import (
    check_all_alerts,
    check_keyword_alerts,
    deactivate_watchlist_entry,
    dismiss_alert,
    list_alerts,
    list_watchlist,
    register_face,
    register_keyword,
    register_voiceprint,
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


def _make_file(db_session, filename: str = "sample.txt") -> UploadedFile:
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


# --- watchlist registration ---


def test_register_keyword_creates_entry(db_session):
    entry = register_keyword(db_session, "Target Alpha", "explosive")
    assert entry.id is not None
    assert entry.keyword == "explosive"
    assert entry.is_active is True


def test_register_face_creates_entry(db_session):
    entry = register_face(db_session, "Suspect A", "qdrant-uuid-abc")
    assert entry.id is not None
    assert entry.qdrant_point_id == "qdrant-uuid-abc"
    assert entry.is_active is True


def test_register_voiceprint_creates_entry(db_session):
    entry = register_voiceprint(db_session, "Speaker X", "qdrant-uuid-def")
    assert entry.id is not None
    assert entry.qdrant_point_id == "qdrant-uuid-def"


def test_list_watchlist_returns_all(db_session):
    register_keyword(db_session, "A", "keyword_a")
    register_face(db_session, "B", "pt_b")
    entries = list_watchlist(db_session)
    assert len(entries) == 2


def test_deactivate_watchlist_entry(db_session):
    entry = register_keyword(db_session, "Old entry", "term")
    deactivated = deactivate_watchlist_entry(db_session, entry.id)
    assert deactivated.is_active is False


def test_deactivate_nonexistent_entry_returns_none(db_session):
    assert deactivate_watchlist_entry(db_session, 999999) is None


# --- keyword alert checking ---


def test_keyword_alert_triggered_on_match(db_session):
    register_keyword(db_session, "Weapons watch", "explosive")
    f = _make_file(db_session)

    alerts = check_keyword_alerts(
        db_session, f.id, "The package contained an explosive device."
    )
    assert len(alerts) == 1
    assert "explosive" in alerts[0].detected_data


def test_keyword_alert_case_insensitive(db_session):
    register_keyword(db_session, "Finance watch", "bitcoin")
    f = _make_file(db_session)

    alerts = check_keyword_alerts(db_session, f.id, "They discussed BITCOIN transfers.")
    assert len(alerts) == 1


def test_keyword_no_alert_when_not_present(db_session):
    register_keyword(db_session, "Watch X", "smuggling")
    f = _make_file(db_session)

    alerts = check_keyword_alerts(db_session, f.id, "A routine meeting about supply chains.")
    assert alerts == []


def test_keyword_no_alert_when_entry_inactive(db_session):
    entry = register_keyword(db_session, "Deactivated", "terror")
    deactivate_watchlist_entry(db_session, entry.id)
    f = _make_file(db_session)

    alerts = check_keyword_alerts(db_session, f.id, "A terrorism suspect was identified.")
    assert alerts == []


def test_multiple_keyword_entries_each_create_alert(db_session):
    register_keyword(db_session, "Watch A", "weapon")
    register_keyword(db_session, "Watch B", "smuggling")
    f = _make_file(db_session)

    alerts = check_keyword_alerts(
        db_session, f.id, "Weapon and smuggling activities detected."
    )
    assert len(alerts) == 2


def test_check_all_alerts_without_vector_checks(db_session):
    register_keyword(db_session, "Intel watch", "classified")
    f = _make_file(db_session)

    alerts = check_all_alerts(
        db_session, f.id, "The classified document was leaked.", run_vector_checks=False
    )
    assert len(alerts) == 1


# --- alert management ---


def test_list_alerts_returns_all_by_default(db_session):
    register_keyword(db_session, "K1", "alpha")
    register_keyword(db_session, "K2", "beta")
    f = _make_file(db_session)
    check_keyword_alerts(db_session, f.id, "alpha and beta present")

    alerts = list_alerts(db_session)
    assert len(alerts) == 2


def test_list_alerts_filters_by_status(db_session):
    register_keyword(db_session, "K", "gamma")
    f = _make_file(db_session)
    created = check_keyword_alerts(db_session, f.id, "gamma detected")
    dismiss_alert(db_session, created[0].id)

    new_alerts = list_alerts(db_session, status=AlertStatus.NEW)
    dismissed_alerts = list_alerts(db_session, status=AlertStatus.DISMISSED)
    assert len(new_alerts) == 0
    assert len(dismissed_alerts) == 1


def test_dismiss_alert_changes_status(db_session):
    register_keyword(db_session, "K", "delta")
    f = _make_file(db_session)
    alerts = check_keyword_alerts(db_session, f.id, "delta operation underway")

    updated = dismiss_alert(db_session, alerts[0].id)
    assert updated.status == AlertStatus.DISMISSED


def test_dismiss_nonexistent_alert_returns_none(db_session):
    assert dismiss_alert(db_session, 999999) is None
