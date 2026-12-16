from __future__ import annotations

from django import forms

from repatdesk.cases.models import Case, Contact, Correspondence, Institution
from repatdesk.core.forms import DateInput
from repatdesk.letters.models import LetterTemplate
from repatdesk.letters.rendering import LetterRenderError, validate_template


class ComposeForm(forms.Form):
    """Edit a rendered template before saving it as correspondence."""

    template = forms.ModelChoiceField(
        queryset=LetterTemplate.objects.filter(active=True), to_field_name="slug"
    )
    institution = forms.ModelChoiceField(queryset=Institution.objects.all())
    case = forms.ModelChoiceField(
        queryset=Case.objects.none(), required=False, to_field_name="reference"
    )
    contact = forms.ModelChoiceField(queryset=Contact.objects.none(), required=False)
    subject = forms.CharField(max_length=500)
    body = forms.CharField(widget=forms.Textarea(attrs={"rows": 24, "class": "letter-body"}))
    status = forms.ChoiceField(
        choices=[
            (Correspondence.Status.DRAFT, "Save as a draft"),
            (Correspondence.Status.SENT, "Record as sent"),
        ],
        initial=Correspondence.Status.DRAFT,
    )
    date = forms.DateField(required=False, widget=DateInput(), help_text="Date sent.")
    method = forms.ChoiceField(choices=Correspondence.Method.choices, initial="email")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["case"].queryset = Case.objects.visible_to(user).select_related("institution")
        self.fields["contact"].queryset = Contact.objects.filter(active=True).select_related(
            "institution"
        )

    def clean(self):
        data = super().clean()
        if data.get("status") == Correspondence.Status.SENT and not data.get("date"):
            self.add_error("date", "Enter the date the letter was sent.")
        case, institution = data.get("case"), data.get("institution")
        if case and institution and case.institution_id != institution.pk:
            self.add_error("case", "This case belongs to a different institution.")
        contact = data.get("contact")
        if contact and institution and contact.institution_id != institution.pk:
            self.add_error("contact", "This contact belongs to a different institution.")
        return data


class LetterTemplateForm(forms.ModelForm):
    class Meta:
        model = LetterTemplate
        fields = ["name", "slug", "kind", "description", "subject", "body", "active", "sort_order"]
        widgets = {"body": forms.Textarea(attrs={"rows": 24, "class": "letter-body"})}

    def _validate(self, field):
        value = self.cleaned_data.get(field) or ""
        try:
            validate_template(value)
        except LetterRenderError as exc:
            raise forms.ValidationError(f"Template error: {exc}") from exc
        return value

    def clean_subject(self):
        return self._validate("subject")

    def clean_body(self):
        return self._validate("body")
