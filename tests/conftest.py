from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from django.contrib.auth.models import Group, User
from django.utils import timezone

from repatdesk.cases.models import Case, Correspondence, Institution
from repatdesk.core.models import AccessProtocol, OfficeProfile, WatchTerm
from repatdesk.notices import parsing
from repatdesk.notices.models import Notice
from repatdesk.notices.sync import apply_dates, apply_match

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str):
    text = (FIXTURES / name).read_text()
    return json.loads(text) if name.endswith(".json") else text


def make_user(username: str, group: str | None = None, **extra) -> User:
    user = User.objects.create_user(username=username, password="pw-for-tests-123", **extra)
    if group:
        user.groups.add(Group.objects.get(name=group))
    return user


@pytest.fixture
def coordinator(db):
    return make_user(
        "coord",
        "Coordinators",
        first_name="Jo",
        last_name="Coord",
        email="coord@example.org",
        is_staff=True,
    )


@pytest.fixture
def staff(db):
    return make_user("staffer", "Staff", email="staff@example.org")


@pytest.fixture
def viewer(db):
    return make_user("viewer", "Viewers")


@pytest.fixture
def office(db):
    profile = OfficeProfile.load()
    profile.tribe_name = "Example Tribal Nation"
    profile.office_name = "Tribal Historic Preservation Office"
    profile.signatory_name = "Jordan Redcloud"
    profile.signatory_title = "THPO"
    profile.email = "thpo@example.org"
    profile.save()
    return profile


@pytest.fixture
def watch_terms(db):
    for term, category in [
        ("Example Tribal Nation", WatchTerm.Category.TRIBE_NAME),
        ("Lone Pine County", WatchTerm.Category.COUNTY),
        ("Example Tribal Nation of the North", WatchTerm.Category.EXCLUDE),
    ]:
        WatchTerm.objects.create(term=term, category=category)


@pytest.fixture
def protocol(db, coordinator):
    p = AccessProtocol.objects.create(name="Cultural Committee")
    p.members.add(coordinator)
    return p


@pytest.fixture
def institution(db):
    return Institution.objects.create(name="Lakeside State University", city="Lakeside", state="MT")


def build_notice(
    number="2026-00001",
    title="Notice of Inventory Completion: Lakeside State University, Lakeside, MT",
    published: date | None = None,
    full_text="",
    dates_text="",
    abstract="",
    save=True,
) -> Notice:
    published = published or timezone.localdate() - timedelta(days=5)
    notice = Notice(
        document_number=number,
        title=title,
        publication_date=published,
        full_text=full_text,
        dates_text=dates_text,
        abstract=abstract,
    )
    notice.notice_type, notice.is_correction = parsing.classify_title(title)
    name, city, state = parsing.parse_institution(title)
    notice.institution_name, notice.institution_city, notice.institution_state = name, city, state
    apply_dates(notice)
    apply_match(notice)
    if save:
        notice.save()
    return notice


@pytest.fixture
def notice_factory(db):
    return build_notice


@pytest.fixture
def case(db, institution):
    return Case.objects.create(title="Test case", institution=institution)


@pytest.fixture
def letter_factory(db):
    def make(case, kind=Correspondence.Kind.REPATRIATION_REQUEST, status="sent", days_ago=1, **kw):
        return Correspondence.objects.create(
            institution=case.institution,
            case=case,
            kind=kind,
            status=status,
            direction=kw.pop("direction", "out"),
            subject=kw.pop("subject", "Letter"),
            date=timezone.localdate() - timedelta(days=days_ago) if status != "draft" else None,
            **kw,
        )

    return make
