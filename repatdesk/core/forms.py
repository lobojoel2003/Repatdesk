"""Shared form helpers and office settings forms."""

from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model

from repatdesk.core.models import AccessProtocol, OfficeProfile, WatchTerm


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m-%d")


class DateTimeInput(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m-%dT%H:%M")


class ProtocolField(forms.ModelMultipleChoiceField):
    def __init__(self, **kwargs):
        kwargs.setdefault("queryset", AccessProtocol.objects.none())
        kwargs.setdefault("required", False)
        kwargs.setdefault("widget", forms.CheckboxSelectMultiple)
        kwargs.setdefault(
            "help_text",
            "Only people holding every checked protocol will see this record. "
            "You can only apply protocols you hold.",
        )
        super().__init__(**kwargs)


class UserAwareForm(forms.ModelForm):
    """ModelForm that knows who is editing, for protocol choices."""

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        field = self.fields.get("protocols")
        if field is not None:
            held = (
                AccessProtocol.objects.filter(members=user)
                if user
                else AccessProtocol.objects.none()
            )
            if self.instance.pk:
                # Keep protocols already on the record selectable so saving does not drop them.
                held = AccessProtocol.objects.filter(
                    pk__in=list(held.values_list("pk", flat=True))
                    + list(self.instance.protocols.values_list("pk", flat=True))
                )
            field.queryset = held
            if not held.exists():
                field.help_text = (
                    "You do not hold any access protocols yet; a coordinator can grant them."
                )


class OfficeProfileForm(forms.ModelForm):
    website = forms.URLField(required=False, assume_scheme="https")

    class Meta:
        model = OfficeProfile
        fields = [
            "tribe_name",
            "office_name",
            "address",
            "phone",
            "email",
            "website",
            "signatory_name",
            "signatory_title",
            "auto_open_cases",
            "sync_enabled",
        ]
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}


class WatchTermForm(forms.ModelForm):
    class Meta:
        model = WatchTerm
        fields = ["term", "category", "notes"]
        widgets = {
            "term": forms.TextInput(attrs={"placeholder": "e.g. a tribal name, county or river"}),
            "notes": forms.TextInput(attrs={"placeholder": "Optional note"}),
        }

    def clean_term(self):
        term = " ".join((self.cleaned_data.get("term") or "").split())
        if len(term) < 3:
            raise forms.ValidationError("Use at least three characters to avoid false matches.")
        return term


class AccessProtocolForm(forms.ModelForm):
    members = forms.ModelMultipleChoiceField(
        queryset=get_user_model().objects.filter(is_active=True).order_by("username"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = AccessProtocol
        fields = ["name", "description", "members"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
