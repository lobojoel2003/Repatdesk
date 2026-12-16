"""Audit logging, sign-in tracking and default role groups."""

from __future__ import annotations

from django.apps import apps
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import post_delete, post_migrate, post_save
from django.dispatch import receiver

from repatdesk.core import audit
from repatdesk.core.models import AuditEvent

AUDITED_MODELS = [
    "core.OfficeProfile",
    "core.WatchTerm",
    "core.AccessProtocol",
    "cases.Institution",
    "cases.Contact",
    "cases.Case",
    "cases.Deadline",
    "cases.DeadlineRule",
    "cases.Correspondence",
    "cases.Meeting",
    "cases.Attendee",
    "cases.Decision",
    "cases.Document",
    "letters.LetterTemplate",
]


def _on_save(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    action = AuditEvent.Action.CREATE if created else AuditEvent.Action.UPDATE
    fields = kwargs.get("update_fields")
    details = {"fields": sorted(fields)} if fields else {}
    audit.record(action, instance, details=details)


def _on_delete(sender, instance, **kwargs):
    audit.record(AuditEvent.Action.DELETE, instance)


def connect_audit_signals() -> None:
    for label in AUDITED_MODELS:
        model = apps.get_model(label)
        post_save.connect(_on_save, sender=model, dispatch_uid=f"audit-save-{label}")
        post_delete.connect(_on_delete, sender=model, dispatch_uid=f"audit-delete-{label}")


@receiver(user_logged_in)
def _logged_in(sender, request, user, **kwargs):
    audit.record(
        AuditEvent.Action.LOGIN,
        user=user,
        ip_address=audit.client_ip(request),
        object_repr=user.get_username(),
    )


@receiver(user_logged_out)
def _logged_out(sender, request, user, **kwargs):
    if user is not None:
        audit.record(
            AuditEvent.Action.LOGOUT,
            user=user,
            ip_address=audit.client_ip(request),
            object_repr=user.get_username(),
        )


@receiver(user_login_failed)
def _login_failed(sender, credentials, request=None, **kwargs):
    audit.record(
        AuditEvent.Action.LOGIN_FAILED,
        ip_address=audit.client_ip(request) if request else None,
        object_repr=str(credentials.get("username", ""))[:150],
    )


ROLE_PERMISSIONS = {
    "Viewers": {"view"},
    "Staff": {"view", "add", "change"},
    "Coordinators": {"view", "add", "change", "delete"},
}
STAFF_MODELS = {
    "cases": {
        "institution",
        "contact",
        "case",
        "deadline",
        "correspondence",
        "meeting",
        "attendee",
        "decision",
        "document",
    },
    "notices": {"notice", "syncrun"},
    "letters": {"lettertemplate"},
    "core": {"watchterm"},
}
COORDINATOR_ONLY = {
    "core": {"officeprofile", "accessprotocol", "auditevent", "watchterm"},
    "cases": {"deadlinerule"},
    "letters": {"lettertemplate"},
}


@receiver(post_migrate)
def ensure_role_groups(sender, **kwargs):
    """Create the Viewers, Staff and Coordinators groups with sensible permissions."""
    if getattr(sender, "label", None) != "letters":
        return
    from django.contrib.auth.models import Group, Permission

    for group_name, actions in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        perms = []
        for app_label, models in STAFF_MODELS.items():
            for model in models:
                for action in actions:
                    if (
                        group_name != "Coordinators"
                        and action != "view"
                        and (model in COORDINATOR_ONLY.get(app_label, set()))
                    ):
                        continue
                    perms.append((app_label, f"{action}_{model}"))
        if group_name == "Coordinators":
            for app_label, models in COORDINATOR_ONLY.items():
                for model in models:
                    for action in ("view", "add", "change", "delete"):
                        perms.append((app_label, f"{action}_{model}"))
        objects = []
        for app_label, codename in perms:
            perm = Permission.objects.filter(
                content_type__app_label=app_label, codename=codename
            ).first()
            if perm:
                objects.append(perm)
        group.permissions.add(*objects)
