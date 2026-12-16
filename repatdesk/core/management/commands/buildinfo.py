import json

from django.core.management.base import BaseCommand

from repatdesk.buildinfo import get_build_info


class Command(BaseCommand):
    help = "Show the Repatdesk version, build number and commit."
    # Works before the server is fully configured.
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true")

    def handle(self, *args, **options):
        info = get_build_info()
        if options["json"]:
            self.stdout.write(json.dumps(info.as_dict()))
        else:
            self.stdout.write(f"Repatdesk {info.label}")
