from django.core.management.base import BaseCommand

from repatdesk.cases.crypto import generate_key


class Command(BaseCommand):
    help = "Print a new key for REPATDESK_ENCRYPTION_KEYS. Store it somewhere safe and offline."
    # Works before the server is fully configured.
    requires_system_checks = []

    def handle(self, *args, **options):
        self.stdout.write(generate_key())
