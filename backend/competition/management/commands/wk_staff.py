"""Create or update a staff account for the competition workflow.

    python manage.py wk_staff <username> <role>      # asks for the password

Roles: organiser, head_judge, appeals, secretary.
"""
import getpass
import sys

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError

from competition.models import StaffProfile, StaffRole


class Command(BaseCommand):
    help = "Create or update a staff account (organiser, head_judge, appeals, secretary)."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("role", choices=[r.value for r in StaffRole])
        parser.add_argument("--password-stdin", action="store_true",
                            help="read the password from standard input (for scripts)")

    def handle(self, *args, username, role, password_stdin=False, **options):
        password = (sys.stdin.readline().rstrip("\n") if password_stdin
                    else getpass.getpass(f"Password for {username}: "))
        if len(password) < 12:
            raise CommandError("password: at least 12 characters")
        try:
            validate_password(password)
        except Exception as exc:
            raise CommandError(f"password rejected: {exc}") from None
        user, created = get_user_model().objects.get_or_create(username=username)
        user.set_password(password)
        user.save()
        StaffProfile.objects.update_or_create(user=user, defaults={"role": role})
        self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} {username} as {role}."))
