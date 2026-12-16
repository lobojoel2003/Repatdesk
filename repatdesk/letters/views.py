"""Compose letters from templates and manage the templates."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from repatdesk.cases.models import Case, Contact, Correspondence, Institution
from repatdesk.core.models import OfficeProfile
from repatdesk.core.permissions import CoordinatorRequiredMixin, RoleRequiredMixin
from repatdesk.letters.forms import ComposeForm, LetterTemplateForm
from repatdesk.letters.models import LetterTemplate
from repatdesk.letters.rendering import (
    PLACEHOLDERS,
    LetterRenderError,
    build_context,
)
from repatdesk.letters.rendering import render as render_letter


@login_required
@permission_required("cases.add_correspondence", raise_exception=True)
def compose(request):
    user = request.user
    templates = LetterTemplate.objects.filter(active=True)
    params = request.POST if request.method == "POST" else request.GET
    template = templates.filter(slug=params.get("template")).first() or templates.first()
    case = None
    if params.get("case"):
        case = get_object_or_404(Case.objects.visible_to(user), reference=params["case"])
    institution = case.institution if case else None
    if institution is None and params.get("institution"):
        institution = get_object_or_404(Institution, pk=params["institution"])
    contact = None
    if params.get("contact"):
        contact = Contact.objects.filter(pk=params["contact"]).first()

    if request.method == "POST" and "save" in request.POST:
        form = ComposeForm(request.POST, user=user)
        if form.is_valid():
            data = form.cleaned_data
            letter = Correspondence.objects.create(
                institution=data["institution"],
                case=data["case"],
                contact=data["contact"],
                direction=Correspondence.Direction.OUTGOING,
                kind=data["template"].kind,
                status=data["status"],
                method=data["method"],
                date=data["date"],
                subject=data["subject"],
                body=data["body"],
                template_slug=data["template"].slug,
                created_by=user,
            )
            if letter.case_id:
                letter.protocols.set(letter.case.protocols.all())
            messages.success(
                request,
                "Letter saved."
                + (
                    " Dates that depend on it were added to the case."
                    if letter.case_id and letter.status == "sent"
                    else ""
                ),
            )
            return redirect(letter)
    else:
        office = OfficeProfile.load()
        subject = body = ""
        error = None
        if template:
            context = build_context(
                office=office, institution=institution, case=case, contact=contact
            )
            try:
                subject = render_letter(template.subject, context)
                body = render_letter(template.body, context)
            except LetterRenderError as exc:
                error = str(exc)
        if error:
            messages.error(request, f"The template has an error: {error}")
        form = ComposeForm(
            user=user,
            initial={
                "template": template.slug if template else None,
                "institution": institution.pk if institution else None,
                "case": case.reference if case else None,
                "contact": contact.pk if contact else None,
                "subject": subject,
                "body": body,
            },
        )
    return render(
        request,
        "letters/compose.html",
        {
            "form": form,
            "templates": templates,
            "template": template,
            "case": case,
            "institution": institution,
            "contacts": institution.contacts.filter(active=True) if institution else [],
            "office": OfficeProfile.load(),
        },
    )


class TemplateListView(RoleRequiredMixin, ListView):
    permission_required = "letters.view_lettertemplate"
    model = LetterTemplate
    template_name = "letters/template_list.html"
    context_object_name = "templates"


class TemplateCreateView(CoordinatorRequiredMixin, CreateView):
    model = LetterTemplate
    form_class = LetterTemplateForm
    template_name = "letters/template_form.html"
    success_url = reverse_lazy("letters:template_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title="New letter template",
            placeholders=PLACEHOLDERS,
            cancel_url=reverse("letters:template_list"),
        )
        return ctx


class TemplateUpdateView(CoordinatorRequiredMixin, UpdateView):
    model = LetterTemplate
    form_class = LetterTemplateForm
    template_name = "letters/template_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("letters:template_list")

    def form_valid(self, form):
        messages.success(self.request, "Template saved.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title=f"Edit “{self.object.name}”",
            placeholders=PLACEHOLDERS,
            cancel_url=reverse("letters:template_list"),
        )
        return ctx
