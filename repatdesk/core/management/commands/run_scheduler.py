"""A tiny scheduler so self-hosting needs no cron, Redis or Celery.

Runs in its own container (see docker-compose.yml). Once a day, at
``REPATDESK_SYNC_HOUR`` local time, it pulls new notices from the Federal
Register, then sends the optional email digest. It also syncs on start-up
when the last successful sync is more than a day old, so a server that was
off for a while catches up.
"""

from __future__ import annotations

import logging
import signal
import time
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from repatdesk.core.models import OfficeProfile
from repatdesk.notices.models import SyncRun

logger = logging.getLogger("repatdesk.scheduler")


RETRY_AFTER = timedelta(hours=1)


def sync_is_due(now=None) -> bool:
    now = timezone.localtime(now or timezone.now())
    last_attempt = SyncRun.objects.order_by("-started_at").first()
    if (
        last_attempt is not None
        and last_attempt.status != SyncRun.Status.SUCCESS
        and now - last_attempt.started_at < RETRY_AFTER
    ):
        return False  # back off after a failure instead of hammering the API
    last = SyncRun.objects.filter(status=SyncRun.Status.SUCCESS).order_by("-started_at").first()
    if last is None:
        return True
    last_local = timezone.localtime(last.started_at)
    if now - last_local > timedelta(hours=26):
        return True
    return now.hour >= settings.REPATDESK_SYNC_HOUR and last_local.date() < now.date()


def run_due_jobs(now=None) -> list[str]:
    from repatdesk.core.digest import send_digests
    from repatdesk.notices.sync import sync_notices

    ran: list[str] = []
    profile = OfficeProfile.load()
    if profile.sync_enabled and sync_is_due(now):
        run = sync_notices(trigger="schedule")
        ran.append(f"sync:{run.status}")
        if settings.REPATDESK_DIGEST_ENABLED:
            ran.append(f"digest:{send_digests()}")
    return ran


class Command(BaseCommand):
    help = "Run the daily Federal Register sync and digest on a schedule."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run due jobs once and exit.")
        parser.add_argument("--interval", type=int, default=300, help="Seconds between checks.")

    def handle(self, *args, **options):
        if options["once"]:
            self.stdout.write(", ".join(run_due_jobs()) or "Nothing due.")
            return
        self._stop = False
        signal.signal(signal.SIGTERM, self._handle_stop)
        signal.signal(signal.SIGINT, self._handle_stop)
        logger.info(
            "Scheduler started; daily sync at %02d:00 %s",
            settings.REPATDESK_SYNC_HOUR,
            settings.TIME_ZONE,
        )
        while not self._stop:
            close_old_connections()
            try:
                ran = run_due_jobs()
                if ran:
                    logger.info("Ran %s", ", ".join(ran))
            except Exception:
                logger.exception("Scheduled job failed; will retry at the next check")
            for _ in range(options["interval"]):
                if self._stop:
                    break
                time.sleep(1)
        logger.info("Scheduler stopped")

    def _handle_stop(self, *args):
        self._stop = True
