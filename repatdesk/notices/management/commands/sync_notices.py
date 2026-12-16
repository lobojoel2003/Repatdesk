from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from repatdesk.notices.models import SyncRun
from repatdesk.notices.sync import sync_notices


class Command(BaseCommand):
    help = "Pull NAGPRA notices from the Federal Register, match them and open cases."

    def add_arguments(self, parser):
        parser.add_argument("--since", help="First publication date to fetch (YYYY-MM-DD).")
        parser.add_argument("--until", help="Last publication date to fetch (YYYY-MM-DD).")
        parser.add_argument("--days", type=int, help="Fetch the last N days instead of --since.")

    def handle(self, *args, **options):
        try:
            since = date.fromisoformat(options["since"]) if options["since"] else None
            until = date.fromisoformat(options["until"]) if options["until"] else None
        except ValueError as exc:
            raise CommandError(f"Dates must be YYYY-MM-DD: {exc}") from exc
        if options["days"]:
            since = timezone.localdate() - timedelta(days=options["days"])
        run = sync_notices(since=since, until=until, trigger="command")
        summary = (
            f"since {run.since}: fetched {run.fetched}, new {run.created}, updated {run.updated}, "
            f"matched {run.matched}, cases opened {run.cases_opened}"
        )
        if run.status != SyncRun.Status.SUCCESS:
            raise CommandError(f"Sync failed ({summary}): {run.error}")
        self.stdout.write(self.style.SUCCESS(f"Sync complete {summary}"))
