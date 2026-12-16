"""Forms for cases and the records attached to them."""

from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model
from django.forms import inlineformset_factory

from repatdesk.cases.models import (
    Attendee,
    Case,
    Contact,
    Correspondence,
    Deadline,
    Decision,
    Institution,
    Meeting,
)
from repatdesk.cases.services import max_upload_bytes
from repatdesk.core.forms import DateInput, DateTimeInput, ProtocolField, UserAwareForm


def _visible_cases(user):
    return Case.objects.visible_to(user).select_related("institution").order_by("-opened_on")


class CaseForm(UserAwareForm):
    protocols = ProtocolField()

    class Meta:
        model = Case
        fields = [
            "title",
            "institution",
            "kind",
            "status",
            "priority",
            "lead",
            "ancestors_count",
            "funerary_objects_count",
            "notice_submitted_on",
            "opened_on",
            "closed_on",
            "summary",
            "protocols",
        ]
        widgets = {
            "summary": forms.Textarea(attrs={"rows": 6}),
            "notice_submitted_on": DateInput(),
            "opened_on": DateInput(),
            "closed_on": DateInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lead"].queryset = (
            get_user_model().objects.filter(is_active=True).order_by("first_name", "username")
        )
        self.fields["lead"].label_from_instance = lambda u: u.get_full_name() or u.username

    def clean(self):
        data = super().clean()
        opened, closed = data.get("opened_on"), data.get("closed_on")
        if opened and closed and closed < opened:
            self.add_error("closed_on", "A case cannot close before it opened.")
        return data


class InstitutionForm(forms.ModelForm):
    website = forms.URLField(required=False, assume_scheme="https")
    aliases_text = forms.CharField(
        label="Other names",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text="One per line. Notices under these names are filed with this institution.",
    )

    class Meta:
        model = Institution
        fields = ["name", "kind", "city", "state", "address", "website", "notes"]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3}),
            "notes": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aliases_text"].initial = "\n".join(self.instance.aliases or [])

    def clean_state(self):
        return (self.cleaned_data.get("state") or "").upper()

    def clean_name(self):
        from repatdesk.cases.models import normalize_name

        name = self.cleaned_data["name"].strip()
        clash = Institution.objects.filter(normalized_name=normalize_name(name)).exclude(
            pk=self.instance.pk
        )
        if clash.exists():
            raise forms.ValidationError("An institution with this name already exists.")
        return name

    def save(self, commit=True):
        self.instance.aliases = [
            line.strip()
            for line in (self.cleaned_data.get("aliases_text") or "").splitlines()
            if line.strip()
        ]
        return super().save(commit=commit)


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        fields = ["name", "title", "email", "phone", "is_primary", "active", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class CorrespondenceForm(UserAwareForm):
    protocols = ProtocolField()

    class Meta:
        model = Correspondence
        fields = [
            "institution",
            "case",
            "direction",
            "kind",
            "status",
            "method",
            "date",
            "contact",
            "subject",
            "body",
            "protocols",
        ]
        widgets = {"date": DateInput(), "body": forms.Textarea(attrs={"rows": 16})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["case"].queryset = _visible_cases(self.user)
        self.fields["contact"].queryset = Contact.objects.select_related("institution")

    def clean(self):
        data = super().clean()
        status, date = data.get("status"), data.get("date")
        if status in (Correspondence.Status.SENT, Correspondence.Status.RECEIVED) and not date:
            self.add_error("date", "Enter the date it was sent or received.")
        case, institution = data.get("case"), data.get("institution")
        if case and institution and case.institution_id != institution.pk:
            self.add_error("case", "This case belongs to a different institution.")
        contact = data.get("contact")
        if contact and institution and contact.institution_id != institution.pk:
            self.add_error("contact", "This contact belongs to a different institution.")
        return data


class MeetingForm(UserAwareForm):
    protocols = ProtocolField()

    class Meta:
        model = Meeting
        fields = [
            "title",
            "institution",
            "case",
            "kind",
            "starts_at",
            "ends_at",
            "location",
            "agenda",
            "notes",
            "protocols",
        ]
        widgets = {
            "starts_at": DateTimeInput(),
            "ends_at": DateTimeInput(),
            "agenda": forms.Textarea(attrs={"rows": 4}),
            "notes": forms.Textarea(attrs={"rows": 8}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["case"].queryset = _visible_cases(self.user)

    def clean(self):
        data = super().clean()
        starts, ends = data.get("starts_at"), data.get("ends_at")
        if starts and ends and ends < starts:
            self.add_error("ends_at", "The meeting cannot end before it starts.")
        case, institution = data.get("case"), data.get("institution")
        if case and institution and case.institution_id != institution.pk:
            self.add_error("case", "This case belongs to a different institution.")
        return data


class AttendeeForm(forms.ModelForm):
    class Meta:
        model = Attendee
        fields = ["name", "affiliation", "role", "present"]

    def has_changed(self):
        # A new row with no name is an unused blank row, whatever its checkbox says.
        if not self.instance.pk and not (self.data.get(self.add_prefix("name")) or "").strip():
            return False
        return super().has_changed()


AttendeeFormSet = inlineformset_factory(
    Meeting,
    Attendee,
    form=AttendeeForm,
    extra=3,
    can_delete=True,
)


class DecisionForm(UserAwareForm):
    protocols = ProtocolField()

    class Meta:
        model = Decision
        fields = [
            "summary",
            "institution",
            "case",
            "meeting",
            "decided_on",
            "outcome",
            "decided_by",
            "details",
            "protocols",
        ]
        widgets = {"decided_on": DateInput(), "details": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["case"].queryset = _visible_cases(self.user)
        self.fields["meeting"].queryset = Meeting.objects.visible_to(self.user).order_by(
            "-starts_at"
        )

    def clean(self):
        data = super().clean()
        case, institution = data.get("case"), data.get("institution")
        if case and institution and case.institution_id != institution.pk:
            self.add_error("case", "This case belongs to a different institution.")
        return data


class DocumentUploadForm(forms.Form):
    file = forms.FileField()
    title = forms.CharField(max_length=255, required=False)
    description = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False)
    protocols = ProtocolField()

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from repatdesk.core.models import AccessProtocol

        self.fields["protocols"].queryset = AccessProtocol.objects.filter(members=user)

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if upload.size > max_upload_bytes():
            raise forms.ValidationError(
                f"Files must be smaller than {max_upload_bytes() // (1024 * 1024)} MB."
            )
        return upload


class DeadlineForm(forms.ModelForm):
    class Meta:
        model = Deadline
        fields = ["label", "due_date", "note"]
        widgets = {"due_date": DateInput()}
