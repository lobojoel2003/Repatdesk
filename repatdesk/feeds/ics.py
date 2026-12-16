"""Build iCalendar feeds of deadlines and meetings.

What leaves the server is deliberately minimal: case reference, deadline
label, institution name and meeting time. Restricted cases show only their
reference. Notes, summaries, agendas and attendees are never included.
"""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone
from icalendar import Calendar, Event

from repatdesk.buildinfo import get_build_info
from repatdesk.cases.models import Case, Deadline, Meeting

PAST_DAYS = 60


def build_calendar(user, base_url: str, office_name: str) -> bytes:
    cal = Calendar()
    cal.add("prodid", f"-//Repatdesk//{get_build_info().version}//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("x-wr-calname", f"Repatdesk — {office_name}")
    cal.add("x-published-ttl", "PT1H")

    since = timezone.localdate() - timedelta(days=PAST_DAYS)
    restricted_ids = set(
        Case.objects.visible_to(user).filter(protocols__isnull=False).values_list("pk", flat=True)
    )
    now = timezone.now()

    deadlines = (
        Deadline.objects.visible_to(user)
        .on_open_cases()
        .filter(due_date__gte=since)
        .select_related("case", "case__institution")
    )
    for deadline in deadlines:
        case = deadline.case
        event = Event()
        event.add("uid", f"deadline-{deadline.pk}@repatdesk")
        event.add("dtstamp", now)
        event.add("dtstart", deadline.due_date)
        event.add("dtend", deadline.due_date + timedelta(days=1))
        prefix = "✓ " if deadline.is_done else ""
        if case.pk in restricted_ids:
            event.add("summary", f"{prefix}{case.reference}: restricted case date")
        else:
            event.add(
                "summary", f"{prefix}{case.reference} · {deadline.label} · {case.institution.name}"
            )
        event.add("url", f"{base_url}{case.get_absolute_url()}")
        event.add("description", f"Open in Repatdesk: {base_url}{case.get_absolute_url()}")
        event.add("transp", "TRANSPARENT")
        event.add("categories", [deadline.get_kind_display()])
        cal.add_component(event)

    meetings = (
        Meeting.objects.visible_to(user)
        .filter(starts_at__date__gte=since)
        .select_related("case", "institution")
    )
    for meeting in meetings:
        restricted = meeting.protocols.exists() or (meeting.case_id in restricted_ids)
        event = Event()
        event.add("uid", f"meeting-{meeting.pk}@repatdesk")
        event.add("dtstamp", now)
        event.add("dtstart", meeting.starts_at)
        event.add("dtend", meeting.ends_at or meeting.starts_at + timedelta(hours=1))
        if restricted:
            label = meeting.case.reference if meeting.case_id else "Restricted"
            event.add("summary", f"{label}: restricted meeting")
        else:
            event.add("summary", f"{meeting.title} · {meeting.institution.name}")
            if meeting.location:
                event.add("location", meeting.location)
        event.add("url", f"{base_url}{meeting.get_absolute_url()}")
        cal.add_component(event)

    return cal.to_ical()
