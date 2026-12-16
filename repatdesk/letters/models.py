"""Letter templates for consultation and repatriation requests."""

from __future__ import annotations

from django.db import models
from django.urls import reverse

from repatdesk.cases.models import Correspondence


class LetterTemplate(models.Model):
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=80, unique=True)
    kind = models.CharField(
        max_length=24,
        choices=Correspondence.Kind.choices,
        default=Correspondence.Kind.OTHER,
        help_text="Saved letters get this kind, which drives computed deadlines.",
    )
    description = models.CharField(max_length=500, blank=True)
    subject = models.CharField(max_length=500)
    body = models.TextField(
        help_text="Plain text with {{ placeholders }}. See the list of placeholders below."
    )
    is_builtin = models.BooleanField(default=False, editable=False)
    active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=100)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("letters:compose") + f"?template={self.slug}"
