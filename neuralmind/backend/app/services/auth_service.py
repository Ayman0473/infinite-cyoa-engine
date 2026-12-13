"""Authentication and user account business logic."""

from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserRead, UserUpdate


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def register_user(db: Session, payload: RegisterRequest) -> TokenResponse:
    """Register a new user account and issue initial access/refresh tokens."""
    normalized_email = _normalize_email(str(payload.email))
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise ConflictError("An account with this email already exists")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip() if payload.full_name else None,
        hashed_password=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return _build_token_response(user)


def authenticate_user(db: Session, payload: LoginRequest) -> TokenResponse:
    """Validate credentials and issue access/refresh tokens."""
    normalized_email = _normalize_email(str(payload.email))
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AuthenticationError("Invalid email or password")
    if not user.is_active:
        raise AuthenticationError("User account is inactive")

    return _build_token_response(user)


def refresh_access_token(db: Session, refresh_token: str) -> TokenResponse:
    """Verify a refresh token and issue a fresh token pair."""
    try:
        claims = decode_token(refresh_token, expected_type="refresh")
    except InvalidTokenError as exc:
        raise AuthenticationError("Invalid or expired refresh token") from exc

    user = db.get(User, claims["sub"])
    if user is None or not user.is_active:
        raise AuthenticationError("User not found or inactive")

    return _build_token_response(user)


def update_user_profile(db: Session, user: User, payload: UserUpdate) -> User:
    """Update authenticated user's profile fields."""
    if payload.full_name is not None:
        stripped = payload.full_name.strip()
        user.full_name = stripped or None
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _build_token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(subject=user.id),
        refresh_token=create_refresh_token(subject=user.id),
        user=UserRead.model_validate(user),
    )
