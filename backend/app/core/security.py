"""Пароли (хеш argon2 с солью) и вход через JWT в безопасном cookie (недоступен скриптам)."""
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Response

from app.config import settings

_hasher = PasswordHasher()
# Хеш-пустышка: проверяем его, когда логин не найден, чтобы по времени ответа нельзя было угадать логины.
_DUMMY_HASH = _hasher.hash("dummy-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, InvalidHashError):
        return False


SUPPORT_HOURS = 2


def create_token(user_id: int, tenant_id: int, token_version: int, support_by: int | None = None) -> str:
    """ver — версия входа: после смены пароля она растёт и старые входы перестают работать.
    support_by — администратор программы вошёл в чайхану «для помощи»: такой вход живёт 2 часа."""
    life = timedelta(hours=SUPPORT_HOURS) if support_by else timedelta(days=settings.jwt_days)
    payload = {
        "sub": str(user_id),
        "tid": tenant_id,
        "ver": token_version,
        "exp": datetime.now(UTC) + life,
    }
    if support_by:
        payload["sup"] = support_by
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.cookie_name,
        token,
        max_age=settings.jwt_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(settings.cookie_name, path="/", httponly=True, secure=settings.cookie_secure, samesite="lax")
