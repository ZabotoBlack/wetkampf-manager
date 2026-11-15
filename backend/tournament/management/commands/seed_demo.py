from django.core.management.base import BaseCommand

from tournament.models import (
    Club,
    Competition,
    CompetitionMode,
    Gender,
    Gymnast,
    Permission,
    Role,
    RolePermission,
    Team,
    User,
    UserContextRole,
)

DEMO_PERMS = [
    "manage:squads", "submit:score", "manage:gymnasts",
    "manage:competitions", "manage:clubs", "manage:teams",
    "manage:users", "manage:roles",
]

ROLE_PERMS = {
    "ADMIN": DEMO_PERMS,
    "JUDGE": ["submit:score"],
    "COACH": ["manage:gymnasts", "manage:teams"],
}

PINS = {"ADMIN": "9999", "JUDGE": "1234", "COACH": "1111"}


class Command(BaseCommand):
    help = "Seed demo users (PINs 9999/1234/1111), roles, and a sample competition."

    def handle(self, *args, **options):
        perms = {
            name: Permission.objects.get_or_create(name=name)[0]
            for name in DEMO_PERMS
        }
        roles = {}
        for role_name, role_perms in ROLE_PERMS.items():
            role, _ = Role.objects.get_or_create(name=role_name)
            for p in role_perms:
                RolePermission.objects.get_or_create(role=role, permission=perms[p])
            roles[role_name] = role

        for role_name, pin in PINS.items():
            is_admin = role_name == "ADMIN"
            user, created = User.objects.get_or_create(
                username=role_name.lower(),
                defaults={
                    "pin": pin,
                    "is_staff": is_admin,
                    "is_superuser": is_admin,
                },
            )
            if created and is_admin:
                user.set_password("admin")  # only for Django admin login
            user.is_staff = is_admin
            user.is_superuser = is_admin
            user.pin = pin
            user.save()
            UserContextRole.objects.get_or_create(user=user, role=roles[role_name])
            self.stdout.write(self.style.SUCCESS(
                f"User '{user.username}' ready (PIN {pin})."
            ))

        club, _ = Club.objects.get_or_create(name="TV Demo")
        comp, _ = Competition.objects.get_or_create(
            name="Demo-Wettkampf 2026",
            defaults={"mode": CompetitionMode.LK, "active": True},
        )
        team, _ = Team.objects.get_or_create(
            name="Demo-Team", club=club, competition=comp,
        )
        Gymnast.objects.get_or_create(
            name="Max Mustermann",
            gender=Gender.MALE,
            team=team,
            defaults={"birth_year": 2010, "competition_class": "LK4"},
        )
        self.stdout.write(self.style.SUCCESS("Seed complete."))
        self.stdout.write(
            "Admin login: username 'admin', password 'admin' "
            "→ change immediately in /admin/."
        )
