from django.core.management.base import BaseCommand

from repatdesk.core.digest import send_digests


class Command(BaseCommand):
    help = "Email each staff member a short list of overdue and upcoming dates."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=None)

    def handle(self, *args, **options):
        sent = send_digests(days=options["days"])
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} digests."))
