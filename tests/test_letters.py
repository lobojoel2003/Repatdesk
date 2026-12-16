import io
import zipfile

import pytest
from django.urls import reverse
from django.utils import timezone

from repatdesk.cases.models import Contact, Correspondence
from repatdesk.cases.services import open_case_from_notice
from repatdesk.letters.models import LetterTemplate
from repatdesk.letters.rendering import (
    LetterRenderError,
    build_context,
    letter_to_docx,
    render,
    validate_template,
)

pytestmark = pytest.mark.django_db


def test_builtin_templates_are_seeded():
    slugs = set(LetterTemplate.objects.values_list("slug", flat=True))
    assert {
        "consultation-request",
        "repatriation-request-ancestors",
        "repatriation-request-cultural-items",
        "duty-of-care",
        "notice-comment",
    } <= slugs


def test_every_builtin_template_renders(office, notice_factory):
    case = open_case_from_notice(notice_factory())
    Contact.objects.create(institution=case.institution, name="Dr. Rivera", title="Coordinator")
    case.ancestors_count = 7
    case.save()
    context = build_context(office=office, case=case)
    for template in LetterTemplate.objects.all():
        subject = render(template.subject, context)
        body = render(template.body, context)
        assert "{{" not in body and "{%" not in body, template.slug
        assert office.tribe_name in subject + body
    repatriation = LetterTemplate.objects.get(slug="repatriation-request-ancestors")
    body = render(repatriation.body, context)
    assert body.startswith("Dear Dr. Rivera:")
    assert "minimum number of individuals as 7" in body
    assert case.reference in body
    assert "Lakeside State University" in body


def test_context_without_case(office, institution):
    context = build_context(office=office, institution=institution)
    assert context["salutation"] == "To whom it may concern"
    assert context["notice_title"] == ""


@pytest.mark.parametrize(
    "source",
    [
        "{% debug %}",
        "{% load static %}",
        "{% include 'base.html' %}",
        "{% url 'login' %}",
        "{% csrf_token %}",
        "{% if %}",
    ],
)
def test_unsafe_or_broken_tags_are_rejected(source):
    with pytest.raises(LetterRenderError):
        validate_template(source)


def test_allowed_tags_and_filters():
    out = render("{% if a %}{{ a|upper }}{% endif %} {% firstof b 'none' %}", {"a": "x", "b": ""})
    assert out == "X none"


def test_render_does_not_autoescape_plain_text():
    assert render("{{ name }}", {"name": "Smith & O'Neil <Museum>"}) == "Smith & O'Neil <Museum>"


def test_docx_export_contains_letter(office):
    data = letter_to_docx(
        office=office,
        subject="Request",
        body="Dear X:\n\nParagraph two.",
        letter_date=timezone.localdate(),
        recipient_lines=["Dr. X", "Museum"],
    )
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        xml = archive.read("word/document.xml").decode()
    assert "Example Tribal Nation" in xml and "Paragraph two." in xml and "Museum" in xml


def test_compose_and_save_as_sent_starts_clock(client, staff, office, notice_factory):
    case = open_case_from_notice(notice_factory())
    client.force_login(staff)
    url = reverse("letters:compose")
    page = client.get(
        url, {"template": "repatriation-request-cultural-items", "case": case.reference}
    )
    assert page.status_code == 200
    body = page.context["form"].initial["body"]
    assert "Example Tribal Nation" in body

    case.kind = "cultural_items"
    case.save()
    response = client.post(
        url,
        {
            "save": "1",
            "template": "repatriation-request-cultural-items",
            "institution": case.institution_id,
            "case": case.reference,
            "subject": "Request",
            "body": body,
            "status": "sent",
            "date": timezone.localdate().isoformat(),
            "method": "mail",
        },
    )
    assert response.status_code == 302
    letter = Correspondence.objects.get()
    assert letter.kind == "repatriation_request" and letter.created_by == staff
    assert case.deadlines.filter(rule__key="response-cultural-items").exists()


def test_compose_sent_requires_date(client, staff, institution):
    client.force_login(staff)
    response = client.post(
        reverse("letters:compose"),
        {
            "save": "1",
            "template": "consultation-request",
            "institution": institution.pk,
            "subject": "s",
            "body": "b",
            "status": "sent",
            "method": "email",
        },
    )
    assert response.status_code == 200
    assert "date" in response.context["form"].errors
    assert not Correspondence.objects.exists()


def test_letter_docx_view(client, staff, case, letter_factory, office):
    letter = letter_factory(case, subject="Our request", body="Hello")
    client.force_login(staff)
    response = client.get(reverse("cases:correspondence_docx", args=[letter.pk]))
    assert response.status_code == 200
    assert response["Content-Disposition"].endswith('our-request.docx"')


def test_template_editing_is_for_coordinators(client, staff, coordinator):
    template = LetterTemplate.objects.first()
    url = reverse("letters:template_update", args=[template.slug])
    client.force_login(staff)
    assert client.get(url).status_code == 403
    client.force_login(coordinator)
    data = {
        "name": template.name,
        "slug": template.slug,
        "kind": template.kind,
        "description": "",
        "subject": "Hi {{ tribe_name }}",
        "body": "{% debug %}",
        "active": "on",
        "sort_order": 1,
    }
    response = client.post(url, data)
    assert response.status_code == 200 and "body" in response.context["form"].errors
    data["body"] = "Hello {{ institution_name }}"
    assert client.post(url, data).status_code == 302
