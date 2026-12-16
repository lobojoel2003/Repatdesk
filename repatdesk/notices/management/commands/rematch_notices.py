from django.core.management.base import BaseCommand

from repatdesk.notices.sync import rematch_all


class Command(BaseCommand):
    help = "Re-run tribe and area matching on every stored notice."

    def handle(self, *args, **options):
        changed = rematch_all()
        self.stdout.write(self.style.SUCCESS(f"Matching re-run; {changed} notices changed level."))
