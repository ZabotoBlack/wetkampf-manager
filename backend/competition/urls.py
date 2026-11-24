"""Routes of the competition workflow, mounted at /api/v2/ (config/urls.py)."""
from django.urls import path

from . import serializers as s
from . import views as v

C = "competitions/<slug:cid>/"
P = C + "performances/<str:eid>/<str:apparatus>/"


def command(base, method: str, name: str, serializer=None, **config):
    """Route of one desk command: one HTTP method, the command and its request body. Each
    gets its own view class, so the OpenAPI schema (DAST scan) lists it with its method."""
    attrs = {"command": name, "serializer": serializer, "http_method_names": [method, "options"], **config}
    return type(name.title().replace("_", "") + "View", (base,), attrs).as_view()


def panel(method: str, name: str, serializer=None):
    return command(v.PanelCommandView, method, name, serializer)


def performance(method: str, name: str, serializer=None, **config):
    return command(v.PerformanceCommandView, method, name, serializer, **config)


urlpatterns = [
    path("auth/staff", v.StaffLoginView.as_view()),
    path("auth/club", v.ClubLoginView.as_view()),
    path("auth/seat", v.SeatLoginView.as_view()),
    path("auth/logout", v.LogoutView.as_view()),
    path("auth/me", v.MeView.as_view()),
    path("staff", v.StaffView.as_view()),
    # competitions
    path("public/competitions", v.PublicCompetitionsView.as_view()),
    path("competition-templates", v.CompetitionTemplatesView.as_view()),
    path("competitions", v.CompetitionsView.as_view()),
    path(C[:-1], v.CompetitionView.as_view()),
    path(C + "club-invites", v.ClubInvitesView.as_view()),
    path(C + "club-invites/revoke", v.ClubInvitesRevokeView.as_view()),
    path(C + "export", v.ExportView.as_view()),
    # registration
    path(C + "registration/open", v.OpenRegistrationView.as_view()),
    path(C + "entries", v.EntriesView.as_view()),
    path(C + "entries/<str:eid>", v.EntryView.as_view()),
    path(C + "entries/<str:eid>/levels", v.EntryLevelsView.as_view()),
    path(C + "entries/<str:eid>/overrides", v.EntryOverridesView.as_view()),
    path(C + "entries/<str:eid>/music", v.EntryMusicView.as_view()),
    path(C + "judges", v.JudgesView.as_view()),
    path(C + "judge-quota", v.JudgeQuotaView.as_view()),
    path(C + "start-numbers", v.StartNumbersView.as_view()),
    path(C + "riegen", v.RiegenView.as_view()),
    # panels
    path(C + "panels", v.PanelsView.as_view()),
    path(C + "panels/<str:pid>", v.PanelView.as_view()),
    path(C + "panels/<str:pid>/start-order", panel("put", "set_start_order", s.StartOrder)),
    path(C + "panels/<str:pid>/pins", panel("post", "issue_pins", s.PinRequest)),
    path(C + "panels/<str:pid>/defer", panel("post", "defer", s.EntryRef)),
    path(C + "panels/<str:pid>/not-started", panel("post", "mark_not_started", s.EntryRef)),
    path(C + "panels/<str:pid>/start-signal", panel("post", "start_signal")),
    # performances
    path(P[:-1], v.PerformanceView.as_view()),
    path(P + "e-marks", performance("post", "submit_e", s.EMark)),
    path(P + "p-difficulty", performance("put", "set_p_difficulty", s.PDifficulty)),
    path(P + "vault", performance("put", "set_vault", s.VaultCode, only_on="Sprung")),
    path(P + "d", performance("put", "set_d", s.PointValue)),
    path(P + "neutral", performance("put", "set_neutral", s.PointValue)),
    path(P + "confirm", performance("post", "confirm", returns_result=True)),
    path(P + "paper-entry", performance("post", "paper_entry", s.PaperEntry)),
    path(P + "corrections", performance("post", "correct", s.Correction, returns_result=True)),
    path(P + "audit", v.AuditView.as_view()),
    # files
    path(C + "entries-import", v.EntriesImportView.as_view()),
    path(C + "entry-template.xlsx", v.EntryTemplateView.as_view()),
    path(C + "certificate-layout", v.CertificateLayoutView.as_view()),
    path(C + "certificates.pdf", v.CertificatesView.as_view()),
    path(C + "certificates-calibration.pdf", v.CalibrationView.as_view()),
    path(C + "results.xlsx", v.ResultsExcelView.as_view()),
    # live & results
    path(C + "events", v.EventsView.as_view()),
    path(C + "results/<str:class_code>", v.ResultsView.as_view()),
    path(C + "titles/<str:name>", v.TitleView.as_view()),
]
