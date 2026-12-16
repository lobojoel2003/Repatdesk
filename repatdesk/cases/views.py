"""Case, institution, correspondence, meeting, decision and document views."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from itertools import chain

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Max, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from repatdesk.cases import crypto
from repatdesk.cases.forms import (
    AttendeeFormSet,
    CaseForm,
    ContactForm,
    CorrespondenceForm,
    DeadlineForm,
    DecisionForm,
    DocumentUploadForm,
    InstitutionForm,
    MeetingForm,
)
from repatdesk.cases.models import (
    Case,
    Contact,
    Correspondence,
    Deadline,
    DeadlineKind,
    Decision,
    Document,
    Institution,
    Meeting,
)
from repatdesk.cases.services import store_document
from repatdesk.core import audit
from repatdesk.core.http import safe_next
from repatdesk.core.models import AuditEvent, OfficeProfile
from repatdesk.core.permissions import RoleRequiredMixin
from repatdesk.notices.models import Notice


def _as_datetime(value) -> datetime:
    if isinstance(value, datetime):
        return timezone.localtime(value) if timezone.is_aware(value) else value
    if isinstance(value, date):
        return timezone.make_aware(datetime.combine(value, time(12, 0)))
    return timezone.now()


def build_timeline(user, **filters) -> list[dict]:
    """Letters, meetings and decisions in one list, newest first."""
    letters = (
        Correspondence.objects.visible_to(user)
        .filter(**filters)
        .select_related("case", "contact", "institution")
    )
    meetings = (
        Meeting.objects.visible_to(user)
        .filter(**filters)
        .select_related("case", "institution")
        .prefetch_related("attendees")
    )
    decisions = (
        Decision.objects.visible_to(user)
        .filter(**filters)
        .select_related("case", "meeting", "institution")
    )
    entries = chain(
        (
            {"type": "letter", "when": _as_datetime(c.date or c.created_at), "obj": c}
            for c in letters
        ),
        ({"type": "meeting", "when": _as_datetime(m.starts_at), "obj": m} for m in meetings),
        ({"type": "decision", "when": _as_datetime(d.decided_on), "obj": d} for d in decisions),
    )
    return sorted(entries, key=lambda e: e["when"], reverse=True)


def _audit_restricted_view(request, obj, protocols_owner) -> None:
    if protocols_owner is not None and protocols_owner.protocols.exists():
        audit.record(AuditEvent.Action.VIEW, obj)


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------


class CaseListView(RoleRequiredMixin, ListView):
    permission_required = "cases.view_case"
    template_name = "cases/case_list.html"
    paginate_by = 25

    def get_queryset(self):
        qs = (
            Case.objects.visible_to(self.request.user)
            .select_related("institution", "lead")
            .annotate(
                open_deadlines=Count(
                    "deadlines", filter=Q(deadlines__completed_at__isnull=True), distinct=True
                )
            )
        )
        params = self.request.GET
        status = params.get("status", "open")
        if status == "open":
            qs = qs.open()
        elif status == "closed":
            qs = qs.exclude(status__in=Case.OPEN_STATUSES)
        elif status in Case.Status.values:
            qs = qs.filter(status=status)
        if params.get("kind") in Case.Kind.values:
            qs = qs.filter(kind=params["kind"])
        if params.get("mine"):
            qs = qs.filter(lead=self.request.user)
        if params.get("institution"):
            qs = qs.filter(institution_id=params["institution"])
        q = (params.get("q") or "").strip()
        if q:
            qs = qs.filter(
                Q(reference__icontains=q)
                | Q(title__icontains=q)
                | Q(institution__name__icontains=q)
                | Q(summary__icontains=q)
            )
        # Meta.ordering is not applied to aggregate queries, so order explicitly.
        return qs.prefetch_related("protocols").order_by("-opened_on", "-id")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = Case.Status.choices
        ctx["kinds"] = Case.Kind.choices
        ctx["filters"] = self.request.GET
        ctx["status_filter"] = self.request.GET.get("status", "open")
        return ctx


class CaseDetailView(RoleRequiredMixin, DetailView):
    permission_required = "cases.view_case"
    template_name = "cases/case_detail.html"
    context_object_name = "case"

    def get_object(self, queryset=None):
        case = get_object_or_404(
            Case.objects.visible_to(self.request.user).select_related("institution", "lead"),
            reference=self.kwargs["reference"],
        )
        _audit_restricted_view(self.request, case, case)
        return case

    def get_context_data(self, **kwargs):
        from repatdesk.letters.models import LetterTemplate

        ctx = super().get_context_data(**kwargs)
        case = self.object
        user = self.request.user
        deadlines = list(case.deadlines.all().select_related("rule", "completed_by"))
        settled = [d for d in deadlines if d.is_done or d.urgency == "passed"]
        ctx["open_deadlines"] = [d for d in deadlines if d not in settled]
        ctx["done_deadlines"] = settled
        ctx["notices"] = case.notices.all()
        ctx["timeline"] = build_timeline(user, case=case)
        ctx["documents"] = Document.objects.visible_to(user).filter(case=case)
        ctx["templates"] = LetterTemplate.objects.filter(active=True)
        ctx["deadline_form"] = DeadlineForm()
        ctx["protocols"] = case.protocols.all()
        return ctx


class CaseCreateView(RoleRequiredMixin, CreateView):
    permission_required = "cases.add_case"
    form_class = CaseForm
    template_name = "form_page.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        initial = {"lead": self.request.user.pk}
        if self.request.GET.get("institution"):
            initial["institution"] = self.request.GET["institution"]
        return initial

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, f"Case {self.object.reference} opened.")
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="Open a case", cancel_url=reverse("cases:case_list"))
        return ctx


class CaseUpdateView(RoleRequiredMixin, UpdateView):
    permission_required = "cases.change_case"
    form_class = CaseForm
    template_name = "form_page.html"

    def get_object(self, queryset=None):
        return get_object_or_404(
            Case.objects.visible_to(self.request.user), reference=self.kwargs["reference"]
        )

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        if form.cleaned_data.get("status") in Case.OPEN_STATUSES:
            form.instance.closed_on = form.cleaned_data.get("closed_on")
        elif not form.cleaned_data.get("closed_on"):
            form.instance.closed_on = timezone.localdate()
        messages.success(self.request, "Case updated.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"Edit {self.object.reference}", cancel_url=self.object.get_absolute_url())
        return ctx


# ---------------------------------------------------------------------------
# Deadlines
# ---------------------------------------------------------------------------


@login_required
@permission_required("cases.view_deadline", raise_exception=True)
def deadline_list(request):
    today = timezone.localdate()
    qs = (
        Deadline.objects.visible_to(request.user)
        .select_related("case", "case__institution")
        .on_open_cases()
    )
    kind = request.GET.get("kind")
    if kind in DeadlineKind.values:
        qs = qs.filter(kind=kind)
    show_done = bool(request.GET.get("done"))
    week, month = today + timedelta(days=7), today + timedelta(days=30)
    upcoming = list(qs.open().filter(due_date__gte=today))
    groups = [
        ("Overdue", list(qs.overdue(today))),
        ("Next 7 days", [d for d in upcoming if d.due_date <= week]),
        ("Next 30 days", [d for d in upcoming if week < d.due_date <= month]),
        ("Later", [d for d in upcoming if d.due_date > month]),
    ]
    if show_done:
        groups.append(
            (
                "Completed or passed",
                list(
                    qs.filter(
                        Q(completed_at__isnull=False) | Q(is_milestone=True, due_date__lt=today)
                    ).order_by("-due_date")
                ),
            )
        )
    return render(
        request,
        "cases/deadline_list.html",
        {
            "groups": groups,
            "has_any": any(items for _, items in groups),
            "kinds": DeadlineKind.choices,
            "kind": kind,
            "show_done": show_done,
        },
    )


def _deadline_for(request, pk) -> Deadline:
    return get_object_or_404(
        Deadline.objects.visible_to(request.user).select_related("case"), pk=pk
    )


@require_POST
@login_required
@permission_required("cases.change_deadline", raise_exception=True)
def deadline_toggle(request, pk):
    deadline = _deadline_for(request, pk)
    if deadline.completed_at:
        deadline.completed_at = None
        deadline.completed_by = None
        messages.info(request, f"Reopened “{deadline.label}”.")
    else:
        deadline.completed_at = timezone.now()
        deadline.completed_by = request.user
        messages.success(request, f"Marked “{deadline.label}” done.")
    deadline.save(update_fields=["completed_at", "completed_by"])
    return redirect(safe_next(request, deadline.case.get_absolute_url()))


@require_POST
@login_required
@permission_required("cases.add_deadline", raise_exception=True)
def deadline_add(request, reference):
    case = get_object_or_404(Case.objects.visible_to(request.user), reference=reference)
    form = DeadlineForm(request.POST)
    if form.is_valid():
        deadline = form.save(commit=False)
        deadline.case = case
        deadline.kind = DeadlineKind.CUSTOM
        deadline.basis = f"Added by {request.user.get_full_name() or request.user.username}"
        deadline.save()
        messages.success(request, "Date added.")
    else:
        messages.error(request, "Enter a label and a date.")
    return redirect(case.get_absolute_url())


@require_POST
@login_required
@permission_required("cases.delete_deadline", raise_exception=True)
def deadline_delete(request, pk):
    deadline = _deadline_for(request, pk)
    if deadline.is_computed:
        messages.error(
            request, "Computed dates follow their rule. Mark it done, or change the rule."
        )
    else:
        deadline.delete()
        messages.success(request, "Date removed.")
    return redirect(deadline.case.get_absolute_url())


# ---------------------------------------------------------------------------
# Institutions and contacts
# ---------------------------------------------------------------------------


class InstitutionListView(RoleRequiredMixin, ListView):
    permission_required = "cases.view_institution"
    template_name = "cases/institution_list.html"
    paginate_by = 30

    def get_queryset(self):
        user = self.request.user
        visible_cases = Case.objects.visible_to(user)
        qs = Institution.objects.annotate(
            open_cases=Count(
                "cases",
                filter=Q(cases__in=visible_cases.open()),
                distinct=True,
            ),
            total_cases=Count("cases", filter=Q(cases__in=visible_cases), distinct=True),
            last_letter=Max(
                "correspondence__date",
                filter=Q(correspondence__in=Correspondence.objects.visible_to(user)),
            ),
        )
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(city__icontains=q) | Q(state__iexact=q))
        if self.request.GET.get("kind") in Institution.Kind.values:
            qs = qs.filter(kind=self.request.GET["kind"])
        order = self.request.GET.get("sort")
        if order == "active":
            return qs.order_by("-open_cases", "name")
        return qs.order_by("name")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["kinds"] = Institution.Kind.choices
        ctx["filters"] = self.request.GET
        return ctx


class InstitutionDetailView(RoleRequiredMixin, DetailView):
    permission_required = "cases.view_institution"
    model = Institution
    template_name = "cases/institution_detail.html"
    context_object_name = "institution"

    def get_context_data(self, **kwargs):
        from repatdesk.letters.models import LetterTemplate

        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        inst = self.object
        cases = Case.objects.visible_to(user).filter(institution=inst).select_related("lead")
        ctx["open_cases"] = [c for c in cases if c.is_open]
        ctx["closed_cases"] = [c for c in cases if not c.is_open]
        ctx["contacts"] = inst.contacts.all()
        ctx["timeline"] = build_timeline(user, institution=inst)
        ctx["documents"] = Document.objects.visible_to(user).filter(
            Q(institution=inst) | Q(case__institution=inst)
        )
        people: dict[tuple[str, str], dict] = {}
        for entry in ctx["timeline"]:
            if entry["type"] != "meeting":
                continue
            for attendee in entry["obj"].attendees.all():
                key = (attendee.name.casefold(), attendee.affiliation.casefold())
                row = people.setdefault(
                    key,
                    {
                        "name": attendee.name,
                        "affiliation": attendee.affiliation,
                        "role": attendee.role,
                        "meetings": 0,
                        "last": entry["when"],
                    },
                )
                row["meetings"] += 1 if attendee.present else 0
        ctx["people"] = sorted(people.values(), key=lambda p: (-p["meetings"], p["name"]))
        ctx["counts"] = {
            "letters": sum(1 for e in ctx["timeline"] if e["type"] == "letter"),
            "meetings": sum(1 for e in ctx["timeline"] if e["type"] == "meeting"),
            "decisions": sum(1 for e in ctx["timeline"] if e["type"] == "decision"),
        }
        ctx["notices"] = Notice.objects.filter(case__in=cases).order_by("-publication_date")[:10]
        ctx["templates"] = LetterTemplate.objects.filter(active=True)
        return ctx


class InstitutionCreateView(RoleRequiredMixin, CreateView):
    permission_required = "cases.add_institution"
    form_class = InstitutionForm
    template_name = "form_page.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="Add an institution", cancel_url=reverse("cases:institution_list"))
        return ctx


class InstitutionUpdateView(RoleRequiredMixin, UpdateView):
    permission_required = "cases.change_institution"
    model = Institution
    form_class = InstitutionForm
    template_name = "form_page.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"Edit {self.object.name}", cancel_url=self.object.get_absolute_url())
        return ctx


class ContactCreateView(RoleRequiredMixin, CreateView):
    permission_required = "cases.add_contact"
    form_class = ContactForm
    template_name = "form_page.html"

    def dispatch(self, request, *args, **kwargs):
        self.institution = get_object_or_404(Institution, pk=kwargs["institution"])
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.institution = self.institution
        return super().form_valid(form)

    def get_success_url(self):
        return self.institution.get_absolute_url() + "#contacts"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title=f"Add a contact at {self.institution.name}",
            cancel_url=self.institution.get_absolute_url(),
        )
        return ctx


class ContactUpdateView(RoleRequiredMixin, UpdateView):
    permission_required = "cases.change_contact"
    model = Contact
    form_class = ContactForm
    template_name = "form_page.html"

    def get_success_url(self):
        return self.object.institution.get_absolute_url() + "#contacts"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"Edit {self.object.name}", cancel_url=self.get_success_url())
        return ctx


# ---------------------------------------------------------------------------
# Correspondence, meetings, decisions
# ---------------------------------------------------------------------------


class _LinkedRecordMixin:
    """Prefill institution and case from ``?case=`` or ``?institution=``."""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        ref = self.request.GET.get("case")
        if ref:
            case = Case.objects.visible_to(self.request.user).filter(reference=ref).first()
            if case:
                initial.update(case=case.pk, institution=case.institution_id)
        if self.request.GET.get("institution"):
            initial["institution"] = self.request.GET["institution"]
        return initial

    def form_valid(self, form):
        if not form.instance.pk and hasattr(form.instance, "created_by"):
            form.instance.created_by = self.request.user
        return super().form_valid(form)

    def cancel_url(self):
        obj = getattr(self, "object", None)
        if obj is not None and obj.pk:
            return obj.get_absolute_url() if hasattr(obj, "get_absolute_url") else "/"
        ref = self.request.GET.get("case")
        if ref:
            return reverse("cases:case_detail", args=[ref])
        if self.request.GET.get("institution"):
            return reverse("cases:institution_detail", args=[self.request.GET["institution"]])
        return reverse("core:dashboard")


class CorrespondenceDetailView(RoleRequiredMixin, DetailView):
    permission_required = "cases.view_correspondence"
    template_name = "cases/correspondence_detail.html"
    context_object_name = "letter"

    def get_queryset(self):
        return Correspondence.objects.visible_to(self.request.user).select_related(
            "institution", "case", "contact", "created_by"
        )

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        _audit_restricted_view(self.request, obj, obj)
        return obj

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["documents"] = Document.objects.visible_to(self.request.user).filter(
            correspondence=self.object
        )
        return ctx


class CorrespondenceCreateView(_LinkedRecordMixin, RoleRequiredMixin, CreateView):
    permission_required = "cases.add_correspondence"
    form_class = CorrespondenceForm
    template_name = "form_page.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="Log a letter or email", cancel_url=self.cancel_url())
        return ctx


class CorrespondenceUpdateView(_LinkedRecordMixin, RoleRequiredMixin, UpdateView):
    permission_required = "cases.change_correspondence"
    form_class = CorrespondenceForm
    template_name = "form_page.html"

    def get_queryset(self):
        return Correspondence.objects.visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="Edit letter", cancel_url=self.object.get_absolute_url())
        return ctx


@login_required
@permission_required("cases.view_correspondence", raise_exception=True)
def correspondence_docx(request, pk):
    from repatdesk.letters.rendering import letter_to_docx

    letter = get_object_or_404(
        Correspondence.objects.visible_to(request.user).select_related("institution", "contact"),
        pk=pk,
    )
    recipient = []
    if letter.contact:
        recipient.append(letter.contact.name)
        if letter.contact.title:
            recipient.append(letter.contact.title)
    recipient.append(letter.institution.name)
    if letter.institution.address:
        recipient.extend(letter.institution.address.splitlines())
    data = letter_to_docx(
        office=OfficeProfile.load(),
        subject=letter.subject,
        body=letter.body,
        letter_date=letter.date or timezone.localdate(),
        recipient_lines=recipient,
    )
    audit.record(AuditEvent.Action.EXPORT, letter, details={"format": "docx"})
    filename = f"{slugify(letter.subject)[:60] or 'letter'}.docx"
    response = HttpResponse(
        data,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


class MeetingDetailView(RoleRequiredMixin, DetailView):
    permission_required = "cases.view_meeting"
    template_name = "cases/meeting_detail.html"
    context_object_name = "meeting"

    def get_queryset(self):
        return Meeting.objects.visible_to(self.request.user).select_related("institution", "case")

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        _audit_restricted_view(self.request, obj, obj)
        return obj

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx["attendees"] = self.object.attendees.all()
        ctx["decisions"] = Decision.objects.visible_to(user).filter(meeting=self.object)
        ctx["documents"] = Document.objects.visible_to(user).filter(meeting=self.object)
        return ctx


class _MeetingFormMixin(_LinkedRecordMixin):
    form_class = MeetingForm
    template_name = "form_page.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if "formset" not in ctx:
            ctx["formset"] = AttendeeFormSet(instance=getattr(self, "object", None) or Meeting())
        ctx["formset_title"] = "Attendees"
        return ctx

    def post(self, request, *args, **kwargs):
        self.object = self.get_object() if self.kwargs.get("pk") else None
        form = self.get_form()
        formset = AttendeeFormSet(request.POST, instance=self.object or Meeting())
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                if not form.instance.pk:
                    form.instance.created_by = request.user
                self.object = form.save()
                formset.instance = self.object
                formset.save()
            messages.success(request, "Meeting saved.")
            return redirect(self.object.get_absolute_url())
        return self.render_to_response(self.get_context_data(form=form, formset=formset))


class MeetingCreateView(_MeetingFormMixin, RoleRequiredMixin, CreateView):
    permission_required = "cases.add_meeting"

    def get_initial(self):
        initial = super().get_initial()
        initial.setdefault(
            "starts_at", timezone.localtime().replace(minute=0, second=0, microsecond=0)
        )
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="Record a meeting", cancel_url=self.cancel_url())
        return ctx


class MeetingUpdateView(_MeetingFormMixin, RoleRequiredMixin, UpdateView):
    permission_required = "cases.change_meeting"

    def get_queryset(self):
        return Meeting.objects.visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"Edit {self.object.title}", cancel_url=self.object.get_absolute_url())
        return ctx


class DecisionCreateView(_LinkedRecordMixin, RoleRequiredMixin, CreateView):
    permission_required = "cases.add_decision"
    form_class = DecisionForm
    template_name = "form_page.html"

    def get_initial(self):
        initial = super().get_initial()
        meeting_id = self.request.GET.get("meeting")
        if meeting_id:
            meeting = Meeting.objects.visible_to(self.request.user).filter(pk=meeting_id).first()
            if meeting:
                initial.update(
                    meeting=meeting.pk,
                    institution=meeting.institution_id,
                    case=meeting.case_id,
                    decided_on=timezone.localtime(meeting.starts_at).date(),
                )
        return initial

    def get_success_url(self):
        return self._target_url()

    def _target_url(self):
        decision = self.object
        if decision.case_id:
            return decision.case.get_absolute_url() + "#timeline"
        return decision.institution.get_absolute_url() + "#timeline"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="Record a decision", cancel_url=self.cancel_url())
        return ctx


class DecisionUpdateView(_LinkedRecordMixin, RoleRequiredMixin, UpdateView):
    permission_required = "cases.change_decision"
    form_class = DecisionForm
    template_name = "form_page.html"

    def get_queryset(self):
        return Decision.objects.visible_to(self.request.user)

    def get_success_url(self):
        if self.object.case_id:
            return self.object.case.get_absolute_url() + "#timeline"
        return self.object.institution.get_absolute_url() + "#timeline"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="Edit decision", cancel_url=self.get_success_url())
        return ctx


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------


def _document_links(request) -> tuple[dict, str]:
    """Resolve what an upload attaches to, checking the user can see it."""
    user = request.user
    params = request.GET if request.method == "GET" else request.POST
    links: dict = {}
    back = reverse("core:dashboard")
    if params.get("case"):
        case = get_object_or_404(Case.objects.visible_to(user), reference=params["case"])
        links.update(case=case, institution=case.institution)
        back = case.get_absolute_url()
    if params.get("correspondence"):
        letter = get_object_or_404(
            Correspondence.objects.visible_to(user), pk=params["correspondence"]
        )
        links.update(correspondence=letter, institution=letter.institution)
        links.setdefault("case", letter.case)
        back = letter.get_absolute_url()
    if params.get("meeting"):
        meeting = get_object_or_404(Meeting.objects.visible_to(user), pk=params["meeting"])
        links.update(meeting=meeting, institution=meeting.institution)
        links.setdefault("case", meeting.case)
        back = meeting.get_absolute_url()
    if params.get("institution") and "institution" not in links:
        institution = get_object_or_404(Institution, pk=params["institution"])
        links["institution"] = institution
        back = institution.get_absolute_url()
    if not links:
        raise Http404("Choose what this document belongs to.")
    return links, back


@login_required
@permission_required("cases.add_document", raise_exception=True)
def document_upload(request):
    links, back = _document_links(request)
    if request.method == "POST":
        form = DocumentUploadForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            try:
                store_document(
                    form.cleaned_data["file"],
                    title=form.cleaned_data["title"],
                    user=request.user,
                    protocols=form.cleaned_data["protocols"],
                    description=form.cleaned_data["description"],
                    **links,
                )
            except ValidationError as exc:
                form.add_error("file", exc)
            else:
                messages.success(request, "Document encrypted and stored.")
                return redirect(back)
    else:
        form = DocumentUploadForm(user=request.user)
    target = (
        links.get("correspondence")
        or links.get("meeting")
        or links.get("case")
        or links.get("institution")
    )
    return render(
        request,
        "form_page.html",
        {
            "form": form,
            "title": "Upload a document",
            "subtitle": f"Attached to {target}. The file is encrypted before it is stored.",
            "cancel_url": back,
            "multipart": True,
            "submit_label": "Encrypt and upload",
        },
    )


@login_required
@permission_required("cases.view_document", raise_exception=True)
def document_download(request, pk):
    document = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    try:
        data = crypto.decrypt_file(document.storage_name)
    except FileNotFoundError as exc:
        raise Http404("The encrypted file is missing from storage.") from exc
    except crypto.InvalidToken as exc:
        raise PermissionDenied("This file cannot be decrypted with the configured keys.") from exc
    audit.record(AuditEvent.Action.DOWNLOAD, document)
    response = HttpResponse(data, content_type=document.content_type)
    safe_name = document.original_filename.replace('"', "").replace("\n", " ")
    response["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_POST
@login_required
@permission_required("cases.delete_document", raise_exception=True)
def document_delete(request, pk):
    document = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    back = safe_next(request, reverse("core:dashboard"))
    document.delete()
    messages.success(request, "Document deleted.")
    return redirect(back)
