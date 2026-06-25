import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models.enums import Modality
from app.services.auth import create_access_token, ensure_demo_admin
from app.services.ingestion import (
    UnsupportedFileTypeError,
    ingest_upload,
    resolve_modality,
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
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    return tmp_path


@pytest.fixture()
def client(db_session, upload_dir):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    ensure_demo_admin(db_session)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers(db_session):
    user = ensure_demo_admin(db_session)
    token = create_access_token(subject=user.username)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(
    "filename,expected_modality",
    [
        ("clip.mp3", Modality.AUDIO),
        ("clip.wav", Modality.AUDIO),
        ("clip.mp4", Modality.VIDEO),
        ("clip.avi", Modality.VIDEO),
        ("doc.pdf", Modality.DOCUMENT),
        ("doc.docx", Modality.DOCUMENT),
        ("doc.txt", Modality.DOCUMENT),
        ("capture.pcap", Modality.PCAP),
    ],
)
def test_resolve_modality_supported_types(filename, expected_modality):
    assert resolve_modality(filename) == expected_modality


def test_resolve_modality_rejects_unsupported_type():
    with pytest.raises(UnsupportedFileTypeError):
        resolve_modality("malware.exe")


def test_ingest_upload_creates_row_and_stored_file(db_session, upload_dir):
    uploaded = ingest_upload(db_session, filename="notes.txt", content=b"hello world")

    assert uploaded.id is not None
    assert uploaded.modality == Modality.DOCUMENT
    assert uploaded.size_bytes == len(b"hello world")

    stored_files = list((upload_dir / "uploads").iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].read_bytes() == b"hello world"


@pytest.mark.parametrize(
    "filename,content_type",
    [
        ("clip.mp3", "audio/mpeg"),
        ("clip.mp4", "video/mp4"),
        ("doc.pdf", "application/pdf"),
        (
            "doc.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        ("doc.txt", "text/plain"),
        ("capture.pcap", "application/vnd.tcpdump.pcap"),
    ],
)
def test_upload_endpoint_accepts_each_supported_type(client, auth_headers, filename, content_type):
    response = client.post(
        "/api/uploads",
        files={"file": (filename, io.BytesIO(b"some bytes"), content_type)},
        headers=auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == filename
    assert body["status"] == "uploaded"


def test_upload_endpoint_rejects_unsupported_type(client, auth_headers):
    response = client.post(
        "/api/uploads",
        files={"file": ("virus.exe", io.BytesIO(b"x"), "application/octet-stream")},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]


def test_upload_endpoint_requires_auth(client):
    response = client.post(
        "/api/uploads",
        files={"file": ("notes.txt", io.BytesIO(b"hi"), "text/plain")},
    )
    assert response.status_code == 401


def test_list_uploads_returns_created_files(client, auth_headers):
    client.post(
        "/api/uploads",
        files={"file": ("notes.txt", io.BytesIO(b"hi"), "text/plain")},
        headers=auth_headers,
    )
    response = client.get("/api/uploads", headers=auth_headers)
    assert response.status_code == 200
    filenames = [item["filename"] for item in response.json()]
    assert "notes.txt" in filenames
