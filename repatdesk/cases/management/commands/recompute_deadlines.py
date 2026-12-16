from django.core.management.base import BaseCommand

from repatdesk.cases.deadlines import recompute_case_deadlines
from repatdesk.cases.models import Case


class Command(BaseCommand):
    help = "Recompute the dates on every case from the current deadline rules."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="Include closed cases.")

    def handle(self, *args, **options):
        cases = Case.objects.all() if options["all"] else Case.objects.open()
        count = 0
        for case in cases.iterator():
            recompute_case_deadlines(case)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Recomputed dates on {count} cases."))
