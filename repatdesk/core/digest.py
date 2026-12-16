"""Daily email digest of dates.

Email leaves the tribe's server, so a digest carries only case references,
deadline labels, dates and institution names, and restricted cases appear by
reference only.
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.utils import timezone

from repatdesk.cases.models import Case, Deadline
from repatdesk.core.models import OfficeProfile


def digest_lines(user, days: int) -> list[str]:
    today = timezone.localdate()
    restricted = set(
        Case.objects.visible_to(user).filter(protocols__isnull=False).values_list("pk", flat=True)
    )
    qs = (
        Deadline.objects.visible_to(user)
        .on_open_cases()
        .needing_attention(today)
        .filter(due_date__lte=today + timedelta(days=days))
        .select_related("case", "case__institution")
    )
    lines = []
    for d in qs:
        when = "OVERDUE " if d.due_date < today else ""
        if d.case_id in restricted:
            what = "restricted case date"
        else:
            what = f"{d.label} ({d.case.institution.name})"
        lines.append(f"{when}{d.due_date:%a %b %d}  {d.case.reference}  {what}")
    return lines


def send_digests(days: int | None = None) -> int:
    days = days or settings.REPATDESK_DIGEST_DAYS
    office = OfficeProfile.load()
    users = (
        get_user_model()
        .objects.filter(is_active=True)
        .exclude(email="")
        .filter(groups__name__in=["Staff", "Coordinators"])
        .distinct()
    )
    sent = 0
    for user in users:
        lines = digest_lines(user, days)
        if not lines:
            continue
        body = (
            f"Repatdesk dates for the next {days} days ({office.office_name}).\n"
            "Details stay on the office server; sign in to see them.\n\n" + "\n".join(lines)
        )
        send_mail(
            subject=f"Repatdesk: {len(lines)} dates need attention",
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
        sent += 1
    return sent
