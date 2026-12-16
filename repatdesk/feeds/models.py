"""Private calendar feed tokens."""

from __future__ import annotations

import secrets

from django.conf import settings
from django.db import models


def new_token() -> str:
    return secrets.token_urlsafe(32)


class CalendarToken(models.Model):
    """A secret URL that lets a calendar app subscribe to one person's dates.

    The feed carries only case references, institution names, deadline labels
    and meeting times. It never includes case notes, summaries or anything
    covered by an access protocol beyond the case reference.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendar_token"
    )
    token = models.CharField(max_length=64, unique=True, default=new_token)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"Calendar feed for {self.user}"

    def regenerate(self) -> None:
        self.token = new_token()
        self.save(update_fields=["token"])
