"""Daily pull of NAGPRA notices from the Federal Register."""

from __future__ import annotations

import logging
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from repatdesk.core import audit
from repatdesk.core.models import AuditEvent, OfficeProfile
from repatdesk.notices import parsing
from repatdesk.notices.federal_register import FederalRegisterClient
from repatdesk.notices.matching import load_terms, match_notice
from repatdesk.notices.models import MatchLevel, Notice, SyncRun

logger = logging.getLogger("repatdesk.notices")

OVERLAP_DAYS = 3


def default_since() -> date:
    """Re-read a few days before the newest notice to catch late indexing."""
    latest = (
        Notice.objects.exclude(document_number__startswith="DEMO-")
        .order_by("-publication_date")
        .values_list("publication_date", flat=True)
        .first()
    )
    if latest:
        return latest - timedelta(days=OVERLAP_DAYS)
    return timezone.localdate() - timedelta(days=settings.REPATDESK_FR_INITIAL_LOOKBACK_DAYS)


def apply_metadata(notice: Notice, item: dict) -> None:
    notice.title = item.get("title") or notice.title or ""
    notice.notice_type, notice.is_correction = parsing.classify_title(notice.title)
    name, city, state = parsing.parse_institution(notice.title)
    notice.institution_name = name[:500]
    notice.institution_city = city[:120]
    notice.institution_state = state[:2]
    notice.publication_date = parsing.parse_date(item.get("publication_date")) or (
        notice.publication_date or timezone.localdate()
    )
    notice.abstract = item.get("abstract") or ""
    notice.action = (item.get("action") or "")[:255]
    notice.dates_text = item.get("dates") or ""
    notice.agencies = [
        {"name": a.get("name") or a.get("raw_name") or "", "slug": a.get("slug") or ""}
        for a in item.get("agencies") or []
    ]
    notice.citation = (item.get("citation") or "")[:64]
    notice.html_url = item.get("html_url") or ""
    notice.pdf_url = item.get("pdf_url") or ""
    notice.raw_text_url = item.get("raw_text_url") or ""
    notice.raw = item


def apply_dates(notice: Notice) -> None:
    if notice.notice_type == "other":
        notice.earliest_transfer_date = parsing.parse_transfer_date(
            notice.dates_text, notice.full_text
        )
        notice.transfer_date_source = (
            "Stated in the notice" if notice.earliest_transfer_date else ""
        )
        return
    notice.earliest_transfer_date, notice.transfer_date_source = parsing.earliest_transfer(
        notice.publication_date, notice.dates_text, notice.full_text
    )


def apply_match(notice: Notice, terms=None, exclusions=None) -> bool:
    """Update match fields. Returns True if the level changed."""
    level, details = match_notice(notice, terms, exclusions)
    changed = level != notice.match_level
    notice.match_level = level
    notice.match_details = details
    notice.matched_at = timezone.now()
    return changed


def maybe_open_case(notice: Notice, profile: OfficeProfile) -> bool:
    from repatdesk.cases.services import open_case_from_notice

    if notice.case_id or notice.triage_status != Notice.Triage.NEW:
        return False
    policy = profile.auto_open_cases
    if policy == OfficeProfile.AutoOpen.NEVER or notice.match_level == MatchLevel.NONE:
        return False
    if policy == OfficeProfile.AutoOpen.NAMED and notice.match_level != MatchLevel.NAMED:
        return False
    open_case_from_notice(notice)
    return True


def sync_notices(
    since: date | None = None,
    until: date | None = None,
    trigger: str = "schedule",
    client: FederalRegisterClient | None = None,
    user=None,
) -> SyncRun:
    since = since or default_since()
    run = SyncRun.objects.create(trigger=trigger, since=since)
    client = client or FederalRegisterClient()
    profile = OfficeProfile.load()
    terms, exclusions = load_terms()
    try:
        for item in client.iter_notices(since, until):
            run.fetched += 1
            document_number = (item.get("document_number") or "").strip()
            if not document_number:
                continue
            if not parsing.is_nagpra_notice(
                item.get("title") or "", item.get("abstract") or "", item.get("action") or ""
            ):
                continue
            with transaction.atomic():
                notice = Notice.objects.filter(document_number=document_number).first()
                created = notice is None
                if created:
                    notice = Notice(document_number=document_number)
                apply_metadata(notice, item)
                if (
                    settings.REPATDESK_FR_FETCH_FULL_TEXT
                    and notice.raw_text_url
                    and (created or not notice.full_text)
                ):
                    try:
                        notice.full_text = parsing.html_to_text(
                            client.fetch_text(notice.raw_text_url)
                        )
                    except Exception as exc:  # keep the notice even without its text
                        logger.warning("Could not fetch text for %s: %s", document_number, exc)
                apply_dates(notice)
                apply_match(notice, terms, exclusions)
                notice.save()
                if created:
                    run.created += 1
                else:
                    run.updated += 1
                if notice.match_level != MatchLevel.NONE and created:
                    run.matched += 1
                if notice.case_id:
                    from repatdesk.cases.deadlines import recompute_case_deadlines

                    recompute_case_deadlines(notice.case)
                elif created and maybe_open_case(notice, profile):
                    run.cases_opened += 1
        run.status = SyncRun.Status.SUCCESS
    except Exception as exc:
        logger.exception("Notice sync failed")
        run.status = SyncRun.Status.FAILED
        run.error = str(exc)[:2000]
    run.finished_at = timezone.now()
    run.save()
    audit.record(
        AuditEvent.Action.SYNC,
        run,
        user=user,
        details={
            "status": run.status,
            "fetched": run.fetched,
            "created": run.created,
            "matched": run.matched,
            "cases_opened": run.cases_opened,
        },
    )
    return run


def rematch_all() -> int:
    """Re-run matching after watch terms change. Returns notices whose level changed."""
    terms, exclusions = load_terms()
    changed = 0
    for notice in Notice.objects.all().iterator(chunk_size=200):
        if apply_match(notice, terms, exclusions):
            changed += 1
        notice.save(update_fields=["match_level", "match_details", "matched_at"])
    return changed
