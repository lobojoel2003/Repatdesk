"""Notice inbox, detail and sync views."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.postgres.search import SearchHeadline, SearchQuery, SearchRank
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from repatdesk.cases import services
from repatdesk.cases.models import Case, Institution
from repatdesk.notices.matching import highlight
from repatdesk.notices.models import MatchLevel, Notice, NoticeType, SyncRun
from repatdesk.notices.sync import sync_notices

HL_START, HL_STOP = "\u0002", "\u0003"

VIEWS = {
    "inbox": "To triage",
    "matched": "All matches",
    "cases": "With a case",
    "dismissed": "Dismissed",
    "all": "Every NAGPRA notice",
}


def search_notices(qs, q: str):
    query = SearchQuery(q, search_type="websearch", config="english")
    return (
        qs.filter(Q(search_vector=query) | Q(document_number__iexact=q))
        .annotate(
            rank=SearchRank(F("search_vector"), query),
            headline=SearchHeadline(
                "abstract",
                query,
                config="english",
                start_sel=HL_START,
                stop_sel=HL_STOP,
                max_words=40,
                min_words=20,
            ),
        )
        .order_by("-rank", "-publication_date")
    )


@login_required
@permission_required("notices.view_notice", raise_exception=True)
def notice_list(request):
    view = request.GET.get("view", "inbox")
    if view not in VIEWS:
        view = "inbox"
    qs = Notice.objects.select_related("case")
    if view == "inbox":
        qs = qs.inbox()
    elif view == "matched":
        qs = qs.matched()
    elif view == "cases":
        qs = qs.filter(case__isnull=False)
    elif view == "dismissed":
        qs = qs.filter(triage_status=Notice.Triage.DISMISSED)
    notice_type = request.GET.get("type")
    if notice_type in NoticeType.values:
        qs = qs.filter(notice_type=notice_type)
    level = request.GET.get("match")
    if level in (MatchLevel.NAMED, MatchLevel.AREA):
        qs = qs.filter(match_level=level)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = search_notices(qs, q)
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    counts = {
        "inbox": Notice.objects.inbox().count(),
        "matched": Notice.objects.matched().count(),
    }
    return render(
        request,
        "notices/notice_list.html",
        {
            "page_obj": page,
            "view": view,
            "views": VIEWS,
            "types": NoticeType.choices,
            "filters": request.GET,
            "q": q,
            "counts": counts,
            "last_sync": SyncRun.objects.order_by("-started_at").first(),
        },
    )


@login_required
@permission_required("notices.view_notice", raise_exception=True)
def notice_detail(request, document_number):
    notice = get_object_or_404(
        Notice.objects.select_related("case"), document_number=document_number
    )
    words = [d["term"] for d in notice.match_details]
    candidate_cases = Case.objects.visible_to(request.user).open().select_related("institution")
    institution = (
        Institution.objects.find(notice.institution_name) if notice.institution_name else None
    )
    suggested = list(candidate_cases.filter(institution=institution)) if institution else []
    case_visible = (
        notice.case_id is not None
        and Case.objects.visible_to(request.user).filter(pk=notice.case_id).exists()
    )
    return render(
        request,
        "notices/notice_detail.html",
        {
            "notice": notice,
            "title_html": highlight(notice.title, words),
            "abstract_html": highlight(notice.abstract, words),
            "full_text_html": highlight(notice.full_text, words),
            "suggested_cases": suggested,
            "other_cases": candidate_cases.exclude(pk__in=[c.pk for c in suggested])[:200],
            "institution": institution,
            "case_visible": case_visible,
        },
    )


def _notice(document_number) -> Notice:
    return get_object_or_404(Notice, document_number=document_number)


@require_POST
@login_required
@permission_required("cases.add_case", raise_exception=True)
def notice_open_case(request, document_number):
    notice = _notice(document_number)
    if notice.case_id:
        messages.info(request, "This notice already has a case.")
        return redirect(notice)
    case = services.open_case_from_notice(notice, user=request.user)
    messages.success(request, f"Opened {case.reference} with its dates computed.")
    return redirect(case)


@require_POST
@login_required
@permission_required("notices.change_notice", raise_exception=True)
def notice_link_case(request, document_number):
    notice = _notice(document_number)
    case = get_object_or_404(
        Case.objects.visible_to(request.user), reference=request.POST.get("case", "")
    )
    services.link_notice(notice, case, user=request.user)
    messages.success(request, f"Linked to {case.reference}; its dates were updated.")
    return redirect(case)


@require_POST
@login_required
@permission_required("notices.change_notice", raise_exception=True)
def notice_dismiss(request, document_number):
    notice = _notice(document_number)
    services.dismiss_notice(notice, user=request.user, note=request.POST.get("note", ""))
    messages.info(request, "Notice dismissed. You can find it under Dismissed.")
    return redirect("notices:list")


@require_POST
@login_required
@permission_required("notices.change_notice", raise_exception=True)
def notice_reopen(request, document_number):
    notice = _notice(document_number)
    services.reopen_notice(notice, user=request.user)
    messages.info(request, "Notice returned to the inbox.")
    return redirect(notice)


@login_required
@permission_required("notices.view_syncrun", raise_exception=True)
def sync_history(request):
    if request.method == "POST":
        if not request.user.has_perm("notices.add_syncrun"):
            messages.error(request, "You do not have permission to run a sync.")
            return redirect("notices:sync")
        run = sync_notices(trigger="manual", user=request.user)
        if run.status == SyncRun.Status.SUCCESS:
            messages.success(
                request,
                f"Fetched {run.fetched} notices: {run.created} new, {run.matched} matching, "
                f"{run.cases_opened} cases opened.",
            )
        else:
            messages.error(request, f"Sync failed: {run.error}")
        return redirect("notices:sync")
    return render(
        request,
        "notices/sync_history.html",
        {"runs": SyncRun.objects.all()[:30]},
    )
