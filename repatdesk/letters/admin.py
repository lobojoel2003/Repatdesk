from django.contrib import admin

from repatdesk.letters.models import LetterTemplate


@admin.register(LetterTemplate)
class LetterTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "kind", "is_builtin", "active", "sort_order")
    list_filter = ("kind", "is_builtin", "active")
    prepopulated_fields = {"slug": ("name",)}
