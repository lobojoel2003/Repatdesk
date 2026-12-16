from django.core.management.base import BaseCommand, CommandError

from repatdesk.cases import crypto
from repatdesk.cases.models import Document


class Command(BaseCommand):
    help = (
        "Re-encrypt every stored document with the first key in REPATDESK_ENCRYPTION_KEYS. "
        "Run after adding a new key at the front of the list; then the old key can be removed."
    )

    def handle(self, *args, **options):
        done, failed = 0, []
        for document in Document.objects.all().iterator():
            try:
                crypto.rotate_file(document.storage_name)
                done += 1
            except FileNotFoundError:
                failed.append(f"{document.pk} (file missing)")
            except crypto.InvalidToken:
                failed.append(f"{document.pk} (no configured key can decrypt it)")
        self.stdout.write(self.style.SUCCESS(f"Re-encrypted {done} documents."))
        if failed:
            raise CommandError("Could not rotate: " + ", ".join(failed))
