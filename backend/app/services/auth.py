from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import JWT_ALGORITHM, settings
from app.models.user import User

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    Hash a plaintext password for storage.

    Args:
        password (str): The plaintext password to hash.

    Returns:
        str: A bcrypt password hash safe to store in the database.

    Notes:
        Never store or log the plaintext password passed to this function.
    """
    return _pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """
    Check a plaintext password against a stored bcrypt hash.

    Args:
        password (str): The plaintext password to verify.
        password_hash (str): The bcrypt hash to verify against.

    Returns:
        bool: True if the password matches the hash, False otherwise.

    Notes:
        Returns False rather than raising for a malformed hash.
    """
    return _pwd_context.verify(password, password_hash)


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    """
    Create a signed JWT access token for a given subject.

    Args:
        subject (str): The token subject, typically the username.
        expires_delta (timedelta | None): Optional override for token
            lifetime. Defaults to settings.jwt_expire_minutes.

    Returns:
        str: An encoded JWT access token.

    Notes:
        Signed with app.config.settings.secret_key using JWT_ALGORITHM.
    """
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.jwt_expire_minutes)
    )
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """
    Decode and verify a JWT access token.

    Args:
        token (str): The encoded JWT access token.

    Returns:
        dict[str, Any]: The decoded token payload.

    Notes:
        Raises jwt.PyJWTError (or a subclass, e.g. ExpiredSignatureError)
        if the token is invalid, malformed, or expired. Callers are
        responsible for translating that into an HTTP response.
    """
    return jwt.decode(token, settings.secret_key, algorithms=[JWT_ALGORITHM])


def get_user_by_username(db: Session, username: str) -> User | None:
    """
    Look up a user by username.

    Args:
        db (Session): An active SQLAlchemy session.
        username (str): The username to look up.

    Returns:
        User | None: The matching user, or None if no user exists.

    Notes:
        Username lookups are case-sensitive.
    """
    return db.query(User).filter(User.username == username).first()


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    """
    Verify a username/password pair against stored credentials.

    Args:
        db (Session): An active SQLAlchemy session.
        username (str): The username to authenticate.
        password (str): The plaintext password to verify.

    Returns:
        User | None: The authenticated user, or None if the username
            does not exist or the password is incorrect.

    Notes:
        Never logs the plaintext password.
    """
    user = get_user_by_username(db, username)
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def ensure_demo_admin(db: Session) -> User:
    """
    Create the demo admin user if it does not already exist.

    Args:
        db (Session): An active SQLAlchemy session.

    Returns:
        User: The existing or newly created demo admin user.

    Notes:
        Idempotent — safe to call on every app startup or seed run.
        Credentials come from settings.demo_admin_username /
        settings.demo_admin_password.
    """
    existing = get_user_by_username(db, settings.demo_admin_username)
    if existing is not None:
        return existing
    user = User(
        username=settings.demo_admin_username,
        password_hash=hash_password(settings.demo_admin_password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
