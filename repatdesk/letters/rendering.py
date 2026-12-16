"""Render letter templates safely and export letters as Word documents.

Templates are edited by coordinators in the browser, so they are rendered
with an isolated template engine that has no template loaders and only ever
sees plain strings, never model instances.
"""

from __future__ import annotations

import io
from datetime import date

from django.template import Context, Engine, TemplateSyntaxError
from django.utils import timezone


class _LetterEngine(Engine):
    # Engine appends ``builtins`` to these defaults; start from nothing instead.
    default_builtins: list[str] = []


_ENGINE = _LetterEngine(
    dirs=[],
    app_dirs=False,
    loaders=[("django.template.loaders.locmem.Loader", {})],
    libraries={},
    builtins=["repatdesk.letters.safe_tags", "django.template.defaultfilters"],
    autoescape=False,
    string_if_invalid="",
)

PLACEHOLDERS: list[tuple[str, str]] = [
    ("today", "Today's date, e.g. December 16, 2026"),
    ("tribe_name", "Tribe's official name"),
    ("office_name", "Office name"),
    ("office_address", "Office mailing address"),
    ("office_phone", "Office phone"),
    ("office_email", "Office email"),
    ("signatory_name", "Person signing"),
    ("signatory_title", "Signatory's title"),
    ("institution_name", "Institution name"),
    ("institution_address", "Institution address"),
    ("contact_name", "Institution contact name"),
    ("contact_title", "Contact's title"),
    ("contact_email", "Contact's email"),
    ("salutation", "e.g. Dear Dr. Rivera"),
    ("case_reference", "Repatdesk case reference"),
    ("case_title", "Case title"),
    ("ancestors_count", "Minimum number of individuals, if recorded"),
    ("funerary_objects_count", "Associated funerary objects, if recorded"),
    ("notice_title", "Federal Register notice title"),
    ("notice_document_number", "FR document number"),
    ("notice_citation", "FR citation, e.g. 91 FR 1234"),
    ("notice_publication_date", "Publication date"),
    ("notice_transfer_date", "Date repatriation may occur"),
    ("notice_url", "Link to the notice"),
]


class LetterRenderError(ValueError):
    pass


def _long(value: date | None) -> str:
    return f"{value:%B} {value.day}, {value.year}" if value else ""


def _str(value) -> str:
    return "" if value is None else str(value)


def build_context(*, office, institution=None, case=None, notice=None, contact=None) -> dict:
    if notice is None and case is not None:
        notice = case.notices.order_by("-publication_date").first()
    if institution is None and case is not None:
        institution = case.institution
    if contact is None and institution is not None:
        contact = institution.contacts.filter(active=True).first()
    contact_name = contact.name if contact else ""
    return {
        "today": _long(timezone.localdate()),
        "tribe_name": office.tribe_name,
        "office_name": office.office_name,
        "office_address": office.address,
        "office_phone": office.phone,
        "office_email": office.email,
        "signatory_name": office.signatory_name,
        "signatory_title": office.signatory_title,
        "institution_name": institution.name if institution else "",
        "institution_address": institution.address if institution else "",
        "contact_name": contact_name,
        "contact_title": contact.title if contact else "",
        "contact_email": contact.email if contact else "",
        "salutation": f"Dear {contact_name}" if contact_name else "To whom it may concern",
        "case_reference": case.reference if case else "",
        "case_title": case.title if case else "",
        "ancestors_count": _str(case.ancestors_count) if case else "",
        "funerary_objects_count": _str(case.funerary_objects_count) if case else "",
        "notice_title": notice.title if notice else "",
        "notice_document_number": notice.document_number if notice else "",
        "notice_citation": notice.citation if notice else "",
        "notice_publication_date": _long(notice.publication_date) if notice else "",
        "notice_transfer_date": _long(notice.earliest_transfer_date) if notice else "",
        "notice_url": notice.html_url if notice else "",
    }


def validate_template(text: str) -> None:
    try:
        _ENGINE.from_string(text)
    except TemplateSyntaxError as exc:
        raise LetterRenderError(str(exc)) from exc


def render(text: str, context: dict) -> str:
    try:
        template = _ENGINE.from_string(text)
    except TemplateSyntaxError as exc:
        raise LetterRenderError(str(exc)) from exc
    safe = {k: _str(v) for k, v in context.items()}
    return template.render(Context(safe, autoescape=False)).strip()


def letter_to_docx(
    *,
    office,
    subject: str,
    body: str,
    letter_date: date | None = None,
    recipient_lines: list[str] | None = None,
) -> bytes:
    """A plain, letterhead-style Word document the office can sign and send."""
    from docx import Document as DocxDocument
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    doc = DocxDocument()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    head = doc.add_paragraph()
    head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = head.add_run(office.tribe_name)
    run.bold = True
    run.font.size = Pt(15)
    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.add_run(office.office_name).italic = True
    contact_bits = [
        b for b in (office.address.replace("\n", ", "), office.phone, office.email) if b
    ]
    if contact_bits:
        line = doc.add_paragraph()
        line.alignment = WD_ALIGN_PARAGRAPH.CENTER
        small = line.add_run(" · ".join(contact_bits))
        small.font.size = Pt(9)

    if letter_date:
        doc.add_paragraph(_long(letter_date))
    if recipient_lines:
        doc.add_paragraph("\n".join(line for line in recipient_lines if line))
    subject_para = doc.add_paragraph()
    subject_para.add_run("Re: ").bold = True
    subject_para.add_run(subject)
    for block in body.split("\n\n"):
        doc.add_paragraph(block.strip("\n"))

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
