"""Who is calling: staff (Django login + StaffProfile), a club (invite link) or a judge
seat (PIN). Club and seat sessions carry no Django user; their identity is kept in the
Django session under ``wk``. CSRF is enforced for every session kind."""
from __future__ import annotations

from dataclasses import dataclass

from django.middleware.csrf import CsrfViewMiddleware
from rest_framework import exceptions
from rest_framework.authentication import SessionAuthentication

from domain.actors import Actor, Role

from .models import ClubInvite, StaffProfile
from .runtime import actor_from_json

STAFF_FACTORIES = {
    "organiser": Actor.organiser,
    "head_judge": Actor.head_judge,
    "appeals": Actor.appeals,
    "secretary": Actor.secretary,
}
STAFF = (Role.ORGANISER, Role.HEAD_JUDGE, Role.APPEALS, Role.SECRETARY)
SESSION_KEY = "wk"


@dataclass(frozen=True)
class Identity:
    actor: Actor
    kind: str                 # "staff" | "club" | "seat"
    competition_id: str | None = None

    def may_access(self, competition_id: str) -> bool:
        """Staff see every competition; club and seat sessions only their own."""
        return self.kind == "staff" or self.competition_id == competition_id


def staff_role(user) -> str | None:
    if not (user and user.is_authenticated and user.is_active):
        return None
    try:
        return user.wk_staff.role
    except StaffProfile.DoesNotExist:
        return "organiser" if user.is_superuser else None


def staff_identity(user) -> Identity | None:
    role = staff_role(user)
    return None if role is None else Identity(STAFF_FACTORIES[role](user.get_username()), "staff")


def session_identity(data: dict) -> Identity:
    kind = data.get("kind")
    if kind == "club":
        invite = ClubInvite.objects.filter(pk=data.get("invite"), revoked=False).first()
        if invite is None:
            raise exceptions.AuthenticationFailed("invite revoked")
        return Identity(Actor.club_admin(invite.club, f"Meldung {invite.club}"), "club", invite.competition_id)
    if kind == "seat":
        return Identity(actor_from_json(data["actor"]), "seat", data["competition_id"])
    raise exceptions.AuthenticationFailed("unknown session")


class _CsrfCheck(CsrfViewMiddleware):
    def _reject(self, request, reason):
        return reason


def enforce_csrf(request) -> None:
    """Django's CSRF check (cookie ``csrftoken`` + header ``X-CSRFToken``), also for
    anonymous requests such as logins."""
    django_request = getattr(request, "_request", request)
    check = _CsrfCheck(lambda req: None)
    check.process_request(django_request)
    reason = check.process_view(django_request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f"CSRF Failed: {reason}")


def identity_for(session, user) -> Identity | None:
    """Who holds this Django session: a club or seat session, else a staff login (or nobody).
    Raises AuthenticationFailed for a revoked club invite."""
    data = session.get(SESSION_KEY) if session is not None else None
    if data and data.get("kind") in ("club", "seat"):
        return session_identity(data)
    return staff_identity(user)


class WkAuthentication(SessionAuthentication):
    def authenticate(self, request):
        django_request = request._request
        user = getattr(django_request, "user", None)
        identity = identity_for(django_request.session, user)
        if identity is None:
            return None
        enforce_csrf(request)
        return (user, identity)

    def authenticate_header(self, request):
        return "Session"      # → 401 (not 403) when no one is logged in
