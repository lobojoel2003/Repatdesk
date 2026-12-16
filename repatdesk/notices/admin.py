from django.contrib import admin

from repatdesk.notices.models import Notice, SyncRun


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = (
        "document_number",
        "publication_date",
        "notice_type",
        "match_level",
        "triage_status",
        "institution_name",
    )
    list_filter = ("notice_type", "match_level", "triage_status", "is_correction")
    search_fields = ("document_number", "title", "institution_name")
    date_hierarchy = "publication_date"
    raw_id_fields = ("case",)
    exclude = ("raw",)


@admin.register(SyncRun)
class SyncRunAdmin(admin.ModelAdmin):
    list_display = (
        "started_at",
        "status",
        "trigger",
        "fetched",
        "created",
        "matched",
        "cases_opened",
    )
    list_filter = ("status", "trigger")
