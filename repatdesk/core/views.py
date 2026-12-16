"""Dashboard, search, office settings, audit log and health check."""

from __future__ import annotations

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from repatdesk.buildinfo import get_build_info
from repatdesk.cases.models import Case, Correspondence, Deadline, Decision, Institution, Meeting
from repatdesk.core.forms import AccessProtocolForm, OfficeProfileForm, WatchTermForm
from repatdesk.core.models import AccessProtocol, AuditEvent, OfficeProfile, WatchTerm
from repatdesk.core.permissions import COORDINATOR_PERMISSION
from repatdesk.notices.models import Notice, SyncRun
from repatdesk.notices.views import search_notices


@never_cache
def healthz(request):
    """Liveness and readiness probe for Docker and reverse proxies."""
    info = get_build_info().as_dict()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        database = "ok"
    except Exception:  # pragma: no cover - exercised only when the DB is down
        database = "unavailable"
    status = 200 if database == "ok" else 503
    return JsonResponse(
        {"status": "ok" if status == 200 else "error", "database": database, **info}, status=status
    )


@login_required
def dashboard(request):
    user = request.user
    today = timezone.localdate()
    deadlines = (
        Deadline.objects.visible_to(user)
        .on_open_cases()
        .select_related("case", "case__institution")
    )
    overdue_qs = deadlines.overdue(today)
    upcoming_qs = deadlines.open().filter(due_date__gte=today)
    overdue = list(overdue_qs[:12])
    soon = list(upcoming_qs.filter(due_date__lte=today + timedelta(days=21))[:12])
    cases = Case.objects.visible_to(user)
    open_cases = cases.open()
    status_counts = dict(open_cases.values_list("status").annotate(n=Count("id")))
    meetings = (
        Meeting.objects.visible_to(user)
        .filter(
            starts_at__gte=timezone.now() - timedelta(hours=2),
            starts_at__lte=timezone.now() + timedelta(days=30),
        )
        .select_related("institution", "case")
        .order_by("starts_at")[:6]
    )
    inbox = Notice.objects.inbox().order_by("match_level", "-publication_date")
    recent_letters = (
        Correspondence.objects.visible_to(user)
        .select_related("institution", "case")
        .order_by("-updated_at")[:6]
    )
    profile = OfficeProfile.load()
    needs_setup = (
        profile.tribe_name == "Your Tribe"
        or not WatchTerm.objects.filter(
            category=WatchTerm.Category.TRIBE_NAME, active=True
        ).exists()
    )
    return render(
        request,
        "core/dashboard.html",
        {
            "overdue": overdue,
            "soon": soon,
            "stats": {
                "open_cases": open_cases.count(),
                "inbox": inbox.count(),
                "overdue": overdue_qs.count(),
                "due_14": upcoming_qs.filter(due_date__lte=today + timedelta(days=14)).count(),
                "institutions": Institution.objects.filter(cases__in=open_cases).distinct().count(),
            },
            "status_counts": [
                (label, status_counts.get(value, 0), value)
                for value, label in Case.Status.choices
                if value in Case.OPEN_STATUSES
            ],
            "inbox": inbox[:6],
            "meetings": meetings,
            "recent_letters": recent_letters,
            "last_sync": SyncRun.objects.order_by("-started_at").first(),
            "needs_setup": needs_setup,
            "today": today,
        },
    )


def _fts(qs, q, *fields):
    query = SearchQuery(q, search_type="websearch", config="english")
    vector = SearchVector(*fields, config="english")
    return (
        qs.annotate(rank=SearchRank(vector, query))
        .filter(Q(rank__gt=0) | Q(**{f"{fields[0]}__icontains": q}))
        .order_by("-rank")
    )


@login_required
def search(request):
    q = (request.GET.get("q") or "").strip()
    user = request.user
    results: dict[str, list] = {}
    if q:
        if user.has_perm("cases.view_case"):
            results["cases"] = list(
                _fts(
                    Case.objects.visible_to(user).select_related("institution"),
                    q,
                    "title",
                    "reference",
                    "summary",
                )[:15]
            )
            exact = Case.objects.visible_to(user).filter(reference__iexact=q).first()
            if exact:
                return redirect(exact)
        if user.has_perm("cases.view_institution"):
            results["institutions"] = list(
                _fts(Institution.objects.all(), q, "name", "city", "notes")[:15]
            )
        if user.has_perm("notices.view_notice"):
            results["notices"] = list(search_notices(Notice.objects.all(), q)[:15])
        if user.has_perm("cases.view_correspondence"):
            results["letters"] = list(
                _fts(
                    Correspondence.objects.visible_to(user).select_related("institution"),
                    q,
                    "subject",
                    "body",
                )[:15]
            )
        if user.has_perm("cases.view_meeting"):
            results["meetings"] = list(
                _fts(
                    Meeting.objects.visible_to(user).select_related("institution"),
                    q,
                    "title",
                    "agenda",
                    "notes",
                    "location",
                )[:15]
            )
        if user.has_perm("cases.view_decision"):
            results["decisions"] = list(
                _fts(
                    Decision.objects.visible_to(user).select_related("institution", "case"),
                    q,
                    "summary",
                    "details",
                    "decided_by",
                )[:15]
            )
    total = sum(len(v) for v in results.values())
    return render(request, "core/search.html", {"q": q, "results": results, "total": total})


# ---------------------------------------------------------------------------
# Office settings (coordinators)
# ---------------------------------------------------------------------------


@login_required
@permission_required(COORDINATOR_PERMISSION, raise_exception=True)
def office_settings(request):
    profile = OfficeProfile.load()
    form = OfficeProfileForm(request.POST or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Office settings saved.")
        return redirect("core:settings")
    return render(request, "core/settings.html", {"form": form, "section": "office"})


@login_required
@permission_required("core.view_watchterm", raise_exception=True)
def watch_terms(request):
    can_edit = request.user.has_perm("core.add_watchterm")
    form = WatchTermForm(request.POST or None)
    if request.method == "POST":
        if not can_edit:
            messages.error(request, "Only coordinators can change watch terms.")
            return redirect("core:watch_terms")
        if form.is_valid():
            form.save()
            from repatdesk.notices.sync import rematch_all

            changed = rematch_all()
            messages.success(
                request, f"Added “{form.cleaned_data['term']}”. {changed} notices changed match."
            )
            return redirect("core:watch_terms")
    terms = WatchTerm.objects.all()
    grouped = [
        (label, [t for t in terms if t.category == value])
        for value, label in WatchTerm.Category.choices
    ]
    return render(
        request,
        "core/watch_terms.html",
        {"form": form, "grouped": grouped, "section": "terms", "can_edit": can_edit},
    )


@require_POST
@login_required
@permission_required("core.delete_watchterm", raise_exception=True)
def watch_term_delete(request, pk):
    term = get_object_or_404(WatchTerm, pk=pk)
    term.delete()
    from repatdesk.notices.sync import rematch_all

    changed = rematch_all()
    messages.success(request, f"Removed “{term.term}”. {changed} notices changed match.")
    return redirect("core:watch_terms")


@require_POST
@login_required
@permission_required("core.change_watchterm", raise_exception=True)
def rematch(request):
    from repatdesk.notices.sync import rematch_all

    changed = rematch_all()
    messages.success(request, f"Matching re-run on every notice; {changed} changed.")
    return redirect("core:watch_terms")


@login_required
@permission_required(COORDINATOR_PERMISSION, raise_exception=True)
def protocols(request, pk=None):
    instance = get_object_or_404(AccessProtocol, pk=pk) if pk else None
    form = AccessProtocolForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        protocol = form.save()
        messages.success(request, f"Saved protocol “{protocol.name}”.")
        return redirect("core:protocols")
    items = AccessProtocol.objects.annotate(
        n_members=Count("members", distinct=True),
        n_cases=Count("cases", distinct=True),
        n_docs=Count("documents", distinct=True),
    ).prefetch_related("members")
    return render(
        request,
        "core/protocols.html",
        {"form": form, "items": items, "editing": instance, "section": "protocols"},
    )


@login_required
@permission_required("core.view_auditevent", raise_exception=True)
def audit_log(request):
    qs = AuditEvent.objects.select_related("user")
    action = request.GET.get("action")
    if action in AuditEvent.Action.values:
        qs = qs.filter(action=action)
    who = (request.GET.get("user") or "").strip()
    if who:
        qs = qs.filter(username__icontains=who)
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "core/audit_log.html",
        {
            "page_obj": page,
            "actions": AuditEvent.Action.choices,
            "filters": request.GET,
            "section": "audit",
        },
    )
