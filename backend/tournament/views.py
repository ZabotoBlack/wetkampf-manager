from django.contrib.auth import authenticate
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.db.models import Sum
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import exceptions, permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from competition.auth import enforce_csrf
from competition.security import client_key, login_limiter

from . import models, serializers
from .access import check_score_scope, user_contexts
from .scoring import validate_gender_apparatus

# ---------- helpers ----------

def serialize_user(user):
    return {
        "user_id": user.id,
        "username": user.username,
        "permissions": user_contexts(user),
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
    enforce_csrf(request)
    key = "login:" + client_key(request)
    if login_limiter.blocked(key):
        raise exceptions.Throttled(detail="too many failed logins, wait a few minutes")
    credentials = serializers.LoginSerializer(data=request.data)
    credentials.is_valid(raise_exception=True)        # e.g. a JSON string instead of an object → 400
    pin = credentials.validated_data.get("pin")
    username = credentials.validated_data.get("username")
    password = credentials.validated_data.get("password")

    user = None
    if pin:
        user = authenticate(request, pin=pin)
    elif username and password:
        user = authenticate(request, username=username, password=password)

    if user is None:
        login_limiter.fail(key)
        return Response({"detail": "Invalid credentials"}, status=401)

    login_limiter.reset(key)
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
    required_permission = "manage:clubs"


class CompetitionViewSet(viewsets.ModelViewSet):
    queryset = models.Competition.objects.all()
    serializer_class = serializers.CompetitionSerializer
    required_permission = "manage:competitions"


class TeamViewSet(viewsets.ModelViewSet):
    queryset = models.Team.objects.select_related("club", "competition")
    serializer_class = serializers.TeamSerializer
    required_permission = "manage:teams"

    def get_queryset(self):
        qs = super().get_queryset()
        competition_id = self.request.query_params.get("competition_id")
        if competition_id:
            qs = qs.filter(competition_id=competition_id)
        return qs


class SquadViewSet(viewsets.ModelViewSet):
    queryset = models.Squad.objects.all()
    serializer_class = serializers.SquadSerializer
    required_permission = "manage:squads"


class GymnastViewSet(viewsets.ModelViewSet):
    queryset = models.Gymnast.objects.select_related("team", "squad")
    serializer_class = serializers.GymnastSerializer
    required_permission = "manage:gymnasts"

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
    required_permission = "submit:score"

    def perform_create(self, serializer):
        self._check(serializer)
        judge = self.request.user if self.request.user.is_authenticated else None
        serializer.save(judge=judge)

    def perform_update(self, serializer):
        self._check(serializer)
        serializer.save()

    def _check(self, serializer):
        data = {**({"gymnast": serializer.instance.gymnast, "apparatus": serializer.instance.apparatus}
                   if serializer.instance else {}), **serializer.validated_data}
        gymnast, apparatus = data["gymnast"], data["apparatus"]
        check_score_scope(self.request.user, gymnast, apparatus)
        if not validate_gender_apparatus(gymnast.gender, apparatus):
            raise ValidationError({
                "apparatus": (
                    f"Gerät {apparatus} ist für Geschlecht "
                    f"{gymnast.get_gender_display()} nicht zulässig."
                )
            })


class RoleViewSet(viewsets.ModelViewSet):
    queryset = models.Role.objects.all()
    serializer_class = serializers.RoleSerializer
    required_permission = "manage:roles"


class PermissionViewSet(viewsets.ModelViewSet):
    queryset = models.Permission.objects.all()
    serializer_class = serializers.PermissionSerializer
    required_permission = "manage:roles"


class UserContextRoleViewSet(viewsets.ModelViewSet):
    queryset = models.UserContextRole.objects.select_related(
        "user", "role", "club", "competition",
    )
    serializer_class = serializers.UserContextRoleSerializer
    required_permission = "manage:users"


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
