"""Encrypted document storage.

Files are encrypted with Fernet (AES-128-CBC with an HMAC-SHA256 tag) before
they are written, stored under random names, and decrypted only inside an
authenticated, protocol-checked download view. The original filename never
appears on disk.

Keys come from ``REPATDESK_ENCRYPTION_KEYS`` (comma separated). The first key
encrypts; every key can decrypt, so old keys can be retired after running
``manage.py rotate_encryption_keys``.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

__all__ = [
    "InvalidToken",
    "decrypt_file",
    "delete_file",
    "encrypt_and_store",
    "generate_key",
    "get_fernet",
    "rotate_file",
]


def generate_key() -> str:
    return Fernet.generate_key().decode()


def _dev_key() -> bytes:
    digest = hashlib.sha256(f"repatdesk-dev:{settings.SECRET_KEY}".encode()).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet() -> MultiFernet:
    keys = list(settings.REPATDESK_ENCRYPTION_KEYS)
    if not keys:
        if settings.DEBUG or getattr(settings, "REPATDESK_TESTING", False):
            return MultiFernet([Fernet(_dev_key())])
        raise ImproperlyConfigured(
            "REPATDESK_ENCRYPTION_KEYS is not set. Generate one with "
            "`python manage.py generate_encryption_key`."
        )
    try:
        return MultiFernet([Fernet(k.encode()) for k in keys])
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured(f"Invalid REPATDESK_ENCRYPTION_KEYS: {exc}") from exc


def _document_dir() -> Path:
    path = Path(settings.REPATDESK_DOCUMENT_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _path_for(storage_name: str) -> Path:
    if not storage_name or not all(c in "0123456789abcdef" for c in storage_name):
        raise ValueError("Invalid storage name")
    return _document_dir() / storage_name[:2] / f"{storage_name}.bin"


def encrypt_and_store(data: bytes) -> tuple[str, str]:
    """Encrypt ``data`` and write it. Returns ``(storage_name, sha256)``."""
    storage_name = secrets.token_hex(16)
    path = _path_for(storage_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    token = get_fernet().encrypt(data)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as handle:
        handle.write(token)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    return storage_name, hashlib.sha256(data).hexdigest()


def decrypt_file(storage_name: str) -> bytes:
    with open(_path_for(storage_name), "rb") as handle:
        return get_fernet().decrypt(handle.read())


def rotate_file(storage_name: str) -> None:
    """Re-encrypt one file with the current primary key."""
    path = _path_for(storage_name)
    with open(path, "rb") as handle:
        token = get_fernet().rotate(handle.read())
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as handle:
        handle.write(token)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def delete_file(storage_name: str) -> None:
    with contextlib.suppress(FileNotFoundError, ValueError):
        _path_for(storage_name).unlink()
