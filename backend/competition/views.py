"""HTTP endpoints of the competition workflow (/api/v2/...). Rules live in ``domain``;
these views authenticate, validate requests, call the domain and journal accepted commands.

Conventions:
- Point values travel as strings ("1.2", "13.800"), never as JSON numbers.
- Sessions are Django sessions; mutating requests need the CSRF header ``X-CSRFToken``
  matching the ``csrftoken`` cookie (GET /api/auth/csrf sets it).
- Domain errors map to HTTP (errors.py): PermissionDenied 403, InvalidState 409,
  PendingRuleError 409, ValueError 422, unknown id 404.
"""
from __future__ import annotations

import hashlib
import re
import secrets
from pathlib import Path

import yaml
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import HttpResponse
from django.middleware.csrf import rotate_token
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import APIView

from domain.actors import Actor, Role
from domain.certificates import CertificateLayout, certificates
from domain.competition import parse_competition
from domain.errors import PermissionDenied
from domain.registration import MAX_MUSIC_BYTES
from domain.rotation import build_riegen
from fileio.certificate_pdf import render_calibration, render_certificates
from fileio.excel import XLSX_MEDIA_TYPE, entry_template, read_entry_rows, results_workbook

from . import live
from . import serializers as s
from .auth import SESSION_KEY, STAFF, Identity, WkAuthentication, enforce_csrf, staff_identity
from .errors import Conflict, PayloadTooLarge
from .models import ClubInvite, CompetitionRecord, StaffProfile
from .runtime import Runtime, actor_to_json, registry, to_json
from .security import client_key, login_limiter, token_hash

COMPETITION_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
MAX_IMPORT_BYTES = 5 * 1024 * 1024
PRINT_ROLES = (Role.ORGANISER, Role.SECRETARY, Role.HEAD_JUDGE)
AUDIO_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4"}
TEMPLATE_DIR = Path(__file__).resolve().parent / "competition_templates"


# ===================================================================== helpers
def require(actor: Actor, *roles: Role) -> None:
    if actor.role not in roles:
        raise PermissionDenied(f"requires one of {[r.value for r in roles]}")


def body(serializer_class, request) -> dict:
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)


def read_body(request, limit: int, what: str) -> bytes:
    declared = request.META.get("CONTENT_LENGTH", "")
    if declared.isdigit() and int(declared) > limit:
        raise PayloadTooLarge(f"{what} larger than {limit} bytes")
    content = request._request.read(limit + 1)
    if len(content) > limit:
        raise PayloadTooLarge(f"{what} larger than {limit} bytes")
    return content


def download(content: bytes, media_type: str, filename: str) -> HttpResponse:
    response = HttpResponse(content, content_type=media_type)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


def class_list(raw: str | None) -> list[str] | None:
    if raw and len(raw) > 500:
        raise ValueError("classes: at most 500 characters")
    return [c.strip().upper() for c in raw.split(",") if c.strip()] if raw else None


def int_param(request, name: str, low: int, high: int, default: int | None = None) -> int | None:
    raw = request.query_params.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer") from None
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return value


class WkView(APIView):
    """Base: Django session auth for staff/club/seat, CSRF on every mutating request."""

    authentication_classes = [WkAuthentication]
    permission_classes: list = []

    def get_authenticate_header(self, request):
        return "Session"      # failed logins and missing sessions answer 401, not 403

    def identity(self, request) -> Identity:
        if request.auth is None:
            raise exceptions.NotAuthenticated("not logged in")
        return request.auth

    def staff(self, request, *roles: Role) -> Actor:
        actor = self.identity(request).actor
        require(actor, *(roles or STAFF))
        return actor

    def actor(self, request, cid: str) -> Actor:
        """Anyone of this competition: staff, its clubs, its judge seats."""
        identity = self.identity(request)
        if not identity.may_access(cid):
            raise PermissionDenied("session belongs to another competition")
        return identity.actor

    @staticmethod
    def runtime(cid: str) -> Runtime:
        return registry.get(cid)

    def run(self, cid: str, actor: Actor | None, command: str, args: dict, content: bytes | None = None):
        runtime = self.runtime(cid)
        before = runtime.desk.cursor
        result = runtime.execute(actor, command, args, content)
        if runtime.desk.cursor != before:    # only judging events concern the live screens
            live.changed(runtime)
        return result


# ===================================================================== auth
class StaffLoginView(WkView):
    authentication_classes: list = []

    def post(self, request):
        enforce_csrf(request)
        data = body(s.StaffLogin, request)
        key = "staff:" + client_key(request)
        if login_limiter.blocked(key):
            raise exceptions.Throttled(detail="too many failed logins, wait a few minutes")
        user = authenticate(request._request, username=data["username"], password=data["password"])
        identity = staff_identity(user)
        if identity is None:
            login_limiter.fail(key)
            raise exceptions.AuthenticationFailed("wrong username or password")
        login_limiter.reset(key)
        request._request.session.pop(SESSION_KEY, None)
        django_login(request._request, user, backend="django.contrib.auth.backends.ModelBackend")
        return Response({"kind": "staff", "role": identity.actor.role.value, "name": identity.actor.name})


class ClubLoginView(WkView):
    authentication_classes: list = []

    def post(self, request):
        enforce_csrf(request)
        data = body(s.ClubLogin, request)
        key = "club:" + client_key(request)
        if login_limiter.blocked(key):
            raise exceptions.Throttled(detail="too many failed logins, wait a few minutes")
        invite = ClubInvite.objects.filter(pk=token_hash(data["token"]), revoked=False).first()
        if invite is None:
            login_limiter.fail(key)
            raise exceptions.AuthenticationFailed("invalid invite link")
        login_limiter.reset(key)
        session = request._request.session
        session.flush()                      # also ends any staff login; new session key
        session[SESSION_KEY] = {"kind": "club", "invite": invite.token_hash}
        rotate_token(request._request)
        return Response({"kind": "club", "club": invite.club, "competition_id": invite.competition_id})


class SeatLoginView(WkView):
    authentication_classes: list = []

    def post(self, request):
        enforce_csrf(request)
        data = body(s.SeatLogin, request)
        key = "seat:" + client_key(request)
        if login_limiter.blocked(key):
            raise exceptions.Throttled(detail="too many failed PIN attempts, wait a few minutes")
        try:
            actor = self.run(data["competition_id"], None, "login", {"pin": data["pin"]})
        except (PermissionDenied, LookupError):
            login_limiter.fail(key)
            raise exceptions.AuthenticationFailed("wrong PIN") from None
        login_limiter.reset(key)
        session = request._request.session
        session.flush()
        session[SESSION_KEY] = {"kind": "seat", "competition_id": data["competition_id"],
                                "actor": actor_to_json(actor)}
        rotate_token(request._request)
        return Response({"kind": "seat", "competition_id": data["competition_id"], "panel": actor.panel,
                         "seat": actor.seat, "apparatus": actor.apparatus, "durchgang": actor.durchgang,
                         "roles": sorted(actor.seat_roles)})


class LogoutView(WkView):
    authentication_classes: list = []

    def post(self, request):
        enforce_csrf(request)
        django_logout(request._request)       # flushes the session (staff, club and seat)
        return Response({"ok": True})


class MeView(WkView):
    def get(self, request):
        identity = self.identity(request)
        a = identity.actor
        return Response({"kind": identity.kind, "competition_id": identity.competition_id, "role": a.role.value,
                         "name": a.name, "club": a.club, "panel": a.panel, "seat": a.seat,
                         "apparatus": a.apparatus, "roles": sorted(a.seat_roles)})


class StaffView(WkView):
    def post(self, request):
        self.staff(request, Role.ORGANISER)
        data = body(s.StaffCreate, request)
        user_model = get_user_model()
        if user_model.objects.filter(username=data["username"]).exists():
            raise Conflict("username taken")
        try:
            validate_password(data["password"])
        except DjangoValidationError as exc:
            raise exceptions.ValidationError({"password": list(exc.messages)}) from None
        with transaction.atomic():
            user = user_model.objects.create_user(username=data["username"], password=data["password"])
            StaffProfile.objects.create(user=user, role=data["role"])
        return Response({"username": user.username, "role": data["role"]}, status=201)


# ===================================================================== competitions
def apply_overrides(config_yaml: str, overrides: dict) -> str:
    """Set id/name/date of the YAML's ``competition`` section (templates are reused)."""
    if not overrides:
        return config_yaml
    raw = yaml.safe_load(config_yaml)
    if not isinstance(raw, dict) or not isinstance(raw.get("competition"), dict):
        raise ValueError("competition YAML needs a 'competition' section")
    raw["competition"].update(overrides)
    return yaml.safe_dump(raw, allow_unicode=True, sort_keys=False)


class PublicCompetitionsView(WkView):
    """Names of the competitions for the judges' seat login (no secrets)."""

    authentication_classes: list = []

    def get(self, request):
        return Response([{"id": r.id, "name": r.name} for r in CompetitionRecord.objects.order_by("-created_at")])


class CompetitionTemplatesView(WkView):
    def get(self, request):
        self.staff(request, Role.ORGANISER)
        templates = []
        for path in sorted(TEMPLATE_DIR.glob("*.yaml")):
            text = path.read_text(encoding="utf-8")
            c = parse_competition(text)
            templates.append({"key": path.stem, "id": c.id, "name": c.name,
                              "date": c.date.isoformat() if c.date else None, "config_yaml": text})
        return Response(templates)


class CompetitionsView(WkView):
    def get(self, request):
        self.staff(request)
        return Response([{"id": r.id, "name": r.name, "registration_deadline": r.registration_deadline.isoformat()}
                         for r in CompetitionRecord.objects.all()])

    def post(self, request):
        self.staff(request, Role.ORGANISER)
        data = body(s.CompetitionCreate, request)
        overrides = {k: data[k] for k in ("id", "name", "date") if k in data}
        try:
            data["config_yaml"] = apply_overrides(data["config_yaml"], overrides)
            competition = parse_competition(data["config_yaml"])
        except (yaml.YAMLError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"invalid competition YAML: {exc}") from None
        if not COMPETITION_ID.match(competition.id):
            raise ValueError("competition id: 3–64 characters a–z, 0–9, '-'")
        if CompetitionRecord.objects.filter(pk=competition.id).exists():
            raise Conflict("competition id exists")
        CompetitionRecord.objects.create(id=competition.id, name=competition.name, config_yaml=data["config_yaml"],
                                         registration_deadline=data["registration_deadline"])
        return Response({"id": competition.id, "name": competition.name}, status=201)


class CompetitionView(WkView):
    def get(self, request, cid):
        self.actor(request, cid)
        rt = self.runtime(cid)
        c = rt.competition
        return Response({"id": c.id, "name": c.name, "season": c.season, "gender": c.gender,
                         "ruleset": c.ruleset, "apparatus": c.apparatus,
                         "date": c.date.isoformat() if c.date else None,
                         "registration_deadline": rt.registration.deadline.isoformat(),
                         "registration_open": rt.registration.is_open,
                         "vaults": to_json(c.vaults),
                         "classes": to_json(list(c.classes.values())), "titles": c.titles})


class ClubInvitesView(WkView):
    def get(self, request, cid):
        self.staff(request, Role.ORGANISER)
        self.runtime(cid)
        return Response([{"club": i.club, "revoked": i.revoked, "created_at": i.created_at.isoformat()}
                         for i in ClubInvite.objects.filter(competition_id=cid).order_by("club", "created_at")])

    def post(self, request, cid):
        self.staff(request, Role.ORGANISER)
        data = body(s.InviteCreate, request)
        self.runtime(cid)                     # 404 for unknown competitions
        token = secrets.token_urlsafe(32)
        ClubInvite.objects.create(token_hash=token_hash(token), competition_id=cid, club=data["club"])
        return Response({"club": data["club"], "token": token}, status=201)


class ClubInvitesRevokeView(WkView):
    def post(self, request, cid):
        self.staff(request, Role.ORGANISER)
        data = body(s.InviteCreate, request)
        revoked = ClubInvite.objects.filter(competition_id=cid, club=data["club"]).update(revoked=True)
        return Response({"revoked": revoked})


class ExportView(WkView):
    def get(self, request, cid):
        self.staff(request, Role.ORGANISER)
        record = CompetitionRecord.objects.filter(pk=cid).first()
        if record is None:
            raise exceptions.NotFound("competition not found")
        return Response({
            "competition": {"id": record.id, "config_yaml": record.config_yaml,
                            "registration_deadline": record.registration_deadline.isoformat()},
            "journal": [{"seq": j.seq, "at": j.at.isoformat(), "actor": j.actor, "command": j.command,
                         "args": j.args, "result": j.result} for j in record.journal.order_by("seq")],
        })


# ===================================================================== registration
class OpenRegistrationView(WkView):
    def post(self, request, cid):
        self.run(cid, self.actor(request, cid), "open", {})
        return Response({"ok": True})


class EntriesView(WkView):
    def get(self, request, cid):
        actor = self.actor(request, cid)
        rt = self.runtime(cid)
        if actor.role is Role.CLUB:
            entries = rt.registration.entries(club=actor.club)
        elif actor.role in STAFF:
            entries = rt.registration.entries()
        else:
            raise PermissionDenied("not allowed to list entries")
        if request.query_params.get("issues") in ("1", "true"):
            entries = [e for e in entries if e.issues]
        return Response(to_json(entries))

    def post(self, request, cid):
        actor = self.actor(request, cid)
        return Response(to_json(self.run(cid, actor, "add_entry", body(s.EntryCreate, request))), status=201)


class EntryView(WkView):
    def get(self, request, cid, eid):
        actor = self.actor(request, cid)
        entry = self.runtime(cid).registration.entry(eid)
        if not (actor.role in STAFF or (actor.role is Role.CLUB and actor.club == entry.club)):
            raise PermissionDenied("not allowed to see this entry")
        return Response(to_json(entry))

    def delete(self, request, cid, eid):
        self.run(cid, self.actor(request, cid), "withdraw", {"entry_id": eid})
        return Response({"ok": True})


class EntryLevelsView(WkView):
    def put(self, request, cid, eid):
        actor = self.actor(request, cid)
        levels = body(s.LevelsUpdate, request)["levels"]
        return Response(to_json(self.run(cid, actor, "update_levels", {"entry_id": eid, "levels": levels})))


class EntryOverridesView(WkView):
    def post(self, request, cid, eid):
        actor = self.actor(request, cid)
        args = {"entry_id": eid, **body(s.OverrideCreate, request)}
        return Response(to_json(self.run(cid, actor, "override_issue", args)))


class EntryMusicView(WkView):
    def put(self, request, cid, eid):
        actor = self.actor(request, cid)
        filename = request.query_params.get("filename", "")
        if not 1 <= len(filename) <= 200:
            raise ValueError("filename: 1–200 characters")
        content = read_body(request, MAX_MUSIC_BYTES, "music file")
        stored = self.run(cid, actor, "attach_music",
                          {"entry_id": eid, "filename": filename, "sha256": hashlib.sha256(content).hexdigest()},
                          content=content)
        return Response({"music": stored})

    def get(self, request, cid, eid):
        actor = self.actor(request, cid)
        rt = self.runtime(cid)
        entry = rt.registration.entry(eid)
        allowed = (actor.role in STAFF
                   or (actor.role is Role.CLUB and actor.club == entry.club)
                   or (actor.role is Role.JUDGE and actor.apparatus == "Boden"))
        if not allowed:
            raise PermissionDenied("not allowed to play this music")
        content = rt.registration.music_content(eid)
        if content is None or entry.music is None:
            raise exceptions.NotFound("no music uploaded")
        return download(content, AUDIO_TYPES.get(entry.music.rsplit(".", 1)[-1], "application/octet-stream"),
                        entry.music)


class JudgesView(WkView):
    def get(self, request, cid):
        actor = self.actor(request, cid)
        rt = self.runtime(cid)
        if actor.role is Role.CLUB:
            return Response(to_json(rt.registration.judges(club=actor.club)))
        require(actor, *STAFF)
        return Response(to_json(rt.registration.judges()))

    def post(self, request, cid):
        actor = self.actor(request, cid)
        return Response(to_json(self.run(cid, actor, "add_judge", body(s.JudgeCreate, request))), status=201)


class JudgeQuotaView(WkView):
    def get(self, request, cid):
        actor = self.actor(request, cid)
        quota = self.runtime(cid).registration.judge_quota()
        if actor.role is Role.CLUB:
            quota = {k: v for k, v in quota.items() if k == actor.club}
        else:
            require(actor, *STAFF)
        return Response({club: {"required": q.required, "registered": q.registered, "fulfilled": q.fulfilled}
                         for club, q in quota.items()})


class StartNumbersView(WkView):
    def post(self, request, cid):
        self.run(cid, self.actor(request, cid), "assign_start_numbers", {})
        return Response({"ok": True})


class RiegenView(WkView):
    def get(self, request, cid):
        require(self.actor(request, cid), Role.ORGANISER, Role.HEAD_JUDGE)
        max_size = int_param(request, "max_size", 1, 50)
        if max_size is None:
            raise ValueError("max_size is required")
        return Response(build_riegen(self.runtime(cid).registration.entries(), max_size=max_size))


# ===================================================================== panels
def gymnast(rt: Runtime, entry_id: str, apparatus: str) -> dict:
    e = rt.registration.entry(entry_id)
    return {"entry_id": e.id, "name": f"{e.first_name} {e.last_name}", "club": e.club,
            "start_number": e.start_number, "class_code": e.class_code, "level": e.levels.get(apparatus),
            "status": rt.desk.status(entry_id=e.id, apparatus=apparatus)}


class PanelsView(WkView):
    def get(self, request, cid):
        require(self.actor(request, cid), *STAFF)
        return Response(to_json(self.runtime(cid).desk.panels()))

    def post(self, request, cid):
        actor = self.actor(request, cid)
        return Response({"panel": self.run(cid, actor, "create_panel", body(s.PanelCreate, request))}, status=201)


class PanelView(WkView):
    def get(self, request, cid, pid):
        actor = self.actor(request, cid)
        if not (actor.role in STAFF or (actor.role is Role.JUDGE and actor.panel == pid)):
            raise PermissionDenied("not your panel")
        rt = self.runtime(cid)
        info = rt.desk.panel(pid)
        return Response({**to_json(info),
                         "current": gymnast(rt, info.current, info.apparatus) if info.current else None,
                         "queue": [gymnast(rt, e, info.apparatus) for e in info.start_order]})


class PanelCommandView(WkView):
    """POST/PUT /panels/{pid}/<action> → one desk command."""

    command = ""
    serializer = None

    def handle(self, request, cid, pid):
        actor = self.actor(request, cid)
        args = {"panel": pid, **(body(self.serializer, request) if self.serializer else {})}
        result = self.run(cid, actor, self.command, args)
        return Response({"pins": result} if self.command == "issue_pins" else {"ok": True})


class StartOrderView(PanelCommandView):
    command, serializer = "set_start_order", s.StartOrder

    def put(self, request, cid, pid):
        return self.handle(request, cid, pid)


class PinsView(PanelCommandView):
    command, serializer = "issue_pins", s.PinRequest

    def post(self, request, cid, pid):
        return self.handle(request, cid, pid)


class DeferView(PanelCommandView):
    command, serializer = "defer", s.EntryRef

    def post(self, request, cid, pid):
        return self.handle(request, cid, pid)


class NotStartedView(PanelCommandView):
    command, serializer = "mark_not_started", s.EntryRef

    def post(self, request, cid, pid):
        return self.handle(request, cid, pid)


class StartSignalView(PanelCommandView):
    command = "start_signal"

    def post(self, request, cid, pid):
        return self.handle(request, cid, pid)


# ===================================================================== performances
class PerformanceView(WkView):
    def get(self, request, cid, eid, apparatus):
        actor = self.actor(request, cid)
        attempt = int_param(request, "attempt", 1, 3, default=1)
        desk = self.runtime(cid).desk
        data = to_json(desk.view(by=actor, entry_id=eid, apparatus=apparatus, attempt=attempt))
        if actor.role in STAFF or "D1" in actor.seat_roles:
            data["difficulty"] = to_json(desk.difficulty(by=actor, entry_id=eid, apparatus=apparatus,
                                                         attempt=attempt))
        return Response(data)


class PerformanceCommandView(WkView):
    command = ""
    serializer = None
    with_apparatus = True
    returns_result = False

    def handle(self, request, cid, eid, apparatus):
        actor = self.actor(request, cid)
        args = {"entry_id": eid, **(body(self.serializer, request) if self.serializer else {})}
        if self.with_apparatus:
            args["apparatus"] = apparatus
        result = self.run(cid, actor, self.command, args)
        return Response(to_json(result) if self.returns_result else {"ok": True})


class EMarksView(PerformanceCommandView):
    command, serializer = "submit_e", s.EMark

    def post(self, request, cid, eid, apparatus):
        return self.handle(request, cid, eid, apparatus)


class PDifficultyView(PerformanceCommandView):
    command, serializer = "set_p_difficulty", s.PDifficulty

    def put(self, request, cid, eid, apparatus):
        return self.handle(request, cid, eid, apparatus)


class VaultView(PerformanceCommandView):
    command, serializer, with_apparatus = "set_vault", s.VaultCode, False

    def put(self, request, cid, eid, apparatus):
        if apparatus != "Sprung":
            raise ValueError("vault codes only on Sprung")
        return self.handle(request, cid, eid, apparatus)


class DView(PerformanceCommandView):
    command, serializer = "set_d", s.PointValue

    def put(self, request, cid, eid, apparatus):
        return self.handle(request, cid, eid, apparatus)


class NeutralView(PerformanceCommandView):
    command, serializer = "set_neutral", s.PointValue

    def put(self, request, cid, eid, apparatus):
        return self.handle(request, cid, eid, apparatus)


class ConfirmView(PerformanceCommandView):
    command, returns_result = "confirm", True

    def post(self, request, cid, eid, apparatus):
        return self.handle(request, cid, eid, apparatus)


class PaperEntryView(PerformanceCommandView):
    command, serializer = "paper_entry", s.PaperEntry

    def post(self, request, cid, eid, apparatus):
        return self.handle(request, cid, eid, apparatus)


class CorrectionsView(PerformanceCommandView):
    command, serializer, returns_result = "correct", s.Correction, True

    def post(self, request, cid, eid, apparatus):
        return self.handle(request, cid, eid, apparatus)


class AuditView(WkView):
    def get(self, request, cid, eid, apparatus):
        require(self.actor(request, cid), Role.ORGANISER, Role.HEAD_JUDGE, Role.APPEALS)
        return Response(to_json(self.runtime(cid).desk.audit_log(entry_id=eid, apparatus=apparatus)))


# ===================================================================== files: import, print, export
class EntriesImportView(WkView):
    def post(self, request, cid):
        actor = self.actor(request, cid)
        content = read_body(request, MAX_IMPORT_BYTES, "Excel file")
        rows, first_row = read_entry_rows(content)
        result = self.run(cid, actor, "import_entries", {"rows": rows, "first_row": first_row})
        data = to_json(result)
        if result.errors:
            return Response({"detail": "the file has errors; nothing was imported", "code": "IMPORT_ERRORS",
                             **data}, status=422)
        return Response(data)


class EntryTemplateView(WkView):
    def get(self, request, cid):
        self.actor(request, cid)
        return download(entry_template(self.runtime(cid).competition), XLSX_MEDIA_TYPE, f"Anmeldung_{cid}.xlsx")


class CertificateLayoutView(WkView):
    def get(self, request, cid):
        require(self.actor(request, cid), *PRINT_ROLES)
        return Response(self.runtime(cid).certificate_layout.to_dict())

    def put(self, request, cid):
        actor = self.actor(request, cid)
        data = request.data
        if not isinstance(data, dict):
            raise ValueError("layout must be a JSON object")
        CertificateLayout.from_dict(data)      # validate before journaling
        layout = self.run(cid, actor, "set_certificate_layout", {"layout": dict(data)})
        return Response(layout.to_dict())


class CertificatesView(WkView):
    def get(self, request, cid):
        require(self.actor(request, cid), *PRINT_ROLES)
        rt = self.runtime(cid)
        certs = certificates(rt.desk, rt.certificate_layout,
                             class_codes=class_list(request.query_params.get("classes")),
                             max_place=int_param(request, "max_place", 1, 100),
                             allow_provisional=request.query_params.get("provisional") in ("1", "true"))
        if not certs:
            raise exceptions.NotFound("no ranked gymnasts for this selection")
        return download(render_certificates(certs, rt.certificate_layout), "application/pdf", f"Urkunden_{cid}.pdf")


class CalibrationView(WkView):
    def get(self, request, cid):
        require(self.actor(request, cid), *PRINT_ROLES)
        layout = self.runtime(cid).certificate_layout
        return download(render_calibration(layout), "application/pdf", "Urkunden_Probedruck.pdf")


class ResultsExcelView(WkView):
    def get(self, request, cid):
        require(self.actor(request, cid), *STAFF)
        workbook = results_workbook(self.runtime(cid).desk, class_codes=class_list(request.query_params.get("classes")))
        return download(workbook, XLSX_MEDIA_TYPE, f"Ergebnisse_{cid}.xlsx")


# ===================================================================== live & results
class EventsView(WkView):
    def get(self, request, cid):
        self.actor(request, cid)
        desk = self.runtime(cid).desk
        if request.query_params.get("latest") in ("1", "true"):    # a new screen starts from now
            return Response({"events": [], "cursor": desk.cursor})
        items, cursor = desk.events_since(int_param(request, "cursor", 0, 10**9, default=0))
        return Response({"events": to_json(items), "cursor": cursor})


class ResultsView(WkView):
    def get(self, request, cid, class_code):
        self.actor(request, cid)
        rt = self.runtime(cid)
        if class_code not in rt.competition.classes:
            raise exceptions.NotFound("unknown class")
        return Response(to_json(rt.desk.class_results(class_code)))


class TitleView(WkView):
    def get(self, request, cid, name):
        self.actor(request, cid)
        return Response(to_json(self.runtime(cid).desk.title(name)))
