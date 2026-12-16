"""Template helpers for dates, statuses and navigation."""

from __future__ import annotations

from datetime import date

from django import template
from django.utils import timezone

register = template.Library()


@register.filter
def days_left(value: date | None) -> str:
    """'today', 'tomorrow', 'in 5 days', '3 days overdue'."""
    if not value:
        return ""
    delta = (value - timezone.localdate()).days
    if delta == 0:
        return "today"
    if delta == 1:
        return "tomorrow"
    if delta == -1:
        return "1 day overdue"
    if delta < 0:
        return f"{-delta} days overdue"
    if delta < 60:
        return f"in {delta} days"
    return f"in {round(delta / 30)} months"


@register.filter
def days_since(value: date | None) -> str:
    if not value:
        return ""
    delta = (timezone.localdate() - value).days
    if delta == 0:
        return "today"
    if delta == 1:
        return "yesterday"
    return f"{delta} days ago"


@register.filter
def initials(user) -> str:
    if not getattr(user, "is_authenticated", False):
        return ""
    name = (user.get_full_name() or user.get_username()).split()
    return "".join(part[0] for part in name[:2]).upper()


@register.filter
def display_name(user) -> str:
    if not user or not getattr(user, "is_authenticated", True):
        return ""
    return user.get_full_name() or user.get_username()


@register.simple_tag(takes_context=True)
def nav_active(context, *prefixes: str) -> str:
    path = context["request"].path
    for prefix in prefixes:
        if (prefix == "/" and path == "/") or (prefix != "/" and path.startswith(prefix)):
            return "active"
    return ""


@register.simple_tag(takes_context=True)
def query_with(context, **kwargs) -> str:
    """Current query string with some parameters replaced (for filters and pagination)."""
    params = context["request"].GET.copy()
    for key, value in kwargs.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    params.pop("page", None) if "page" not in kwargs else None
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else "?"


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def filesize(num: int) -> str:
    size = float(num or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


@register.filter
def headline(value: str):
    """Escape a search headline, then turn its sentinel markers into <mark> tags."""
    from django.utils.html import escape
    from django.utils.safestring import mark_safe

    text = escape(value or "")
    return mark_safe(text.replace("\u0002", "<mark>").replace("\u0003", "</mark>"))  # noqa: S308


@register.filter
def mark_term(text: str, term: str):
    """Escape ``text`` and highlight ``term`` in it."""
    from repatdesk.notices.matching import highlight

    return highlight(text or "", [term] if term else [])


@register.inclusion_tag("includes/icon.html")
def icon(name: str, extra: str = ""):
    return {"name": name, "extra": extra}
