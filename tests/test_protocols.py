"""Access protocols: a record is visible only to people holding every protocol on it."""

import pytest
from django.contrib.admin.sites import site
from django.test import RequestFactory
from django.urls import reverse

from repatdesk.cases.models import Case, Correspondence, Deadline, Document, Meeting
from repatdesk.core.models import AccessProtocol, AuditEvent
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def elders(coordinator):
    p = AccessProtocol.objects.create(name="Elders")
    p.members.add(coordinator)
    return p


def test_unrestricted_records_are_visible_to_all(case, staff):
    assert list(Case.objects.visible_to(staff)) == [case]


def test_restricted_case_hidden_from_non_members(case, protocol, staff, coordinator):
    case.protocols.add(protocol)
    assert list(Case.objects.visible_to(staff)) == []
    assert list(Case.objects.visible_to(coordinator)) == [case]


def test_every_protocol_must_be_held(case, protocol, elders, coordinator):
    member = make_user("member", "Staff")
    protocol.members.add(member)
    case.protocols.add(protocol, elders)
    assert list(Case.objects.visible_to(member)) == []
    assert list(Case.objects.visible_to(coordinator)) == [case]


def test_superusers_follow_protocols_too(case, protocol):
    admin = make_user("root", is_superuser=True, is_staff=True)
    case.protocols.add(protocol)
    assert list(Case.objects.visible_to(admin)) == []


def test_children_inherit_case_restriction(case, protocol, staff, coordinator, letter_factory):
    letter = letter_factory(case)
    Deadline.objects.create(case=case, label="x", due_date="2030-01-01")
    case.protocols.add(protocol)
    assert not Correspondence.objects.visible_to(staff).filter(pk=letter.pk).exists()
    assert not Deadline.objects.visible_to(staff).exists()
    assert Correspondence.objects.visible_to(coordinator).filter(pk=letter.pk).exists()


def test_documents_inherit_from_meeting_and_letter(case, protocol, staff, letter_factory):
    from django.utils import timezone

    meeting = Meeting.objects.create(
        institution=case.institution, title="m", starts_at=timezone.now()
    )
    meeting.protocols.add(protocol)
    letter = letter_factory(case)
    letter.protocols.add(protocol)
    for link in ({"meeting": meeting}, {"correspondence": letter}):
        Document.objects.create(
            title="d",
            original_filename="d.txt",
            sha256="0",
            storage_name=f"{len(link)}{id(link):x}"[:32],
            **link,
        )
    assert Document.objects.visible_to(staff).count() == 0


def test_anonymous_sees_nothing_restricted(case, protocol):
    from django.contrib.auth.models import AnonymousUser

    case.protocols.add(protocol)
    assert not Case.objects.visible_to(AnonymousUser()).exists()


def test_views_return_404_for_restricted_records(client, case, protocol, staff, letter_factory):
    letter = letter_factory(case)
    case.protocols.add(protocol)
    client.force_login(staff)
    for url in (
        case.get_absolute_url(),
        letter.get_absolute_url(),
        reverse("cases:case_update", args=[case.reference]),
    ):
        assert client.get(url).status_code == 404
    page = client.get(case.institution.get_absolute_url())
    assert page.status_code == 200
    assert case.reference.encode() not in page.content


def test_viewing_restricted_case_is_audited(client, case, protocol, coordinator):
    case.protocols.add(protocol)
    client.force_login(coordinator)
    assert client.get(case.get_absolute_url()).status_code == 200
    assert AuditEvent.objects.filter(action="view", object_id=str(case.pk)).exists()


def test_protocol_choices_limited_to_held_protocols(client, protocol, elders, staff):
    from repatdesk.cases.forms import CaseForm

    assert list(CaseForm(user=staff).fields["protocols"].queryset) == []
    protocol.members.add(staff)
    assert list(CaseForm(user=staff).fields["protocols"].queryset) == [protocol]


def test_admin_queryset_respects_protocols(case, protocol):
    admin_user = make_user("root", is_superuser=True, is_staff=True)
    case.protocols.add(protocol)
    request = RequestFactory().get("/admin/cases/case/")
    request.user = admin_user
    assert site._registry[Case].get_queryset(request).count() == 0
