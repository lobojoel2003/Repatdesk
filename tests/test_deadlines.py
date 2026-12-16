from datetime import date, timedelta

import pytest
from django.utils import timezone

from repatdesk.cases.deadlines import recompute_case_deadlines
from repatdesk.cases.models import Case, Correspondence, Deadline, DeadlineRule
from repatdesk.cases.services import link_notice, open_case_from_notice

pytestmark = pytest.mark.django_db


def keys(case):
    return set(case.deadlines.values_list("rule__key", flat=True))


def test_inventory_completion_gets_review_target_and_transfer(notice_factory):
    published = date(2026, 3, 6)
    notice = notice_factory(published=published, dates_text="may occur on or after April 6, 2026")
    case = open_case_from_notice(notice)
    assert keys(case) == {"review-notice", "request-target", "transfer-may-occur"}
    by_key = {d.rule.key: d for d in case.deadlines.all()}
    assert by_key["review-notice"].due_date == published + timedelta(days=10)
    assert by_key["request-target"].due_date == date(2026, 3, 30)
    transfer = by_key["transfer-may-occur"]
    assert transfer.due_date == date(2026, 4, 6)
    assert transfer.kind == "regulatory" and transfer.is_milestone
    assert "43 CFR" in transfer.citation
    assert "April" not in transfer.basis and "Apr 6, 2026" in transfer.basis


def test_disposition_uses_its_own_rule(notice_factory):
    notice = notice_factory(
        title="Notice of Intended Disposition: U.S. Department of Agriculture, Forest Service, "
        "Example NF, Ridgeview, ID"
    )
    case = open_case_from_notice(notice)
    assert case.kind == Case.Kind.DISPOSITION
    assert "disposition-may-occur" in keys(case)
    assert "transfer-may-occur" not in keys(case)


def test_other_notices_only_get_review(notice_factory):
    notice = notice_factory(
        title="Native American Graves Protection and Repatriation Act "
        "Review Committee: Notice of Public Meeting"
    )
    case = open_case_from_notice(notice)
    assert keys(case) == {"review-notice"}


def test_repatriation_request_for_cultural_items_adds_90_day_response(case, letter_factory):
    case.kind = Case.Kind.CULTURAL_ITEMS
    case.save()
    letter = letter_factory(case, days_ago=0)
    response = case.deadlines.get(rule__key="response-cultural-items")
    assert response.due_date == letter.date + timedelta(days=90)
    assert response.source_key == f"letter:{letter.pk}"
    assert "request-follow-up" in keys(case)


def test_90_day_rule_does_not_apply_to_ancestors(case, letter_factory):
    letter_factory(case)
    assert "response-cultural-items" not in keys(case)
    assert "request-follow-up" in keys(case)


def test_drafts_and_incoming_letters_do_not_start_clocks(case, letter_factory):
    letter_factory(case, status="draft")
    letter_factory(case, direction="in", status="received")
    assert keys(case) == set()


def test_consultation_request_follow_up(case, letter_factory):
    letter_factory(case, kind=Correspondence.Kind.CONSULTATION_REQUEST, days_ago=5)
    deadline = case.deadlines.get(rule__key="consultation-follow-up")
    assert deadline.due_date == timezone.localdate() + timedelta(days=25)


def test_notice_submitted_adds_nps_review(case):
    case.notice_submitted_on = date(2026, 5, 1)
    case.save()
    assert case.deadlines.get(rule__key="nps-review").due_date == date(2026, 5, 22)


def test_moving_a_letter_recomputes_both_cases(case, institution, letter_factory):
    other = Case.objects.create(title="Other", institution=institution)
    letter = letter_factory(case)
    assert "request-follow-up" in keys(case)
    letter.case = other
    letter.save()
    assert "request-follow-up" not in keys(case)
    assert "request-follow-up" in keys(other)


def test_deleting_a_letter_removes_its_open_dates_but_keeps_completed(case, letter_factory):
    letter = letter_factory(case)
    done = case.deadlines.get(rule__key="request-follow-up")
    done.completed_at = timezone.now()
    done.save()
    letter.delete()
    assert list(case.deadlines.values_list("rule__key", flat=True)) == ["request-follow-up"]


def test_recompute_is_idempotent_and_keeps_completion(notice_factory):
    case = open_case_from_notice(notice_factory())
    first = {d.pk for d in case.deadlines.all()}
    d = case.deadlines.first()
    d.completed_at = timezone.now()
    d.save()
    recompute_case_deadlines(case)
    recompute_case_deadlines(case)
    assert {d.pk for d in case.deadlines.all()} == first
    assert case.deadlines.filter(completed_at__isnull=False).count() == 1


def test_linking_a_correction_adds_its_dates(notice_factory):
    case = open_case_from_notice(notice_factory(number="A"))
    correction = notice_factory(
        number="B",
        title="Notice of Inventory Completion Amendment: Lakeside State University, Lakeside, MT",
    )
    link_notice(correction, case)
    assert case.deadlines.filter(rule__key="transfer-may-occur").count() == 2


def test_editing_a_rule_recomputes_open_cases(notice_factory):
    case = open_case_from_notice(notice_factory(published=date(2026, 3, 6)))
    rule = DeadlineRule.objects.get(key="review-notice")
    rule.offset_days = 3
    rule.save()
    assert case.deadlines.get(rule=rule).due_date == date(2026, 3, 9)
    rule.active = False
    rule.save()
    assert not case.deadlines.filter(rule=rule).exists()


def test_overdue_excludes_milestones_and_done(case):
    today = timezone.localdate()
    Deadline.objects.create(case=case, label="task", due_date=today - timedelta(days=1))
    Deadline.objects.create(
        case=case, label="milestone", due_date=today - timedelta(days=1), is_milestone=True
    )
    Deadline.objects.create(
        case=case, label="done", due_date=today - timedelta(days=1), completed_at=timezone.now()
    )
    assert [d.label for d in Deadline.objects.overdue()] == ["task"]
    assert [d.label for d in Deadline.objects.needing_attention()] == ["task"]
    urgencies = {d.label: d.urgency for d in Deadline.objects.all()}
    assert urgencies == {"task": "overdue", "milestone": "passed", "done": "done"}


def test_urgency_bands(case):
    today = timezone.localdate()
    soon = Deadline(case=case, label="x", due_date=today + timedelta(days=3))
    upcoming = Deadline(case=case, label="x", due_date=today + timedelta(days=20))
    later = Deadline(case=case, label="x", due_date=today + timedelta(days=90))
    assert (soon.urgency, upcoming.urgency, later.urgency) == ("soon", "upcoming", "later")


def test_case_references_are_sequential_per_year(institution):
    a = Case.objects.create(title="a", institution=institution, opened_on=date(2026, 1, 2))
    b = Case.objects.create(title="b", institution=institution, opened_on=date(2026, 5, 2))
    c = Case.objects.create(title="c", institution=institution, opened_on=date(2027, 1, 2))
    assert (a.reference, b.reference, c.reference) == (
        "RD-2026-0001",
        "RD-2026-0002",
        "RD-2027-0001",
    )
