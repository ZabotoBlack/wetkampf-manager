"""Routes of the competition workflow, mounted at /api/v2/ (config/urls.py)."""
from django.urls import path

from . import views as v

C = "competitions/<slug:cid>/"
P = C + "performances/<str:eid>/<str:apparatus>/"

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
    path(C + "panels/<str:pid>/start-order", v.StartOrderView.as_view()),
    path(C + "panels/<str:pid>/pins", v.PinsView.as_view()),
    path(C + "panels/<str:pid>/defer", v.DeferView.as_view()),
    path(C + "panels/<str:pid>/not-started", v.NotStartedView.as_view()),
    path(C + "panels/<str:pid>/start-signal", v.StartSignalView.as_view()),
    # performances
    path(P[:-1], v.PerformanceView.as_view()),
    path(P + "e-marks", v.EMarksView.as_view()),
    path(P + "p-difficulty", v.PDifficultyView.as_view()),
    path(P + "vault", v.VaultView.as_view()),
    path(P + "d", v.DView.as_view()),
    path(P + "neutral", v.NeutralView.as_view()),
    path(P + "confirm", v.ConfirmView.as_view()),
    path(P + "paper-entry", v.PaperEntryView.as_view()),
    path(P + "corrections", v.CorrectionsView.as_view()),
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
