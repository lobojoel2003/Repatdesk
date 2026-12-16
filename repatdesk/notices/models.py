"""Federal Register NAGPRA notices and the sync history."""

from __future__ import annotations

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models
from django.urls import reverse


class NoticeType(models.TextChoices):
    INVENTORY_COMPLETION = "inventory_completion", "Notice of Inventory Completion"
    INTENT_TO_REPATRIATE = "intent_to_repatriate", "Notice of Intent to Repatriate"
    INTENDED_DISPOSITION = "intended_disposition", "Notice of Intended Disposition"
    OTHER = "other", "Other NAGPRA notice"


class MatchLevel(models.TextChoices):
    NAMED = "named", "Names the tribe"
    AREA = "area", "Mentions a claimed area"
    NONE = "none", "No match"


class NoticeQuerySet(models.QuerySet):
    def matched(self):
        return self.exclude(match_level=MatchLevel.NONE)

    def inbox(self):
        """Matched notices nobody has triaged yet."""
        return self.matched().filter(triage_status=Notice.Triage.NEW)


class Notice(models.Model):
    class Triage(models.TextChoices):
        NEW = "new", "New"
        OPENED = "opened", "Case opened"
        LINKED = "linked", "Linked to existing case"
        DISMISSED = "dismissed", "Dismissed"

    document_number = models.CharField(max_length=40, unique=True)
    title = models.TextField()
    notice_type = models.CharField(
        max_length=32, choices=NoticeType.choices, default=NoticeType.OTHER, db_index=True
    )
    is_correction = models.BooleanField(
        default=False, help_text="A correction or amendment of an earlier notice."
    )
    institution_name = models.CharField(max_length=500, blank=True)
    institution_city = models.CharField(max_length=120, blank=True)
    institution_state = models.CharField(max_length=2, blank=True)
    publication_date = models.DateField(db_index=True)
    earliest_transfer_date = models.DateField(
        null=True,
        blank=True,
        help_text="Repatriation or disposition may occur on or after this date.",
    )
    transfer_date_source = models.CharField(max_length=120, blank=True)
    abstract = models.TextField(blank=True)
    action = models.CharField(max_length=255, blank=True)
    dates_text = models.TextField(blank=True)
    agencies = models.JSONField(default=list, blank=True)
    citation = models.CharField(max_length=64, blank=True)
    html_url = models.URLField(max_length=500, blank=True)
    pdf_url = models.URLField(max_length=500, blank=True)
    raw_text_url = models.URLField(max_length=500, blank=True)
    full_text = models.TextField(blank=True)
    raw = models.JSONField(default=dict, blank=True)

    match_level = models.CharField(
        max_length=8, choices=MatchLevel.choices, default=MatchLevel.NONE, db_index=True
    )
    match_details = models.JSONField(default=list, blank=True)
    matched_at = models.DateTimeField(null=True, blank=True)

    triage_status = models.CharField(
        max_length=16, choices=Triage.choices, default=Triage.NEW, db_index=True
    )
    triage_note = models.CharField(max_length=500, blank=True)
    triaged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    triaged_at = models.DateTimeField(null=True, blank=True)

    case = models.ForeignKey(
        "cases.Case", null=True, blank=True, on_delete=models.SET_NULL, related_name="notices"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Weighted full-text index maintained by PostgreSQL itself.
    search_vector = models.GeneratedField(
        expression=(
            SearchVector("title", weight="A", config="english")
            + SearchVector("institution_name", weight="A", config="english")
            + SearchVector("abstract", weight="B", config="english")
            + SearchVector("full_text", weight="C", config="english")
        ),
        output_field=SearchVectorField(),
        db_persist=True,
    )

    objects = NoticeQuerySet.as_manager()

    class Meta:
        ordering = ["-publication_date", "-document_number"]
        indexes = [
            models.Index(fields=["match_level", "triage_status"]),
            GinIndex(fields=["search_vector"], name="notice_search_gin"),
        ]

    def __str__(self) -> str:
        return f"{self.document_number}: {self.title}"

    def get_absolute_url(self) -> str:
        return reverse("notices:detail", args=[self.document_number])

    @property
    def is_demo(self) -> bool:
        return self.document_number.startswith("DEMO-")

    @property
    def named_terms(self) -> list[str]:
        return sorted({d["term"] for d in self.match_details if d.get("level") == "named"})

    @property
    def area_terms(self) -> list[str]:
        return sorted({d["term"] for d in self.match_details if d.get("level") == "area"})


class SyncRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCESS = "success", "Succeeded"
        FAILED = "failed", "Failed"

    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RUNNING)
    trigger = models.CharField(max_length=32, default="schedule")
    since = models.DateField(null=True, blank=True)
    fetched = models.PositiveIntegerField(default=0)
    created = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    matched = models.PositiveIntegerField(default=0)
    cases_opened = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
        get_latest_by = "started_at"

    def __str__(self) -> str:
        return f"Sync {self.started_at:%Y-%m-%d %H:%M} {self.status}"

    @property
    def duration(self):
        if self.finished_at:
            return self.finished_at - self.started_at
        return None
