import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.services.auth import ensure_demo_admin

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
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    ensure_demo_admin(db_session)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_login_returns_valid_jwt(client):
    response = client.post(
        "/api/auth/login",
        data={
            "username": settings.demo_admin_username,
            "password": settings.demo_admin_password,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and body["access_token"]


def test_login_rejects_wrong_password(client):
    response = client.post(
        "/api/auth/login",
        data={"username": settings.demo_admin_username, "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_login_rejects_unknown_username(client):
    response = client.post(
        "/api/auth/login",
        data={"username": "nobody", "password": "whatever"},
    )
    assert response.status_code == 401


def test_protected_route_rejects_missing_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_protected_route_rejects_invalid_token(client):
    response = client.get(
        "/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401


def test_protected_route_accepts_valid_token(client):
    login_response = client.post(
        "/api/auth/login",
        data={
            "username": settings.demo_admin_username,
            "password": settings.demo_admin_password,
        },
    )
    token = login_response.json()["access_token"]
    response = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["username"] == settings.demo_admin_username
