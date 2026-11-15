"""Role-based access for the tournament API.

A user holds roles in contexts (UserContextRole): a role (with permissions such as
``manage:teams`` or ``submit:score``) optionally limited to one club, competition or
apparatus. Reading needs a login; every write needs the permission of the resource.
Scores are limited further to the judge's apparatus, competition and club.
"""
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission

ADMIN_PERMS = [
    "manage:squads", "submit:score", "manage:gymnasts",
    "manage:competitions", "manage:clubs", "manage:teams",
    "manage:users", "manage:roles",
]


def user_contexts(user) -> list[dict]:
    """The user's role contexts with their permission names (superusers: global ADMIN)."""
    contexts = []
    qs = user.context_roles.select_related("role").prefetch_related("role__role_permissions__permission")
    for ctx in qs:
        contexts.append({
            "role": ctx.role.name,
            "club_id": ctx.club_id,
            "competition_id": ctx.competition_id,
            "apparatus": ctx.apparatus,
            "permissions": [rp.permission.name for rp in ctx.role.role_permissions.all()],
        })
    if user.is_superuser and not contexts:
        contexts = [{"role": "ADMIN", "club_id": None, "competition_id": None, "apparatus": None,
                     "permissions": list(ADMIN_PERMS)}]
    return contexts


def has_permission(user, permission: str) -> bool:
    return user.is_superuser or any(permission in c["permissions"] for c in user_contexts(user))


class HasContextPermission(BasePermission):
    """Safe methods: any logged-in user. Writes: the view's ``required_permission``."""

    message = "Insufficient permissions"

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        required = getattr(view, "required_permission", None)
        return bool(required) and has_permission(user, required)


def check_score_scope(user, gymnast, apparatus: str) -> None:
    """A ``submit:score`` context only covers its own apparatus, competition and club
    (an empty field means "all")."""
    if user.is_superuser:
        return
    team = gymnast.team
    for ctx in user_contexts(user):
        if ("submit:score" in ctx["permissions"]
                and ctx["apparatus"] in (None, "", apparatus)
                and ctx["competition_id"] in (None, team.competition_id)
                and ctx["club_id"] in (None, team.club_id)):
            return
    raise PermissionDenied("Insufficient permissions for this apparatus, competition or club")
