"""Office profile, watch terms, access protocols and the audit log."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class OfficeProfile(models.Model):
    """The one tribal office this installation belongs to.

    Each tribe runs its own server, so there is exactly one profile row.
    """

    class AutoOpen(models.TextChoices):
        NAMED = "named", "Open a case when a notice names the tribe"
        ANY = "any", "Open a case for every matching notice"
        NEVER = "never", "Never; send every match to the inbox"

    tribe_name = models.CharField(
        max_length=255,
        default="Your Tribe",
        help_text="Official name, used in letters and to find notices that name the tribe.",
    )
    office_name = models.CharField(
        max_length=255,
        default="Tribal Historic Preservation Office",
        help_text="Department that sends letters, e.g. THPO or Cultural Resources.",
    )
    address = models.TextField(blank=True, help_text="Mailing address for letterhead.")
    phone = models.CharField(max_length=64, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    signatory_name = models.CharField(max_length=255, blank=True)
    signatory_title = models.CharField(
        max_length=255, blank=True, help_text="e.g. Tribal Historic Preservation Officer"
    )
    auto_open_cases = models.CharField(
        max_length=16, choices=AutoOpen.choices, default=AutoOpen.NAMED
    )
    sync_enabled = models.BooleanField(
        default=True, help_text="Pull new NAGPRA notices from the Federal Register every day."
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "office profile"

    def __str__(self) -> str:
        return f"{self.tribe_name} — {self.office_name}"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # pragma: no cover - guarded singleton
        raise RuntimeError("The office profile cannot be deleted.")

    @classmethod
    def load(cls) -> OfficeProfile:
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class WatchTerm(models.Model):
    """A name or place the notice matcher looks for."""

    class Category(models.TextChoices):
        TRIBE_NAME = "tribe", "Tribe name or former name"
        STATE = "state", "State"
        COUNTY = "county", "County"
        PLACE = "place", "Place, site or river"
        EXCLUDE = "exclude", "Exclude (ignore this phrase)"

    NAMED_CATEGORIES = {Category.TRIBE_NAME}
    AREA_CATEGORIES = {Category.STATE, Category.COUNTY, Category.PLACE}

    term = models.CharField(max_length=255)
    category = models.CharField(max_length=16, choices=Category.choices)
    notes = models.CharField(max_length=255, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "term"]
        constraints = [
            models.UniqueConstraint(fields=["term", "category"], name="unique_watch_term")
        ]

    def __str__(self) -> str:
        return f"{self.term} ({self.get_category_display()})"


class AccessProtocol(models.Model):
    """A tribal access protocol, such as "Elders only" or "Cultural committee".

    A record carrying protocols is visible only to people who hold *every*
    protocol on it. Records with no protocols are visible to all signed-in
    staff with the right role. Protocols apply to administrators too.
    """

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="access_protocols"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


def protocols_lacking(user) -> models.QuerySet:
    """Protocols the user does not hold."""
    if not getattr(user, "is_authenticated", False):
        return AccessProtocol.objects.all()
    return AccessProtocol.objects.exclude(members=user)


class ProtectedQuerySet(models.QuerySet):
    """Querysets that can be narrowed to what a user may see.

    ``protocol_paths`` names the M2M relations whose protocols all have to be
    held, e.g. the record's own protocols and the protocols of its case.
    """

    protocol_paths: tuple[str, ...] = ("protocols",)

    def visible_to(self, user):
        lacking = protocols_lacking(user)
        condition = Q()
        for path in self.protocol_paths:
            condition |= Q(**{f"{path}__in": lacking})
        return self.exclude(condition)


class AuditEvent(models.Model):
    """Append-only record of who did what."""

    class Action(models.TextChoices):
        CREATE = "create", "Created"
        UPDATE = "update", "Updated"
        DELETE = "delete", "Deleted"
        VIEW = "view", "Viewed restricted record"
        DOWNLOAD = "download", "Downloaded document"
        LOGIN = "login", "Signed in"
        LOGIN_FAILED = "login_failed", "Failed sign-in"
        LOGOUT = "logout", "Signed out"
        SYNC = "sync", "Synced notices"
        EXPORT = "export", "Exported"

    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    username = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=16, choices=Action.choices)
    object_type = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.username} {self.action} {self.object_repr}"
