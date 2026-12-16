from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from repatdesk.core.models import OfficeProfile
from repatdesk.feeds.ics import build_calendar
from repatdesk.feeds.models import CalendarToken


@login_required
def feed_settings(request):
    token, _ = CalendarToken.objects.get_or_create(user=request.user)
    url = request.build_absolute_uri(reverse("feeds:ics", args=[token.token]))
    return render(request, "feeds/settings.html", {"token": token, "feed_url": url})


@require_POST
@login_required
def feed_regenerate(request):
    token, _ = CalendarToken.objects.get_or_create(user=request.user)
    token.regenerate()
    messages.success(request, "New calendar link created. The old link no longer works.")
    return redirect("feeds:settings")


def feed_ics(request, token):
    record = (
        CalendarToken.objects.select_related("user")
        .filter(token=token, user__is_active=True)
        .first()
    )
    if record is None:
        raise Http404
    record.last_used_at = timezone.now()
    record.save(update_fields=["last_used_at"])
    base_url = request.build_absolute_uri("/").rstrip("/")
    body = build_calendar(record.user, base_url, OfficeProfile.load().office_name)
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = 'inline; filename="repatdesk.ics"'
    response["Cache-Control"] = "private, max-age=900"
    return response
