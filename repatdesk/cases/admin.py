from django.contrib import admin

from repatdesk.cases.models import (
    Attendee,
    Case,
    Contact,
    Correspondence,
    Deadline,
    DeadlineRule,
    Decision,
    Document,
    Institution,
    Meeting,
)
from repatdesk.core.admin import ProtocolFilteredAdmin


class ContactInline(admin.TabularInline):
    model = Contact
    extra = 0


@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "city", "state")
    list_filter = ("kind", "state")
    search_fields = ("name", "city", "aliases")
    inlines = [ContactInline]


class DeadlineInline(admin.TabularInline):
    model = Deadline
    extra = 0
    fields = ("label", "due_date", "kind", "is_computed", "completed_at")
    readonly_fields = ("is_computed",)


@admin.register(Case)
class CaseAdmin(ProtocolFilteredAdmin):
    list_display = ("reference", "title", "institution", "status", "kind", "opened_on")
    list_filter = ("status", "kind", "priority")
    search_fields = ("reference", "title", "institution__name")
    autocomplete_fields = ("institution",)
    filter_horizontal = ("protocols",)
    inlines = [DeadlineInline]


@admin.register(Deadline)
class DeadlineAdmin(ProtocolFilteredAdmin):
    list_display = ("due_date", "label", "case", "kind", "is_computed", "completed_at")
    list_filter = ("kind", "is_computed")
    search_fields = ("label", "case__reference")


@admin.register(DeadlineRule)
class DeadlineRuleAdmin(admin.ModelAdmin):
    list_display = ("label", "anchor", "offset_days", "kind", "active", "sort_order")
    list_filter = ("kind", "anchor", "active")
    list_editable = ("offset_days", "active")


@admin.register(Correspondence)
class CorrespondenceAdmin(ProtocolFilteredAdmin):
    list_display = ("subject", "institution", "case", "direction", "kind", "status", "date")
    list_filter = ("direction", "kind", "status")
    search_fields = ("subject", "institution__name")
    filter_horizontal = ("protocols",)


class AttendeeInline(admin.TabularInline):
    model = Attendee
    extra = 0


@admin.register(Meeting)
class MeetingAdmin(ProtocolFilteredAdmin):
    list_display = ("title", "institution", "case", "kind", "starts_at")
    list_filter = ("kind",)
    search_fields = ("title", "institution__name")
    filter_horizontal = ("protocols",)
    inlines = [AttendeeInline]


@admin.register(Decision)
class DecisionAdmin(ProtocolFilteredAdmin):
    list_display = ("summary", "institution", "case", "outcome", "decided_on")
    list_filter = ("outcome",)
    filter_horizontal = ("protocols",)


@admin.register(Document)
class DocumentAdmin(ProtocolFilteredAdmin):
    list_display = ("title", "original_filename", "case", "size", "uploaded_at")
    readonly_fields = ("original_filename", "content_type", "size", "sha256", "storage_name")
    filter_horizontal = ("protocols",)

    def has_add_permission(self, request):
        # Uploads must go through the app so files are encrypted.
        return False
