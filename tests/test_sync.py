from datetime import date, timedelta

import pytest
import responses
from django.utils import timezone

from repatdesk.cases.models import Case, Institution
from repatdesk.core.models import AuditEvent, OfficeProfile, WatchTerm
from repatdesk.notices.federal_register import FederalRegisterClient
from repatdesk.notices.models import MatchLevel, Notice, NoticeType, SyncRun
from repatdesk.notices.sync import default_since, rematch_all, sync_notices
from tests.conftest import load_fixture

API = "https://fr.test/api/v1/documents.json"
TEXT = "https://fr.test/documents/full_text/text/2026/03/06/"


def mock_api():
    responses.get(API, json=load_fixture("fr_search_page1.json"))
    responses.get(API, json=load_fixture("fr_search_page2.json"))
    responses.get(TEXT + "2026-04001.txt", body=load_fixture("fr_text_2026-04001.html"))
    responses.get(TEXT + "2026-04002.txt", body="<pre>Sacred objects from Bear Creek.</pre>")


def client():
    return FederalRegisterClient(base_url="https://fr.test/api/v1", backoff=0)


@pytest.fixture(autouse=True)
def _office(office):
    return office


@responses.activate
def test_sync_creates_notices_matches_and_opens_cases(watch_terms):
    mock_api()
    run = sync_notices(since=date(2026, 3, 1), client=client())

    assert run.status == SyncRun.Status.SUCCESS
    assert run.fetched == 4
    assert run.created == 3  # the advisory board meeting is not a NAGPRA notice
    assert not Notice.objects.filter(document_number="2026-04100").exists()

    remains = Notice.objects.get(document_number="2026-04001")
    assert remains.notice_type == NoticeType.INVENTORY_COMPLETION
    assert remains.institution_name == "University of Example"
    assert remains.institution_state == "KS"
    assert remains.earliest_transfer_date == date(2026, 4, 6)
    assert remains.transfer_date_source == "Stated in the notice"
    assert "shell beads & points" in remains.full_text
    assert remains.match_level == MatchLevel.NAMED
    assert {d["term"] for d in remains.match_details} == {
        "Example Tribal Nation",
        "Lone Pine County",
    }

    # Default policy opens a case for notices that name the tribe, with dates computed.
    assert run.matched == 1 and run.cases_opened == 1
    case = remains.case
    assert case is not None and case.kind == Case.Kind.HUMAN_REMAINS
    assert case.priority == Case.Priority.HIGH
    assert case.institution.name == "University of Example"
    labels = set(case.deadlines.values_list("label", flat=True))
    assert "Repatriation may occur on or after this date" in labels
    assert case.deadlines.get(rule__key="transfer-may-occur").due_date == date(2026, 4, 6)

    items = Notice.objects.get(document_number="2026-04002")
    assert items.match_level == MatchLevel.NONE and items.case is None

    disposition = Notice.objects.get(document_number="2026-04101")
    assert disposition.notice_type == NoticeType.INTENDED_DISPOSITION
    assert disposition.earliest_transfer_date == date(2026, 4, 8)  # computed: +30 days
    assert AuditEvent.objects.filter(action="sync").exists()


@responses.activate
def test_sync_is_idempotent(watch_terms):
    mock_api()
    sync_notices(since=date(2026, 3, 1), client=client())
    mock_api()
    run = sync_notices(since=date(2026, 3, 1), client=client())
    assert run.created == 0 and run.updated == 3
    assert Notice.objects.count() == 3
    assert Case.objects.count() == 1
    assert Institution.objects.count() == 1


@responses.activate
@pytest.mark.parametrize(
    ("policy", "expected_cases"),
    [
        (OfficeProfile.AutoOpen.NEVER, 0),
        (OfficeProfile.AutoOpen.ANY, 1),
        (OfficeProfile.AutoOpen.NAMED, 1),
    ],
)
def test_auto_open_policy(watch_terms, office, policy, expected_cases):
    office.auto_open_cases = policy
    office.save()
    mock_api()
    sync_notices(since=date(2026, 3, 1), client=client())
    assert Case.objects.count() == expected_cases


@responses.activate
def test_auto_open_any_includes_area_matches(office):
    WatchTerm.objects.create(term="Bear Creek", category="place")
    office.auto_open_cases = OfficeProfile.AutoOpen.ANY
    office.save()
    mock_api()
    run = sync_notices(since=date(2026, 3, 1), client=client())
    assert run.cases_opened == 1
    assert Notice.objects.get(document_number="2026-04002").case.kind == Case.Kind.CULTURAL_ITEMS


@responses.activate
def test_failed_sync_is_recorded(watch_terms):
    responses.get(API, status=500)
    c = FederalRegisterClient(base_url="https://fr.test/api/v1", backoff=0, retries=1)
    run = sync_notices(since=date(2026, 3, 1), client=c)
    assert run.status == SyncRun.Status.FAILED
    assert "500" in run.error
    assert run.finished_at is not None


@responses.activate
def test_full_text_failure_keeps_notice(watch_terms):
    responses.get(API, json=load_fixture("fr_search_page1.json") | {"total_pages": 1})
    responses.get(TEXT + "2026-04001.txt", status=404)
    responses.get(TEXT + "2026-04002.txt", status=404)
    c = FederalRegisterClient(base_url="https://fr.test/api/v1", backoff=0, retries=1)
    run = sync_notices(since=date(2026, 3, 1), client=c)
    assert run.status == SyncRun.Status.SUCCESS
    assert Notice.objects.get(document_number="2026-04001").full_text == ""


def test_default_since(notice_factory, settings):
    today = timezone.localdate()
    assert default_since() == today - timedelta(days=settings.REPATDESK_FR_INITIAL_LOOKBACK_DAYS)
    notice_factory(number="DEMO-1", published=today)
    assert default_since() == today - timedelta(days=settings.REPATDESK_FR_INITIAL_LOOKBACK_DAYS)
    notice_factory(number="2026-1", published=today - timedelta(days=10))
    assert default_since() == today - timedelta(days=13)


def test_rematch_all_after_terms_change(notice_factory):
    notice = notice_factory(full_text="the Example Tribal Nation")
    assert notice.match_level == "none"
    WatchTerm.objects.create(term="Example Tribal Nation", category="tribe")
    assert rematch_all() == 1
    notice.refresh_from_db()
    assert notice.match_level == "named"
    assert Notice.objects.inbox().count() == 1
