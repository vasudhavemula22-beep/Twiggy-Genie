"""Shared FastAPI dependencies for authentication and DB access."""

from fastapi import Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.security import authenticate_bearer_token, extract_bearer_from_header
from app.database import get_db
from app.models.tables import User


def get_current_token(authorization: str | None = Header(default=None)) -> str:
    token = extract_bearer_from_header(authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization: Bearer <token> header.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


def get_current_user(
    token: str = Depends(get_current_token),
    db: Session = Depends(get_db),
) -> User:
    user = authenticate_bearer_token(db, token)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    token = extract_bearer_from_header(authorization)
    if not token:
        return None
    return authenticate_bearer_token(db, token)


def get_sse_user(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate SSE EventSource streams (supports Authorization header or ?token=)."""
    raw = extract_bearer_from_header(authorization) or (token.strip() if token else None)
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token.")
    user = authenticate_bearer_token(db, raw)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.")
    return user
