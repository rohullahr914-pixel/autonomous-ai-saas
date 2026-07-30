from __future__ import annotations

import base64
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.fernet import Fernet
from jose import JWTError, jwt
from passlib.context import CryptContext

from packages.core.config import get_settings


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return pwd_context.verify(password, hashed_password)


def create_access_token(subject: uuid.UUID, role: str, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "iss": settings.jwt_issuer,
        "sub": str(subject),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": expires_at,
        "jti": secrets.token_urlsafe(16),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm=ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=settings.jwt_issuer,
        )
    except JWTError as exc:
        raise ValueError("Invalid authentication token.") from exc


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def generate_api_key() -> tuple[str, str, str, str]:
    raw = f"ak_live_{secrets.token_urlsafe(32)}"
    return raw, raw[:12], raw[-4:], hash_api_key(raw)


def hash_api_key(api_key: str) -> str:
    settings = get_settings()
    digest = hmac.new(
        settings.secret_key.get_secret_value().encode(),
        api_key.encode(),
        digestmod="sha256",
    ).digest()
    return base64.urlsafe_b64encode(digest).decode()


def verify_api_key(raw_key: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_api_key(raw_key), stored_hash)


def get_fernet() -> Fernet:
    return Fernet(get_settings().derived_fernet_key)


def encrypt_secret(value: str) -> str:
    return get_fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    return get_fernet().decrypt(value.encode()).decode()

