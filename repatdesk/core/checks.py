"""Startup checks that stop a misconfigured server before it handles data."""

from __future__ import annotations

from django.conf import settings
from django.core.checks import Error, Tags, Warning, register
from django.db import connections


@register(Tags.security, deploy=False)
def check_encryption_keys(app_configs=None, **kwargs):
    from cryptography.fernet import Fernet

    errors = []
    keys = settings.REPATDESK_ENCRYPTION_KEYS
    if not keys and not (settings.DEBUG or settings.REPATDESK_TESTING):
        errors.append(
            Error(
                "REPATDESK_ENCRYPTION_KEYS is not set.",
                hint="Run `python manage.py generate_encryption_key` and set the result.",
                id="repatdesk.E001",
            )
        )
    for index, key in enumerate(keys):
        try:
            Fernet(key.encode())
        except (ValueError, TypeError):
            errors.append(
                Error(
                    f"Encryption key #{index + 1} in REPATDESK_ENCRYPTION_KEYS is not a valid "
                    "Fernet key.",
                    id="repatdesk.E002",
                )
            )
    return errors


@register(Tags.database)
def check_database_vendor(app_configs=None, databases=None, **kwargs):
    vendor = connections["default"].vendor
    if vendor != "postgresql":
        return [
            Error(
                f"Repatdesk requires PostgreSQL; DATABASE_URL points at {vendor}.",
                hint="Use the bundled docker-compose.yml or set DATABASE_URL=postgres://...",
                id="repatdesk.E003",
            )
        ]
    return []


@register(Tags.security, deploy=True)
def check_secure_deploy(app_configs=None, **kwargs):
    warnings = []
    if not settings.SESSION_COOKIE_SECURE:
        warnings.append(
            Warning(
                "Session cookies are not marked secure.",
                hint="Serve Repatdesk over HTTPS and set REPATDESK_SECURE_COOKIES=true.",
                id="repatdesk.W001",
            )
        )
    return warnings
