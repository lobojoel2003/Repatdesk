"""Workflows that touch several models at once."""

from __future__ import annotations

import mimetypes

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from repatdesk.cases import crypto
from repatdesk.cases.deadlines import recompute_case_deadlines
from repatdesk.cases.models import Case, Document, Institution
from repatdesk.notices.models import Notice, NoticeType

CASE_KIND_FOR_NOTICE = {
    NoticeType.INVENTORY_COMPLETION: Case.Kind.HUMAN_REMAINS,
    NoticeType.INTENT_TO_REPATRIATE: Case.Kind.CULTURAL_ITEMS,
    NoticeType.INTENDED_DISPOSITION: Case.Kind.DISPOSITION,
    NoticeType.OTHER: Case.Kind.OTHER,
}


def institution_for_notice(notice: Notice) -> Institution:
    name = notice.institution_name or "Unidentified institution"
    found = Institution.objects.find(name)
    if found:
        return found
    return Institution.objects.create(
        name=name,
        city=notice.institution_city,
        state=notice.institution_state,
        kind=Institution.guess_kind(name),
    )


def case_title_for_notice(notice: Notice) -> str:
    label = NoticeType(notice.notice_type).label.replace("Notice of ", "")
    if notice.is_correction:
        label = f"{label} (correction)"
    return f"{label}: {notice.institution_name or notice.title}"[:500]


@transaction.atomic
def open_case_from_notice(notice: Notice, user=None) -> Case:
    """Create a case for a notice, with its dates already computed."""
    if notice.case_id:
        return notice.case
    case = Case.objects.create(
        title=case_title_for_notice(notice),
        institution=institution_for_notice(notice),
        kind=CASE_KIND_FOR_NOTICE.get(notice.notice_type, Case.Kind.OTHER),
        priority=Case.Priority.HIGH if notice.match_level == "named" else Case.Priority.NORMAL,
        summary=notice.abstract,
        created_by=user,
        lead=user,
    )
    notice.case = case
    notice.triage_status = Notice.Triage.OPENED
    notice.triaged_by = user
    notice.triaged_at = timezone.now()
    notice.save(update_fields=["case", "triage_status", "triaged_by", "triaged_at", "updated_at"])
    recompute_case_deadlines(case)
    return case


@transaction.atomic
def link_notice(notice: Notice, case: Case, user=None) -> Case:
    notice.case = case
    notice.triage_status = Notice.Triage.LINKED
    notice.triaged_by = user
    notice.triaged_at = timezone.now()
    notice.save(update_fields=["case", "triage_status", "triaged_by", "triaged_at", "updated_at"])
    recompute_case_deadlines(case)
    return case


def dismiss_notice(notice: Notice, user=None, note: str = "") -> Notice:
    notice.triage_status = Notice.Triage.DISMISSED
    notice.triage_note = note[:500]
    notice.triaged_by = user
    notice.triaged_at = timezone.now()
    notice.save(
        update_fields=["triage_status", "triage_note", "triaged_by", "triaged_at", "updated_at"]
    )
    return notice


def reopen_notice(notice: Notice, user=None) -> Notice:
    notice.triage_status = Notice.Triage.NEW
    notice.triage_note = ""
    notice.triaged_by = user
    notice.triaged_at = timezone.now()
    notice.save(
        update_fields=["triage_status", "triage_note", "triaged_by", "triaged_at", "updated_at"]
    )
    return notice


def max_upload_bytes() -> int:
    return settings.REPATDESK_MAX_UPLOAD_MB * 1024 * 1024


def store_document(uploaded, *, title: str, user=None, protocols=(), **links) -> Document:
    """Encrypt an uploaded file and record it.

    The encrypted blob is removed again if the database write fails, so no
    orphaned files are left behind.
    """
    if uploaded.size > max_upload_bytes():
        raise ValidationError(f"Files must be smaller than {settings.REPATDESK_MAX_UPLOAD_MB} MB.")
    data = b"".join(uploaded.chunks())
    storage_name, digest = crypto.encrypt_and_store(data)
    content_type = (
        getattr(uploaded, "content_type", None)
        or mimetypes.guess_type(uploaded.name)[0]
        or "application/octet-stream"
    )
    try:
        with transaction.atomic():
            document = Document.objects.create(
                title=(title or uploaded.name)[:255],
                original_filename=uploaded.name[:255],
                content_type=content_type[:120],
                size=len(data),
                sha256=digest,
                storage_name=storage_name,
                uploaded_by=user,
                **links,
            )
            if protocols:
                document.protocols.set(protocols)
    except Exception:
        crypto.delete_file(storage_name)
        raise
    return document
