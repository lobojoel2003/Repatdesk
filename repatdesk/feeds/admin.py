from django.contrib import admin

from repatdesk.feeds.models import CalendarToken


@admin.register(CalendarToken)
class CalendarTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at", "last_used_at")
    exclude = ("token",)
