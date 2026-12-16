"""Compute the dates on a case from its notices and correspondence.

Rules live in the ``DeadlineRule`` table (seeded with defaults, editable by
coordinators). Each rule is anchored to an event: a notice being published,
the date repatriation may occur, the institution submitting its notice, or
the office sending a request. Recomputing is idempotent: existing deadlines
are updated in place, completed ones are kept, and deadlines whose anchor has
disappeared are removed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from django.db import transaction

from repatdesk.cases.models import Anchor, Case, Correspondence, Deadline, DeadlineRule


@dataclass(frozen=True)
class AnchorEvent:
    anchor: str
    on: date
    source_key: str
    describe: str
    notice_type: str | None = None


def _fmt(value: date) -> str:
    return f"{value:%b} {value.day}, {value.year}"


def anchor_events(case: Case) -> list[AnchorEvent]:
    events: list[AnchorEvent] = []
    for notice in case.notices.all():
        events.append(
            AnchorEvent(
                Anchor.PUBLICATION,
                notice.publication_date,
                f"notice:{notice.document_number}",
                f"Notice {notice.document_number} published {_fmt(notice.publication_date)}",
                notice.notice_type,
            )
        )
        if notice.earliest_transfer_date:
            events.append(
                AnchorEvent(
                    Anchor.TRANSFER,
                    notice.earliest_transfer_date,
                    f"notice:{notice.document_number}",
                    f"Transfer may occur {_fmt(notice.earliest_transfer_date)} "
                    f"({notice.transfer_date_source.lower() or 'notice'})",
                    notice.notice_type,
                )
            )
    if case.notice_submitted_on:
        events.append(
            AnchorEvent(
                Anchor.NOTICE_SUBMITTED,
                case.notice_submitted_on,
                "case:notice_submitted",
                f"Notice submitted to National NAGPRA {_fmt(case.notice_submitted_on)}",
            )
        )
    letters = case.correspondence.filter(
        direction=Correspondence.Direction.OUTGOING,
        status=Correspondence.Status.SENT,
        date__isnull=False,
        kind__in=[
            Correspondence.Kind.REPATRIATION_REQUEST,
            Correspondence.Kind.CONSULTATION_REQUEST,
        ],
    )
    for letter in letters:
        anchor = (
            Anchor.REPATRIATION_REQUEST
            if letter.kind == Correspondence.Kind.REPATRIATION_REQUEST
            else Anchor.CONSULTATION_REQUEST
        )
        events.append(
            AnchorEvent(
                anchor,
                letter.date,
                f"letter:{letter.pk}",
                f"{letter.get_kind_display()} sent {_fmt(letter.date)}",
            )
        )
    return events


def _applies(rule: DeadlineRule, event: AnchorEvent, case: Case) -> bool:
    if rule.anchor != event.anchor:
        return False
    if rule.case_kinds and case.kind not in rule.case_kinds:
        return False
    if rule.notice_types:
        return event.notice_type is not None and event.notice_type in rule.notice_types
    return True


def _basis(rule: DeadlineRule, event: AnchorEvent) -> str:
    if rule.offset_days == 0:
        return event.describe
    sign = "+" if rule.offset_days > 0 else "−"
    return f"{event.describe} {sign} {abs(rule.offset_days)} days"


@transaction.atomic
def recompute_case_deadlines(case: Case) -> list[Deadline]:
    rules = list(DeadlineRule.objects.filter(active=True))
    wanted: dict[tuple[int, str], dict] = {}
    for event in anchor_events(case):
        for rule in rules:
            if _applies(rule, event, case):
                wanted[(rule.pk, event.source_key)] = {
                    "label": rule.label,
                    "due_date": event.on + timedelta(days=rule.offset_days),
                    "kind": rule.kind,
                    "citation": rule.citation,
                    "basis": _basis(rule, event)[:255],
                    "is_milestone": rule.is_milestone,
                }

    existing = {
        (d.rule_id, d.source_key): d
        for d in Deadline.objects.select_for_update().filter(case=case, is_computed=True)
    }
    kept: list[Deadline] = []
    for key, values in wanted.items():
        deadline = existing.pop(key, None)
        if deadline is None:
            deadline = Deadline(
                case=case, rule_id=key[0], source_key=key[1], is_computed=True, **values
            )
            deadline.save()
        else:
            changed = [f for f, v in values.items() if getattr(deadline, f) != v]
            if changed:
                for field in changed:
                    setattr(deadline, field, values[field])
                deadline.save(update_fields=changed)
        kept.append(deadline)

    for stale in existing.values():
        if stale.completed_at is None:
            stale.delete()
    return kept
