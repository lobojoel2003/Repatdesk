from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from repatdesk.cases.models import Case, Contact, Deadline, Institution, Meeting
from repatdesk.cases.services import open_case_from_notice
from repatdesk.core.models import AuditEvent, WatchTerm
from repatdesk.notices.models import Notice

pytestmark = pytest.mark.django_db


def test_login_required_everywhere(client):
    for name in (
        "core:dashboard",
        "notices:list",
        "cases:case_list",
        "cases:deadline_list",
        "cases:institution_list",
        "letters:compose",
        "feeds:settings",
        "core:search",
    ):
        response = client.get(reverse(name))
        assert response.status_code == 302 and "/login/" in response["Location"], name


def test_login_and_logout_are_audited(client, staff):
    client.post(reverse("login"), {"username": "staffer", "password": "wrong"})
    assert (
        client.post(
            reverse("login"), {"username": "staffer", "password": "pw-for-tests-123"}
        ).status_code
        == 302
    )
    client.post(reverse("logout"))
    actions = list(AuditEvent.objects.order_by("created_at").values_list("action", flat=True))
    assert actions == ["login_failed", "login", "logout"]


def test_healthz_reports_version(client, monkeypatch):
    monkeypatch.setenv("REPATDESK_BUILD_NUMBER", "42")
    monkeypatch.setenv("REPATDESK_GIT_SHA", "abcdef1234567")
    data = client.get(reverse("healthz")).json()
    assert data["status"] == "ok" and data["database"] == "ok"
    assert data["version"] and data["build_number"] == "42" and data["commit"] == "abcdef1234567"


def test_security_headers(client, staff):
    client.force_login(staff)
    response = client.get(reverse("core:dashboard"))
    assert "default-src 'self'" in response["Content-Security-Policy"]
    assert "'unsafe-inline'" not in response["Content-Security-Policy"]
    assert response["X-Frame-Options"] == "DENY"
    assert response["Cache-Control"] == "no-store, private"
    assert "camera=()" in response["Permissions-Policy"]


def test_no_inline_styles_or_scripts_in_pages(client, coordinator, office, notice_factory):
    """The CSP forbids inline styles and scripts, so pages must not use them."""
    case = open_case_from_notice(notice_factory())
    client.force_login(coordinator)
    for url in (
        reverse("core:dashboard"),
        case.get_absolute_url(),
        reverse("notices:list"),
        reverse("letters:compose") + f"?case={case.reference}",
    ):
        html = client.get(url).content.decode()
        assert ' style="' not in html, url
        assert "<script>" not in html, url


def test_dashboard_shows_overdue_and_inbox(client, staff, office, watch_terms, notice_factory):
    notice_factory(number="N1", full_text="the Example Tribal Nation")
    case = Case.objects.create(title="c", institution=Institution.objects.create(name="M"))
    Deadline.objects.create(
        case=case, label="Send the letter", due_date=timezone.localdate() - timedelta(days=2)
    )
    client.force_login(staff)
    response = client.get(reverse("core:dashboard"))
    assert response.context["stats"]["overdue"] == 1
    assert response.context["stats"]["inbox"] == 1
    assert b"Send the letter" in response.content
    assert response.context["nav_overdue_count"] == 1


def test_roles(client, viewer, staff, coordinator):
    client.force_login(viewer)
    assert client.get(reverse("cases:case_list")).status_code == 200
    assert client.get(reverse("cases:case_create")).status_code == 403
    assert client.get(reverse("core:settings")).status_code == 403
    client.force_login(staff)
    assert client.get(reverse("cases:case_create")).status_code == 200
    assert client.get(reverse("core:settings")).status_code == 403
    assert client.get(reverse("core:audit")).status_code == 403
    client.force_login(coordinator)
    assert client.get(reverse("core:settings")).status_code == 200
    assert client.get(reverse("core:audit")).status_code == 200


def test_notice_triage_flow(client, staff, office, watch_terms, notice_factory):
    notice = notice_factory(full_text="Example Tribal Nation")
    client.force_login(staff)
    detail = client.get(notice.get_absolute_url())
    assert detail.status_code == 200
    assert b"<mark>Example Tribal Nation</mark>" in detail.content

    client.post(reverse("notices:dismiss", args=[notice.document_number]), {"note": "not ours"})
    notice.refresh_from_db()
    assert notice.triage_status == "dismissed" and notice.triage_note == "not ours"
    client.post(reverse("notices:reopen", args=[notice.document_number]))
    notice.refresh_from_db()
    assert notice.triage_status == "new"

    response = client.post(reverse("notices:open_case", args=[notice.document_number]))
    notice.refresh_from_db()
    assert response.status_code == 302 and notice.case is not None
    assert response["Location"] == notice.case.get_absolute_url()
    assert notice.case.deadlines.exists()


def test_link_notice_to_existing_case(client, staff, case, notice_factory):
    notice = notice_factory()
    client.force_login(staff)
    client.post(
        reverse("notices:link_case", args=[notice.document_number]), {"case": case.reference}
    )
    notice.refresh_from_db()
    assert notice.case == case and notice.triage_status == Notice.Triage.LINKED


def test_viewer_cannot_triage(client, viewer, notice_factory):
    notice = notice_factory()
    client.force_login(viewer)
    assert (
        client.post(reverse("notices:open_case", args=[notice.document_number])).status_code == 403
    )
    assert client.post(reverse("notices:dismiss", args=[notice.document_number])).status_code == 403


def test_notice_search_uses_full_text(client, staff, notice_factory):
    notice_factory(number="A", full_text="shell beads and a stone pipe")
    notice_factory(number="B", full_text="ceramic vessels")
    client.force_login(staff)
    response = client.get(reverse("notices:list"), {"view": "all", "q": "beads"})
    assert [n.document_number for n in response.context["page_obj"]] == ["A"]
    response = client.get(reverse("notices:list"), {"view": "all", "q": "B"})
    assert "B" in [n.document_number for n in response.context["page_obj"]]


def test_global_search(client, staff, case, notice_factory):
    notice_factory(number="X1", full_text="Lone Pine reservoir")
    client.force_login(staff)
    response = client.get(reverse("core:search"), {"q": "reservoir"})
    assert [n.document_number for n in response.context["results"]["notices"]] == ["X1"]
    response = client.get(reverse("core:search"), {"q": case.reference})
    assert response.status_code == 302 and response["Location"] == case.get_absolute_url()


def test_case_create_and_edit(client, staff, institution):
    client.force_login(staff)
    response = client.post(
        reverse("cases:case_create"),
        {
            "title": "Consultation on collections",
            "institution": institution.pk,
            "kind": "consultation",
            "status": "new",
            "priority": "normal",
            "opened_on": timezone.localdate().isoformat(),
        },
    )
    case = Case.objects.get()
    assert response["Location"] == case.get_absolute_url()
    assert case.created_by == staff
    response = client.post(
        reverse("cases:case_update", args=[case.reference]),
        {
            "title": "Consultation on collections",
            "institution": institution.pk,
            "kind": "consultation",
            "status": "repatriated",
            "priority": "normal",
            "opened_on": timezone.localdate().isoformat(),
        },
    )
    case.refresh_from_db()
    assert case.status == "repatriated" and case.closed_on == timezone.localdate()


def test_case_cannot_close_before_opening(client, staff, institution):
    client.force_login(staff)
    response = client.post(
        reverse("cases:case_create"),
        {
            "title": "x",
            "institution": institution.pk,
            "kind": "other",
            "status": "closed",
            "priority": "normal",
            "opened_on": "2026-05-01",
            "closed_on": "2026-04-01",
        },
    )
    assert response.status_code == 200 and "closed_on" in response.context["form"].errors


def test_custom_deadline_add_toggle_delete(client, coordinator, case):
    client.force_login(coordinator)
    client.post(
        reverse("cases:deadline_add", args=[case.reference]),
        {"label": "Council vote", "due_date": "2030-01-10"},
    )
    deadline = case.deadlines.get()
    assert deadline.kind == "custom" and not deadline.is_computed
    client.post(reverse("cases:deadline_toggle", args=[deadline.pk]))
    deadline.refresh_from_db()
    assert deadline.completed_by == coordinator
    client.post(
        reverse("cases:deadline_toggle", args=[deadline.pk]), {"next": "https://evil.example/"}
    )
    deadline.refresh_from_db()
    assert deadline.completed_at is None
    client.post(reverse("cases:deadline_delete", args=[deadline.pk]))
    assert not case.deadlines.exists()


def test_open_redirect_is_blocked(client, coordinator, case):
    deadline = Deadline.objects.create(case=case, label="x", due_date="2030-01-01")
    client.force_login(coordinator)
    response = client.post(
        reverse("cases:deadline_toggle", args=[deadline.pk]), {"next": "https://evil.example/"}
    )
    assert response["Location"] == case.get_absolute_url()


def test_computed_deadlines_cannot_be_deleted(client, coordinator, notice_factory):
    case = open_case_from_notice(notice_factory())
    deadline = case.deadlines.first()
    client.force_login(coordinator)
    client.post(reverse("cases:deadline_delete", args=[deadline.pk]))
    assert Deadline.objects.filter(pk=deadline.pk).exists()


def test_meeting_with_attendees_and_decision(client, staff, case):
    client.force_login(staff)
    response = client.post(
        reverse("cases:meeting_create") + f"?case={case.reference}",
        {
            "title": "Consultation",
            "institution": case.institution_id,
            "case": case.pk,
            "kind": "consultation",
            "starts_at": "2026-06-01T10:00",
            "attendees-TOTAL_FORMS": "2",
            "attendees-INITIAL_FORMS": "0",
            "attendees-MIN_NUM_FORMS": "0",
            "attendees-MAX_NUM_FORMS": "1000",
            "attendees-0-name": "Elder A",
            "attendees-0-affiliation": "Tribe",
            "attendees-0-present": "on",
            "attendees-1-name": "",
        },
    )
    meeting = Meeting.objects.get()
    assert response["Location"] == meeting.get_absolute_url()
    assert [a.name for a in meeting.attendees.all()] == ["Elder A"]

    response = client.post(
        reverse("cases:decision_create") + f"?meeting={meeting.pk}",
        {
            "summary": "No sampling",
            "institution": case.institution_id,
            "case": case.pk,
            "meeting": meeting.pk,
            "decided_on": "2026-06-01",
            "outcome": "agreed",
        },
    )
    assert response.status_code == 302
    institution_page = client.get(case.institution.get_absolute_url())
    assert institution_page.context["counts"] == {"letters": 0, "meetings": 1, "decisions": 1}
    assert institution_page.context["people"][0]["name"] == "Elder A"


def test_meeting_end_before_start(client, staff, case):
    client.force_login(staff)
    response = client.post(
        reverse("cases:meeting_create"),
        {
            "title": "x",
            "institution": case.institution_id,
            "kind": "consultation",
            "starts_at": "2026-06-01T10:00",
            "ends_at": "2026-06-01T09:00",
            "attendees-TOTAL_FORMS": "0",
            "attendees-INITIAL_FORMS": "0",
            "attendees-MIN_NUM_FORMS": "0",
            "attendees-MAX_NUM_FORMS": "1000",
        },
    )
    assert response.status_code == 200 and "ends_at" in response.context["form"].errors


def test_correspondence_must_match_institution(client, staff, case):
    other = Institution.objects.create(name="Elsewhere Museum")
    client.force_login(staff)
    response = client.post(
        reverse("cases:correspondence_create"),
        {
            "institution": other.pk,
            "case": case.pk,
            "direction": "out",
            "kind": "other",
            "status": "draft",
            "method": "email",
            "subject": "x",
        },
    )
    assert "case" in response.context["form"].errors


def test_institution_and_contacts(client, staff):
    client.force_login(staff)
    client.post(
        reverse("cases:institution_create"),
        {
            "name": "Hartwell Museum",
            "kind": "museum",
            "state": "co",
            "aliases_text": "Hartwell Museum of Natural History\n",
        },
    )
    institution = Institution.objects.get()
    assert institution.state == "CO"
    assert Institution.objects.find("hartwell museum of natural history") == institution
    duplicate = client.post(
        reverse("cases:institution_create"), {"name": "The Hartwell Museum", "kind": "museum"}
    )
    assert "name" in duplicate.context["form"].errors
    client.post(
        reverse("cases:contact_create", args=[institution.pk]),
        {"name": "Taylor Lee", "is_primary": "on", "active": "on"},
    )
    assert Contact.objects.get().institution == institution


def test_watch_terms_trigger_rematch(client, coordinator, staff, notice_factory):
    notice = notice_factory(full_text="the Example Tribal Nation")
    client.force_login(staff)
    assert client.get(reverse("core:watch_terms")).status_code == 200
    client.post(reverse("core:watch_terms"), {"term": "Example Tribal Nation", "category": "tribe"})
    assert not WatchTerm.objects.exists()
    client.force_login(coordinator)
    client.post(reverse("core:watch_terms"), {"term": "Example Tribal Nation", "category": "tribe"})
    notice.refresh_from_db()
    assert notice.match_level == "named"
    short = client.post(reverse("core:watch_terms"), {"term": "ab", "category": "tribe"})
    assert "term" in short.context["form"].errors
    client.post(reverse("core:watch_term_delete", args=[WatchTerm.objects.get().pk]))
    notice.refresh_from_db()
    assert notice.match_level == "none"


def test_office_settings_and_protocols(client, coordinator, staff):
    client.force_login(coordinator)
    response = client.post(
        reverse("core:settings"),
        {
            "tribe_name": "Example Tribal Nation",
            "office_name": "THPO",
            "auto_open_cases": "never",
            "sync_enabled": "on",
        },
    )
    assert response.status_code == 302
    response = client.post(
        reverse("core:protocols"),
        {
            "name": "Elders",
            "description": "",
            "members": [staff.pk],
        },
    )
    assert response.status_code == 302
    assert list(staff.access_protocols.values_list("name", flat=True)) == ["Elders"]


def test_audit_log_lists_changes(client, coordinator, case):
    client.force_login(coordinator)
    response = client.get(reverse("core:audit"), {"action": "create"})
    assert any(e.object_repr == str(case) for e in response.context["page_obj"])


def test_sync_page_and_manual_sync_permission(client, viewer, staff, monkeypatch):
    from repatdesk.notices.models import SyncRun

    calls = []

    def fake_sync(**kwargs):
        calls.append(kwargs)
        return SyncRun.objects.create(status="success", trigger="manual")

    monkeypatch.setattr("repatdesk.notices.views.sync_notices", fake_sync)
    client.force_login(viewer)
    assert client.get(reverse("notices:sync")).status_code == 200
    client.post(reverse("notices:sync"))
    assert calls == []
    client.force_login(staff)
    client.post(reverse("notices:sync"))
    assert calls and calls[0]["trigger"] == "manual"
