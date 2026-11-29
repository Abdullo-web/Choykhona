"""Фото чеков: сохранение, чтение, удаление. Лежат в data/uploads/<чайхана>/, открываются только через API."""
import base64
import binascii
import uuid
from pathlib import Path

from app.common.errors import AppError
from app.config import settings

# Первые байты файла → расширение. Принимаем только картинки.
_SIGNATURES = {b"\xff\xd8\xff": ".jpg", b"\x89PNG\r\n\x1a\n": ".png", b"RIFF": ".webp"}
MEDIA_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def _root() -> Path:
    return Path(settings.uploads_dir).resolve()


def save_photo(tenant_id: int, data_url: str) -> str:
    """Принимает «data:image/jpeg;base64,...», сохраняет файл, возвращает путь внутри uploads."""
    payload = data_url.split(",", 1)[1] if data_url.startswith("data:") else data_url
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise AppError(422, "photo_invalid") from None
    if len(raw) > settings.max_photo_mb * 1024 * 1024:
        raise AppError(413, "photo_too_big")
    ext = next((e for sig, e in _SIGNATURES.items() if raw.startswith(sig)), None)
    if ext is None or (ext == ".webp" and raw[8:12] != b"WEBP"):
        raise AppError(422, "photo_invalid")
    relative = f"{tenant_id}/{uuid.uuid4().hex}{ext}"
    target = _root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    return relative


def photo_path(relative: str) -> Path:
    """Полный путь к фото (с защитой от выхода за папку uploads)."""
    target = (_root() / relative).resolve()
    if _root() not in target.parents:
        raise AppError(404, "not_found")
    return target


def delete_photo(relative: str | None) -> None:
    if relative:
        photo_path(relative).unlink(missing_ok=True)
