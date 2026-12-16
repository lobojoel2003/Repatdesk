"""Create a Repatdesk user with a role.

    python manage.py add_user jordan --role coordinator --email thpo@example.org

The password is asked for interactively (or read from
REPATDESK_NEW_USER_PASSWORD for automation). Coordinators also get access to
the admin, where users, deadline rules and other settings are managed.
"""

from __future__ import annotations

import getpass
import os

from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

ROLES = {"coordinator": "Coordinators", "staff": "Staff", "viewer": "Viewers"}


class Command(BaseCommand):
    help = "Create a user and give them a Repatdesk role (coordinator, staff or viewer)."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--role", choices=sorted(ROLES), default="staff")
        parser.add_argument("--email", default="")
        parser.add_argument("--first-name", default="")
        parser.add_argument("--last-name", default="")

    def handle(self, *args, **options):
        User = get_user_model()
        username = options["username"]
        if User.objects.filter(username=username).exists():
            raise CommandError(f"User {username!r} already exists.")
        user = User(
            username=username,
            email=options["email"],
            first_name=options["first_name"],
            last_name=options["last_name"],
            is_staff=options["role"] == "coordinator",
        )
        password = os.environ.get("REPATDESK_NEW_USER_PASSWORD") or self._ask_password()
        try:
            password_validation.validate_password(password, user)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        user.set_password(password)
        user.save()
        user.groups.add(Group.objects.get(name=ROLES[options["role"]]))
        self.stdout.write(self.style.SUCCESS(f"Created {username} as {options['role']}."))

    def _ask_password(self) -> str:
        first = getpass.getpass("Password: ")
        if first != getpass.getpass("Password (again): "):
            raise CommandError("Passwords did not match.")
        return first
