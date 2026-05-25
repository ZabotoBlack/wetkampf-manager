from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("clubs", views.ClubViewSet)
router.register("competitions", views.CompetitionViewSet)
router.register("teams", views.TeamViewSet)
router.register("squads", views.SquadViewSet)
router.register("gymnasts", views.GymnastViewSet)
router.register("scores", views.ScoreViewSet)
router.register("roles", views.RoleViewSet)
router.register("permissions", views.PermissionViewSet)
router.register("user-context-roles", views.UserContextRoleViewSet)

urlpatterns = [
    path("health", views.health),
    path("auth/csrf", views.CsrfView.as_view()),
    path("auth/login", views.login_view),
    path("auth/logout", views.logout_view),
    path("auth/me", views.me_view),
    path("rankings/individual", views.individual_rankings),
    path("rankings/team", views.team_rankings),
    path("", include(router.urls)),
]
