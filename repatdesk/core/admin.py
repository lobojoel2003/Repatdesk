from django.contrib import admin

from repatdesk.core.models import AccessProtocol, AuditEvent, OfficeProfile, WatchTerm


class ProtocolFilteredAdmin(admin.ModelAdmin):
    """Admin that respects access protocols, like the rest of the app."""

    def get_queryset(self, request):
        return super().get_queryset(request).visible_to(request.user)


@admin.register(OfficeProfile)
class OfficeProfileAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not OfficeProfile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WatchTerm)
class WatchTermAdmin(admin.ModelAdmin):
    list_display = ("term", "category", "active", "notes")
    list_filter = ("category", "active")
    search_fields = ("term", "notes")


@admin.register(AccessProtocol)
class AccessProtocolAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    filter_horizontal = ("members",)


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "username", "action", "object_type", "object_repr", "ip_address")
    list_filter = ("action", "object_type")
    search_fields = ("username", "object_repr")
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
