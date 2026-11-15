from django.contrib.auth import authenticate
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.db.models import Sum
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import models, serializers
from .scoring import validate_gender_apparatus

# ---------- helpers ----------

ADMIN_PERMS = [
    "manage:squads", "submit:score", "manage:gymnasts",
    "manage:competitions", "manage:clubs", "manage:teams",
    "manage:users", "manage:roles",
]


def serialize_user(user):
    contexts = []
    qs = (
        user.context_roles
        .select_related("role")
        .prefetch_related("role__role_permissions__permission")
    )
    for ctx in qs:
        perms = [rp.permission.name for rp in ctx.role.role_permissions.all()]
        contexts.append({
            "role": ctx.role.name,
            "club_id": ctx.club_id,
            "competition_id": ctx.competition_id,
            "apparatus": ctx.apparatus,
            "permissions": perms,
        })
    if user.is_superuser and not contexts:
        contexts = [{
            "role": "ADMIN",
            "club_id": None,
            "competition_id": None,
            "apparatus": None,
            "permissions": list(ADMIN_PERMS),
        }]
    return {
        "user_id": user.id,
        "username": user.username,
        "permissions": contexts,
    }


# ---------- auth ----------

class CsrfView(APIView):
    permission_classes = [permissions.AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response({"detail": "CSRF cookie set"})


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def login_view(request):
    pin = request.data.get("pin")
    username = request.data.get("username")
    password = request.data.get("password")

    user = None
    if pin:
        user = authenticate(request, pin=pin)
    elif username and password:
        user = authenticate(request, username=username, password=password)

    if user is None:
        return Response({"detail": "Invalid credentials"}, status=401)

    django_login(request, user)
    return Response(serialize_user(user))


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def logout_view(request):
    django_logout(request)
    return Response(status=204)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def me_view(request):
    if not request.user.is_authenticated:
        return Response({"detail": "Not authenticated"}, status=401)
    return Response(serialize_user(request.user))


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health(request):
    return Response({"status": "ok"})


# ---------- CRUD viewsets ----------

class ClubViewSet(viewsets.ModelViewSet):
    queryset = models.Club.objects.all()
    serializer_class = serializers.ClubSerializer


class CompetitionViewSet(viewsets.ModelViewSet):
    queryset = models.Competition.objects.all()
    serializer_class = serializers.CompetitionSerializer


class TeamViewSet(viewsets.ModelViewSet):
    queryset = models.Team.objects.select_related("club", "competition")
    serializer_class = serializers.TeamSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        competition_id = self.request.query_params.get("competition_id")
        if competition_id:
            qs = qs.filter(competition_id=competition_id)
        return qs


class SquadViewSet(viewsets.ModelViewSet):
    queryset = models.Squad.objects.all()
    serializer_class = serializers.SquadSerializer


class GymnastViewSet(viewsets.ModelViewSet):
    queryset = models.Gymnast.objects.select_related("team", "squad")
    serializer_class = serializers.GymnastSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        team_id = self.request.query_params.get("team_id")
        if team_id:
            qs = qs.filter(team_id=team_id)
        return qs


class ScoreViewSet(viewsets.ModelViewSet):
    queryset = models.Score.objects.select_related(
        "gymnast", "gymnast__team", "gymnast__team__competition", "judge",
    )
    serializer_class = serializers.ScoreSerializer

    def perform_create(self, serializer):
        gymnast = serializer.validated_data["gymnast"]
        apparatus = serializer.validated_data["apparatus"]
        if not validate_gender_apparatus(gymnast.gender, apparatus):
            raise ValidationError({
                "apparatus": (
                    f"Gerät {apparatus} ist für Geschlecht "
                    f"{gymnast.get_gender_display()} nicht zulässig."
                )
            })
        judge = self.request.user if self.request.user.is_authenticated else None
        serializer.save(judge=judge)


class RoleViewSet(viewsets.ModelViewSet):
    queryset = models.Role.objects.all()
    serializer_class = serializers.RoleSerializer


class PermissionViewSet(viewsets.ModelViewSet):
    queryset = models.Permission.objects.all()
    serializer_class = serializers.PermissionSerializer


class UserContextRoleViewSet(viewsets.ModelViewSet):
    queryset = models.UserContextRole.objects.select_related(
        "user", "role", "club", "competition",
    )
    serializer_class = serializers.UserContextRoleSerializer


# ---------- rankings ----------

@api_view(["GET"])
def individual_rankings(request):
    qs = (
        models.Gymnast.objects
        .annotate(total_score=Sum("scores__final_score"))
        .order_by("-total_score")
    )
    return Response([
        {
            "id": g.id,
            "name": g.name,
            "gender": g.gender,
            "team_id": g.team_id,
            "total_score": float(g.total_score or 0),
        }
        for g in qs
    ])


@api_view(["GET"])
def team_rankings(request):
    raw_top_n = request.query_params.get("top_n", "3")
    try:
        top_n = int(raw_top_n)
    except (TypeError, ValueError):
        return Response({"detail": "top_n must be an integer"}, status=400)

    teams = list(models.Team.objects.select_related("club", "competition"))
    scores_by_team: dict[int, dict[str, list[float]]] = {}
    for score in (
        models.Score.objects
        .select_related("gymnast")
        .filter(gymnast__team__in=teams)
    ):
        team_scores = scores_by_team.setdefault(score.gymnast.team_id, {})
        team_scores.setdefault(score.apparatus, []).append(float(score.final_score))

    teams_data = []
    for team in teams:
        scores_by_apparatus = scores_by_team.get(team.id, {})
        total = 0.0
        for scores in scores_by_apparatus.values():
            scores.sort(reverse=True)
            total += sum(scores[:top_n])
        teams_data.append({
            "id": team.id,
            "name": team.name,
            "club_id": team.club_id,
            "total_score": total,
        })
    teams_data.sort(key=lambda t: t["total_score"], reverse=True)
    return Response(teams_data)
