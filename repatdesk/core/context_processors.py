"""Template context shared by every page."""

from __future__ import annotations

from repatdesk.buildinfo import get_build_info


def repatdesk(request):
    from repatdesk.core.models import OfficeProfile

    context = {"build": get_build_info()}
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        from django.utils import timezone

        from repatdesk.cases.models import Deadline
        from repatdesk.notices.models import Notice

        today = timezone.localdate()
        context["office"] = OfficeProfile.load()
        context["nav_inbox_count"] = Notice.objects.inbox().count()
        context["nav_overdue_count"] = (
            Deadline.objects.visible_to(user).on_open_cases().overdue(today).count()
        )
        context["is_coordinator"] = (
            user.is_superuser or user.groups.filter(name="Coordinators").exists()
        )
    return context
