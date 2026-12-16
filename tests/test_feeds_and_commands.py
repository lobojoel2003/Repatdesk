import json
from datetime import timedelta

import pytest
from django.core import mail
from django.core.checks import run_checks
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from icalendar import Calendar

from repatdesk.cases.models import Case, Deadline, Meeting
from repatdesk.cases.services import open_case_from_notice
from repatdesk.core.digest import digest_lines, send_digests
from repatdesk.core.management.commands import run_scheduler
from repatdesk.feeds.models import CalendarToken
from repatdesk.notices.models import SyncRun

pytestmark = pytest.mark.django_db


def feed_events(client, user):
    token, _ = CalendarToken.objects.get_or_create(user=user)
    response = client.get(reverse("feeds:ics", args=[token.token]))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/calendar")
    cal = Calendar.from_ical(response.content)
    return [str(e.get("summary")) for e in cal.walk("VEVENT")], response.content.decode()


def test_calendar_feed_lists_dates_and_meetings(client, staff, office, notice_factory):
    case = open_case_from_notice(notice_factory())
    case.summary = "SECRET SUMMARY"
    case.save()
    Meeting.objects.create(
        institution=case.institution,
        case=case,
        title="Consultation",
        starts_at=timezone.now() + timedelta(days=2),
        notes="SECRET NOTES",
    )
    summaries, raw = feed_events(client, staff)
    assert any(case.reference in s and "Repatriation may occur" in s for s in summaries)
    assert any("Consultation" in s for s in summaries)
    assert "SECRET" not in raw


def test_calendar_feed_hides_restricted_details(
    client, coordinator, staff, protocol, office, notice_factory
):
    case = open_case_from_notice(notice_factory())
    case.protocols.add(protocol)
    summaries, _ = feed_events(client, coordinator)
    assert summaries and all("restricted" in s for s in summaries)
    assert all(case.institution.name not in s for s in summaries)
    summaries, _ = feed_events(client, staff)
    assert summaries == []


def test_calendar_token_regenerate_and_unknown(client, staff):
    client.force_login(staff)
    assert client.get(reverse("feeds:settings")).status_code == 200
    old = CalendarToken.objects.get(user=staff).token
    client.post(reverse("feeds:regenerate"))
    assert client.get(reverse("feeds:ics", args=[old])).status_code == 404
    staff.is_active = False
    staff.save()
    new = CalendarToken.objects.get(user=staff).token
    assert client.get(reverse("feeds:ics", args=[new])).status_code == 404


def test_digest_is_minimal(staff, coordinator, protocol, office, notice_factory):
    open_case = open_case_from_notice(notice_factory(number="A"))
    restricted = open_case_from_notice(notice_factory(number="B"))
    restricted.protocols.add(protocol)
    open_case.summary = "SECRET"
    open_case.save()
    lines = digest_lines(coordinator, days=60)
    assert any(open_case.reference in line for line in lines)
    assert any(restricted.reference in line and "restricted case date" in line for line in lines)
    assert not any(restricted.reference in line for line in digest_lines(staff, days=60))
    sent = send_digests(days=60)
    assert sent == 2
    assert all("SECRET" not in m.body for m in mail.outbox)


def test_scheduler_due_logic(settings):
    settings.REPATDESK_SYNC_HOUR = 6
    tz = timezone.get_current_timezone()
    morning = timezone.make_aware(timezone.datetime(2026, 6, 2, 7, 0), tz)
    assert run_scheduler.sync_is_due(morning)  # never synced
    run = SyncRun.objects.create(status="success")
    SyncRun.objects.filter(pk=run.pk).update(started_at=morning - timedelta(hours=2))
    assert not run_scheduler.sync_is_due(morning)  # already ran today
    SyncRun.objects.filter(pk=run.pk).update(started_at=morning - timedelta(hours=20))
    assert run_scheduler.sync_is_due(morning)  # yesterday's run, past sync hour
    early = morning.replace(hour=5)
    SyncRun.objects.filter(pk=run.pk).update(started_at=early - timedelta(hours=20))
    assert not run_scheduler.sync_is_due(early)  # before today's sync hour
    failed = SyncRun.objects.create(status="failed")
    SyncRun.objects.filter(pk=failed.pk).update(started_at=morning - timedelta(minutes=10))
    assert not run_scheduler.sync_is_due(morning)  # backs off after a failure


def test_scheduler_once_runs_sync(monkeypatch, office, capsys):
    calls = []

    def fake_sync(**kwargs):
        calls.append(kwargs)
        return SyncRun.objects.create(status="success")

    monkeypatch.setattr("repatdesk.notices.sync.sync_notices", fake_sync)
    call_command("run_scheduler", "--once")
    assert calls == [{"trigger": "schedule"}]
    office.sync_enabled = False
    office.save()
    SyncRun.objects.all().delete()
    call_command("run_scheduler", "--once")
    assert len(calls) == 1


def test_buildinfo_command(capsys, monkeypatch):
    monkeypatch.setenv("REPATDESK_BUILD_NUMBER", "7")
    call_command("buildinfo", "--json")
    data = json.loads(capsys.readouterr().out)
    assert data["build_number"] == "7" and data["version"]
    call_command("buildinfo")
    assert "build 7" in capsys.readouterr().out


def test_seed_demo_and_recompute(capsys):
    call_command("seed_demo")
    assert Case.objects.count() == 5
    assert SyncRun.objects.filter(trigger="demo").exists()
    call_command("recompute_deadlines", "--all")
    assert Deadline.objects.exists()
    with pytest.raises(Exception, match="already exist"):
        call_command("seed_demo")


def test_sync_command_reports_failure(monkeypatch):
    from django.core.management import CommandError

    def failing(**kwargs):
        return SyncRun.objects.create(status="failed", error="network down")

    monkeypatch.setattr("repatdesk.notices.management.commands.sync_notices.sync_notices", failing)
    with pytest.raises(CommandError, match="network down"):
        call_command("sync_notices", "--days", "3")
    with pytest.raises(CommandError, match="YYYY-MM-DD"):
        call_command("sync_notices", "--since", "yesterday")


def test_encryption_key_check(settings):
    settings.REPATDESK_ENCRYPTION_KEYS = ["not-a-key"]
    ids = {e.id for e in run_checks()}
    assert "repatdesk.E002" in ids
    settings.REPATDESK_ENCRYPTION_KEYS = []
    settings.DEBUG = False
    settings.REPATDESK_TESTING = False
    assert "repatdesk.E001" in {e.id for e in run_checks()}


def test_role_groups_exist():
    from django.contrib.auth.models import Group

    staff = Group.objects.get(name="Staff")
    codes = set(staff.permissions.values_list("codename", flat=True))
    assert {"add_case", "change_notice", "view_lettertemplate"} <= codes
    assert not {"change_officeprofile", "delete_case", "change_lettertemplate"} & codes
    viewers = set(Group.objects.get(name="Viewers").permissions.values_list("codename", flat=True))
    assert all(code.startswith("view_") for code in viewers)
    assert "view_auditevent" not in viewers


def test_add_user_command(monkeypatch):
    from django.contrib.auth.models import User
    from django.core.management import CommandError

    monkeypatch.setenv("REPATDESK_NEW_USER_PASSWORD", "a-long-unique-passphrase-42")
    call_command("add_user", "jordan", "--role", "coordinator", "--email", "j@example.org")
    user = User.objects.get(username="jordan")
    assert user.is_staff and user.groups.filter(name="Coordinators").exists()
    assert user.check_password("a-long-unique-passphrase-42")
    with pytest.raises(CommandError, match="already exists"):
        call_command("add_user", "jordan")
    monkeypatch.setenv("REPATDESK_NEW_USER_PASSWORD", "short")
    with pytest.raises(CommandError):
        call_command("add_user", "casey", "--role", "viewer")


def test_send_digest_and_rematch_commands(capsys, staff, office, notice_factory):
    open_case_from_notice(notice_factory())
    call_command("send_digest", "--days", "60")
    assert "Sent 1 digests" in capsys.readouterr().out
    call_command("rematch_notices")
    assert "Matching re-run" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        (0, "today"),
        (1, "tomorrow"),
        (-1, "1 day overdue"),
        (-4, "4 days overdue"),
        (10, "in 10 days"),
        (120, "in 4 months"),
    ],
)
def test_days_left_filter(offset, expected):
    from repatdesk.core.templatetags.repatdesk_tags import days_left

    assert days_left(timezone.localdate() + timedelta(days=offset)) == expected


def test_misc_template_filters():
    from repatdesk.core.templatetags.repatdesk_tags import days_since, filesize, headline

    assert days_since(timezone.localdate()) == "today"
    assert days_since(timezone.localdate() - timedelta(days=1)) == "yesterday"
    assert days_since(timezone.localdate() - timedelta(days=9)) == "9 days ago"
    assert filesize(512) == "512 B" and filesize(2048) == "2.0 KB"
    assert headline("<b>\u0002x\u0003</b>") == "&lt;b&gt;<mark>x</mark>&lt;/b&gt;"
