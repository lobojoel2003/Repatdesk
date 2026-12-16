"""Audit trail helpers.

The middleware stores the acting user and client address in a context
variable for the duration of a request, so model signals can attribute
changes without threading the request through every call.
"""

from __future__ import annotations

import contextvars
import logging
from dataclasses import dataclass
from typing import Any

from django.db import models

from repatdesk.core.models import AuditEvent

logger = logging.getLogger("repatdesk.audit")


@dataclass
class AuditContext:
    user: Any = None
    ip_address: str | None = None


_context: contextvars.ContextVar[AuditContext | None] = contextvars.ContextVar(
    "repatdesk_audit_context", default=None
)


def set_context(user=None, ip_address: str | None = None) -> contextvars.Token:
    return _context.set(AuditContext(user=user, ip_address=ip_address))


def reset_context(token: contextvars.Token) -> None:
    _context.reset(token)


def current_user():
    ctx = _context.get()
    user = ctx.user if ctx else None
    if user is not None and getattr(user, "is_authenticated", False):
        return user
    return None


def client_ip(request) -> str | None:
    return request.META.get("REMOTE_ADDR") or None


def record(
    action: str,
    obj: models.Model | None = None,
    *,
    user=None,
    ip_address: str | None = None,
    details: dict | None = None,
    object_repr: str | None = None,
) -> AuditEvent:
    ctx = _context.get()
    if user is None:
        user = current_user()
    if ip_address is None and ctx is not None:
        ip_address = ctx.ip_address
    if user is not None and not getattr(user, "is_authenticated", False):
        user = None
    event = AuditEvent.objects.create(
        user=user,
        username=getattr(user, "get_username", lambda: "")() if user else "system",
        action=action,
        object_type=obj._meta.label if obj is not None else "",
        object_id=str(obj.pk) if obj is not None and obj.pk is not None else "",
        object_repr=(
            object_repr if object_repr is not None else str(obj) if obj is not None else ""
        )[:255],
        ip_address=ip_address,
        details=details or {},
    )
    logger.info("audit %s %s %s", event.username, action, event.object_repr)
    return event
