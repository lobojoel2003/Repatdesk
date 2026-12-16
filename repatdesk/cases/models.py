"""Institutions, cases and everything that happens on them."""

from __future__ import annotations

import re
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.urls import reverse
from django.utils import timezone

from repatdesk.core.models import AccessProtocol, ProtectedQuerySet

User = settings.AUTH_USER_MODEL


def normalize_name(name: str) -> str:
    text = (name or "").casefold()
    text = re.sub(r"^the\s+", "", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# Institutions
# ---------------------------------------------------------------------------


class InstitutionQuerySet(models.QuerySet):
    def find(self, name: str):
        key = normalize_name(name)
        if not key:
            return None
        found = self.filter(normalized_name=key).first()
        if found:
            return found
        for institution in self.exclude(aliases=[]).only("id", "aliases"):
            if key in {normalize_name(a) for a in institution.aliases}:
                return self.get(pk=institution.pk)
        return None


class Institution(models.Model):
    class Kind(models.TextChoices):
        MUSEUM = "museum", "Museum"
        UNIVERSITY = "university", "University or college"
        FEDERAL = "federal", "Federal agency"
        STATE = "state", "State or local government"
        PRIVATE = "private", "Private collection or society"
        OTHER = "other", "Other"

    name = models.CharField(max_length=500)
    normalized_name = models.CharField(max_length=500, unique=True, editable=False)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.MUSEUM)
    city = models.CharField(max_length=120, blank=True)
    state = models.CharField(max_length=2, blank=True)
    address = models.TextField(blank=True)
    website = models.URLField(blank=True)
    aliases = models.JSONField(
        default=list,
        blank=True,
        help_text="Other names this institution appears under in notices.",
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = InstitutionQuerySet.as_manager()

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        self.normalized_name = normalize_name(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("cases:institution_detail", args=[self.pk])

    @property
    def location(self) -> str:
        return ", ".join(p for p in (self.city, self.state) if p)

    @classmethod
    def guess_kind(cls, name: str) -> str:
        lowered = name.lower()
        if any(
            w in lowered
            for w in (
                "u.s. department",
                "forest service",
                "bureau of",
                "army corps",
                "national park",
                "fish and wildlife",
                "tennessee valley",
            )
        ):
            return cls.Kind.FEDERAL
        if any(w in lowered for w in ("university", "college")):
            return cls.Kind.UNIVERSITY
        if any(w in lowered for w in ("department of transportation", "state of ", "county")):
            return cls.Kind.STATE
        if "museum" in lowered:
            return cls.Kind.MUSEUM
        return cls.Kind.OTHER


class Contact(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField(max_length=255)
    title = models.CharField(max_length=255, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=64, blank=True)
    is_primary = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-is_primary", "name"]

    def __str__(self) -> str:
        return f"{self.name}, {self.title}" if self.title else self.name


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------


class CaseQuerySet(ProtectedQuerySet):
    protocol_paths = ("protocols",)

    def open(self):
        return self.filter(status__in=Case.OPEN_STATUSES)


class Case(models.Model):
    class Kind(models.TextChoices):
        HUMAN_REMAINS = "human_remains", "Ancestors and associated funerary objects"
        CULTURAL_ITEMS = "cultural_items", "Cultural items"
        DISPOSITION = "disposition", "Disposition (Federal or Tribal lands)"
        CONSULTATION = "consultation", "Consultation or duty of care"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        REVIEWING = "reviewing", "Reviewing"
        CONSULTING = "consulting", "In consultation"
        REQUESTED = "requested", "Request submitted"
        AWAITING = "awaiting_transfer", "Awaiting transfer"
        REPATRIATED = "repatriated", "Repatriated"
        NO_ACTION = "no_action", "Closed: no action"
        CLOSED = "closed", "Closed"

    class Priority(models.TextChoices):
        HIGH = "high", "High"
        NORMAL = "normal", "Normal"
        LOW = "low", "Low"

    OPEN_STATUSES = (
        Status.NEW,
        Status.REVIEWING,
        Status.CONSULTING,
        Status.REQUESTED,
        Status.AWAITING,
    )

    reference = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=500)
    institution = models.ForeignKey(Institution, on_delete=models.PROTECT, related_name="cases")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.HUMAN_REMAINS)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.NEW, db_index=True
    )
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    summary = models.TextField(
        blank=True,
        help_text="What the institution holds and what the office knows. Stays on this server.",
    )
    ancestors_count = models.PositiveIntegerField(
        null=True, blank=True, verbose_name="ancestors (minimum number of individuals)"
    )
    funerary_objects_count = models.PositiveIntegerField(
        null=True, blank=True, verbose_name="associated funerary objects"
    )
    notice_submitted_on = models.DateField(
        null=True,
        blank=True,
        help_text="If known, when the institution submitted its notice to National NAGPRA.",
    )
    lead = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="led_cases"
    )
    protocols = models.ManyToManyField(
        AccessProtocol,
        blank=True,
        related_name="cases",
        help_text="Only people holding every selected protocol can see this case and its records.",
    )
    opened_on = models.DateField(default=timezone.localdate)
    closed_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CaseQuerySet.as_manager()

    class Meta:
        ordering = ["-opened_on", "-id"]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"

    def save(self, *args, **kwargs):
        if self.reference:
            return super().save(*args, **kwargs)
        for _ in range(10):
            self.reference = self._next_reference()
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                self.reference = ""
        raise IntegrityError("Could not allocate a case reference")

    def get_absolute_url(self) -> str:
        return reverse("cases:case_detail", args=[self.reference])

    @property
    def is_open(self) -> bool:
        return self.status in self.OPEN_STATUSES

    @property
    def is_restricted(self) -> bool:
        return self.pk is not None and self.protocols.exists()

    def _next_reference(self) -> str:
        year = (self.opened_on or timezone.localdate()).year
        prefix = f"RD-{year}-"
        last = (
            Case.objects.filter(reference__startswith=prefix)
            .order_by("-reference")
            .values_list("reference", flat=True)
            .first()
        )
        number = int(last.rsplit("-", 1)[1]) + 1 if last else 1
        return f"{prefix}{number:04d}"


# ---------------------------------------------------------------------------
# Deadlines
# ---------------------------------------------------------------------------


class Anchor(models.TextChoices):
    PUBLICATION = "publication", "Notice publication date"
    TRANSFER = "transfer", "Date repatriation or disposition may occur"
    NOTICE_SUBMITTED = "notice_submitted", "Institution submitted notice to National NAGPRA"
    REPATRIATION_REQUEST = "repatriation_request", "Repatriation request sent"
    CONSULTATION_REQUEST = "consultation_request", "Consultation request sent"


class DeadlineKind(models.TextChoices):
    REGULATORY = "regulatory", "Regulatory"
    INTERNAL = "internal", "Office target"
    CUSTOM = "custom", "Custom"


class DeadlineRule(models.Model):
    """How a date on a case is computed. Editable by coordinators."""

    key = models.SlugField(max_length=64, unique=True)
    label = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    anchor = models.CharField(max_length=32, choices=Anchor.choices)
    offset_days = models.IntegerField(help_text="Days after the anchor date (negative = before).")
    kind = models.CharField(max_length=16, choices=DeadlineKind.choices)
    citation = models.CharField(max_length=255, blank=True)
    notice_types = models.JSONField(
        default=list, blank=True, help_text="Limit to these notice types (empty = all)."
    )
    case_kinds = models.JSONField(
        default=list, blank=True, help_text="Limit to these case kinds (empty = all)."
    )
    is_milestone = models.BooleanField(
        default=False,
        help_text="A date that passes rather than a task to complete; never counted as overdue.",
    )
    active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "key"]

    def __str__(self) -> str:
        return self.label


class DeadlineQuerySet(ProtectedQuerySet):
    protocol_paths = ("case__protocols",)

    def open(self):
        return self.filter(completed_at__isnull=True)

    def actionable(self):
        """Tasks, not milestones such as "repatriation may occur"."""
        return self.filter(is_milestone=False)

    def overdue(self, today=None):
        return self.open().actionable().filter(due_date__lt=today or timezone.localdate())

    def needing_attention(self, today=None):
        """Open tasks plus milestones that have not passed yet."""
        today = today or timezone.localdate()
        return self.open().exclude(is_milestone=True, due_date__lt=today)

    def upcoming(self, days: int = 30, today=None):
        today = today or timezone.localdate()
        return self.open().filter(due_date__gte=today, due_date__lte=today + timedelta(days=days))

    def on_open_cases(self):
        return self.filter(case__status__in=Case.OPEN_STATUSES)


class Deadline(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="deadlines")
    rule = models.ForeignKey(
        DeadlineRule, null=True, blank=True, on_delete=models.SET_NULL, related_name="deadlines"
    )
    source_key = models.CharField(max_length=80, blank=True)
    label = models.CharField(max_length=255)
    due_date = models.DateField(db_index=True)
    kind = models.CharField(
        max_length=16, choices=DeadlineKind.choices, default=DeadlineKind.CUSTOM
    )
    citation = models.CharField(max_length=255, blank=True)
    basis = models.CharField(max_length=255, blank=True, help_text="How the date was computed.")
    is_computed = models.BooleanField(default=False)
    is_milestone = models.BooleanField(default=False)
    note = models.CharField(max_length=500, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = DeadlineQuerySet.as_manager()

    class Meta:
        ordering = ["due_date", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["case", "rule", "source_key"],
                condition=models.Q(is_computed=True),
                name="unique_computed_deadline",
            )
        ]

    def __str__(self) -> str:
        return f"{self.due_date} {self.label}"

    @property
    def is_done(self) -> bool:
        return self.completed_at is not None

    def days_left(self, today=None) -> int:
        return (self.due_date - (today or timezone.localdate())).days

    @property
    def urgency(self) -> str:
        if self.is_done:
            return "done"
        days = self.days_left()
        if days < 0:
            return "passed" if self.is_milestone else "overdue"
        if days <= 7:
            return "soon"
        if days <= 30:
            return "upcoming"
        return "later"


# ---------------------------------------------------------------------------
# Correspondence, meetings, decisions
# ---------------------------------------------------------------------------


class CaseChildQuerySet(ProtectedQuerySet):
    protocol_paths = ("protocols", "case__protocols")


class Correspondence(models.Model):
    class Direction(models.TextChoices):
        OUTGOING = "out", "Sent by the office"
        INCOMING = "in", "Received from the institution"

    class Kind(models.TextChoices):
        CONSULTATION_REQUEST = "consultation_request", "Consultation request"
        REPATRIATION_REQUEST = "repatriation_request", "Repatriation request"
        INFORMATION_REQUEST = "information_request", "Request for information"
        NOTICE_COMMENT = "notice_comment", "Comment or objection on a notice"
        DUTY_OF_CARE = "duty_of_care", "Duty of care consultation"
        RESPONSE = "response", "Response"
        FOLLOW_UP = "follow_up", "Follow-up"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SENT = "sent", "Sent"
        RECEIVED = "received", "Received"

    class Method(models.TextChoices):
        EMAIL = "email", "Email"
        MAIL = "mail", "Mail"
        PORTAL = "portal", "Online portal"
        PHONE = "phone", "Phone call"
        HAND = "hand", "Hand delivered"
        OTHER = "other", "Other"

    institution = models.ForeignKey(
        Institution, on_delete=models.PROTECT, related_name="correspondence"
    )
    case = models.ForeignKey(
        Case, null=True, blank=True, on_delete=models.SET_NULL, related_name="correspondence"
    )
    direction = models.CharField(
        max_length=3, choices=Direction.choices, default=Direction.OUTGOING
    )
    kind = models.CharField(max_length=24, choices=Kind.choices, default=Kind.OTHER)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.EMAIL)
    subject = models.CharField(max_length=500)
    body = models.TextField(blank=True)
    date = models.DateField(null=True, blank=True, help_text="Date sent or received.")
    contact = models.ForeignKey(
        Contact, null=True, blank=True, on_delete=models.SET_NULL, related_name="correspondence"
    )
    template_slug = models.CharField(max_length=80, blank=True)
    protocols = models.ManyToManyField(AccessProtocol, blank=True, related_name="correspondence")
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CaseChildQuerySet.as_manager()

    class Meta:
        ordering = ["-date", "-created_at"]
        verbose_name_plural = "correspondence"

    def __str__(self) -> str:
        return self.subject

    def get_absolute_url(self) -> str:
        return reverse("cases:correspondence_detail", args=[self.pk])


class Meeting(models.Model):
    class Kind(models.TextChoices):
        CONSULTATION = "consultation", "Consultation"
        SITE_VISIT = "site_visit", "Site or collection visit"
        TRANSFER = "transfer", "Repatriation or transfer"
        INTERNAL = "internal", "Internal or committee"
        OTHER = "other", "Other"

    institution = models.ForeignKey(Institution, on_delete=models.PROTECT, related_name="meetings")
    case = models.ForeignKey(
        Case, null=True, blank=True, on_delete=models.SET_NULL, related_name="meetings"
    )
    title = models.CharField(max_length=255)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.CONSULTATION)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    location = models.CharField(max_length=255, blank=True, help_text="Place or call link.")
    agenda = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    protocols = models.ManyToManyField(AccessProtocol, blank=True, related_name="meetings")
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CaseChildQuerySet.as_manager()

    class Meta:
        ordering = ["-starts_at"]

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("cases:meeting_detail", args=[self.pk])


class Attendee(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="attendees")
    name = models.CharField(max_length=255)
    affiliation = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=255, blank=True)
    contact = models.ForeignKey(
        Contact, null=True, blank=True, on_delete=models.SET_NULL, related_name="attendance"
    )
    present = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Decision(models.Model):
    class Outcome(models.TextChoices):
        AGREED = "agreed", "Agreed"
        PENDING = "pending", "Pending"
        DECLINED = "declined", "Declined"
        DEFERRED = "deferred", "Deferred"
        INFO = "info", "For the record"

    institution = models.ForeignKey(Institution, on_delete=models.PROTECT, related_name="decisions")
    case = models.ForeignKey(
        Case, null=True, blank=True, on_delete=models.SET_NULL, related_name="decisions"
    )
    meeting = models.ForeignKey(
        Meeting, null=True, blank=True, on_delete=models.SET_NULL, related_name="decisions"
    )
    decided_on = models.DateField(default=timezone.localdate)
    summary = models.CharField(max_length=500)
    details = models.TextField(blank=True)
    decided_by = models.CharField(
        max_length=255, blank=True, help_text="Who decided, e.g. Tribal Council, NAGPRA committee."
    )
    outcome = models.CharField(max_length=10, choices=Outcome.choices, default=Outcome.AGREED)
    protocols = models.ManyToManyField(AccessProtocol, blank=True, related_name="decisions")
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = CaseChildQuerySet.as_manager()

    class Meta:
        ordering = ["-decided_on", "-id"]

    def __str__(self) -> str:
        return self.summary


# ---------------------------------------------------------------------------
# Encrypted documents
# ---------------------------------------------------------------------------


class DocumentQuerySet(ProtectedQuerySet):
    protocol_paths = (
        "protocols",
        "case__protocols",
        "correspondence__protocols",
        "meeting__protocols",
    )


class Document(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    institution = models.ForeignKey(
        Institution, null=True, blank=True, on_delete=models.PROTECT, related_name="documents"
    )
    case = models.ForeignKey(
        Case, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    correspondence = models.ForeignKey(
        Correspondence, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    meeting = models.ForeignKey(
        Meeting, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120, default="application/octet-stream")
    size = models.PositiveBigIntegerField(default=0)
    sha256 = models.CharField(max_length=64)
    storage_name = models.CharField(max_length=64, unique=True, editable=False)
    protocols = models.ManyToManyField(AccessProtocol, blank=True, related_name="documents")
    uploaded_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    objects = DocumentQuerySet.as_manager()

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("cases:document_download", args=[self.pk])
