"""FastAPI routes for the competition workflow. Rules live in ``domain``; this module
authenticates, translates requests into domain calls and journals accepted commands.

Conventions:
- Point values travel as strings ("1.2", "13.800"), never as JSON numbers.
- Session = HttpOnly cookie (signed JWT); mutating requests need the CSRF header
  ``X-CSRF-Token`` matching the ``wk_csrf`` cookie (double submit).
- Domain errors map to HTTP: PermissionDenied 403, InvalidState 409, PendingRuleError 409,
  ValueError 422, unknown id 404.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import hmac
import re
import secrets
from contextlib import asynccontextmanager
from typing import Literal

import yaml
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select

from api.db import Base, ClubInvite, CompetitionRow, JournalRow, StaffAccount, make_engine
from api.runtime import Runtime, actor_from_json, actor_to_json, to_json
from api.security import (CSRF_COOKIE, CSRF_HEADER, DUMMY_HASH, SESSION_COOKIE, FailureLimiter,
                          decode_session, encode_session, hash_password, token_hash, verify_password)
from api.settings import Settings
from domain.actors import Actor, Role
from domain.competition import parse_competition
from domain.errors import InvalidState, PendingRuleError, PermissionDenied, RegistrationClosed
from domain.registration import MAX_MUSIC_BYTES
from domain.certificates import CertificateLayout, certificates
from domain.rotation import build_riegen
from fileio.certificate_pdf import render_calibration, render_certificates
from fileio.excel import XLSX_MEDIA_TYPE, entry_template, read_entry_rows, results_workbook

STAFF_ROLES = {
    "organiser": Actor.organiser,
    "head_judge": Actor.head_judge,
    "appeals": Actor.appeals,
    "secretary": Actor.secretary,
}
STAFF = (Role.ORGANISER, Role.HEAD_JUDGE, Role.APPEALS, Role.SECRETARY)
MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
COMPETITION_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
MAX_IMPORT_BYTES = 5 * 1024 * 1024
PRINT_ROLES = (Role.ORGANISER, Role.SECRETARY, Role.HEAD_JUDGE)
AUDIO_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4"}

Short = Field(min_length=1, max_length=200)
Points = Field(min_length=1, max_length=12)


# ===================================================================== request bodies
class StaffLogin(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class ClubLogin(BaseModel):
    token: str = Field(min_length=16, max_length=200)


class SeatLogin(BaseModel):
    competition_id: str = Field(min_length=3, max_length=64)
    pin: str = Field(pattern=r"^\d{6}$")


class StaffCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,64}$")
    password: str = Field(min_length=12, max_length=256)
    role: Literal["organiser", "head_judge", "appeals", "secretary"]


class CompetitionCreate(BaseModel):
    config_yaml: str = Field(min_length=1, max_length=200_000)
    registration_deadline: dt.datetime

    @field_validator("registration_deadline")
    @classmethod
    def _aware(cls, value: dt.datetime) -> dt.datetime:
        if value.tzinfo is None:
            raise ValueError("registration_deadline needs a time zone offset")
        return value


class InviteCreate(BaseModel):
    club: str = Short


class EntryCreate(BaseModel):
    club: str = Short
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_year: int = Field(ge=1900, le=2100)
    class_code: str = Field(min_length=1, max_length=32)
    levels: dict[str, str] = Field(max_length=10)


class LevelsUpdate(BaseModel):
    levels: dict[str, str] = Field(max_length=10)


class OverrideCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    apparatus: str | None = Field(default=None, max_length=64)
    reason: str = Field(min_length=1, max_length=500)


class JudgeCreate(BaseModel):
    club: str = Short
    name: str = Short
    area: str = Field(min_length=1, max_length=8)
    license: str = Short
    excluded_apparatus: str | None = Field(default=None, max_length=64)


class PanelCreate(BaseModel):
    apparatus: str = Field(min_length=1, max_length=64)
    durchgang: int = Field(ge=1, le=20)
    seats: dict[str, list[str]] = Field(min_length=1, max_length=6)
    mode: Literal["devices", "paper"] = "devices"


class StartOrder(BaseModel):
    entry_ids: list[str] = Field(max_length=500)


class PinRequest(BaseModel):
    seat: str | None = Field(default=None, max_length=8)


class EntryRef(BaseModel):
    entry_id: str = Field(min_length=1, max_length=32)


class EMark(BaseModel):
    deduction: str = Points
    attempt: int = Field(default=1, ge=1, le=3)
    key: str | None = Field(default=None, max_length=100)


class PDifficulty(BaseModel):
    level: str = Field(min_length=1, max_length=8)
    wde: list[str] = Field(default_factory=list, max_length=20)
    attempt: int = Field(default=1, ge=1, le=3)


class VaultCode(BaseModel):
    code: str = Field(min_length=1, max_length=16)
    attempt: int = Field(default=1, ge=1, le=3)


class PointValue(BaseModel):
    value: str = Points
    attempt: int = Field(default=1, ge=1, le=3)


class PaperEntry(BaseModel):
    e_marks: dict[str, str] = Field(max_length=4)
    d: str | None = Field(default=None, max_length=12)
    neutral: str | None = Field(default=None, max_length=12)
    attempt: int = Field(default=1, ge=1, le=3)


class Correction(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
    attempt: int = Field(default=1, ge=1, le=3)
    d: str | None = Field(default=None, max_length=12)
    neutral: str | None = Field(default=None, max_length=12)
    e_marks: dict[str, str] | None = Field(default=None, max_length=4)


# ===================================================================== app state
class ApiState:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.engine, self.sessions = make_engine(settings.database_url)
        self.runtimes: dict[str, Runtime] = {}
        self.ready = False
        self._init_lock = asyncio.Lock()
        self._load_lock = asyncio.Lock()
        self.limiter = FailureLimiter(settings.pin_attempts_per_window, settings.pin_window_seconds)

    async def ensure_ready(self) -> None:
        if self.ready:
            return
        async with self._init_lock:
            if self.ready:
                return
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            s = self.settings
            if s.bootstrap_username and s.bootstrap_password:
                async with self.sessions() as db:
                    if not (await db.execute(select(func.count()).select_from(StaffAccount))).scalar():
                        db.add(StaffAccount(username=s.bootstrap_username, role="organiser",
                                            password_hash=hash_password(s.bootstrap_password)))
                        await db.commit()
            self.ready = True

    async def runtime(self, cid: str) -> Runtime:
        rt = self.runtimes.get(cid)
        if rt is not None and not rt.broken:
            return rt
        async with self._load_lock:
            rt = self.runtimes.get(cid)
            if rt is None or rt.broken:
                async with self.sessions() as db:
                    row = await db.get(CompetitionRow, cid)
                if row is None:
                    raise HTTPException(404, "competition not found")
                rt = await Runtime.load(self.sessions, row, self.settings.e_tolerance)
                self.runtimes[cid] = rt
        return rt


def _error(status: int, code: str):
    async def handler(_: Request, exc: Exception) -> JSONResponse:
        detail = str(exc.args[0]) if exc.args else code
        return JSONResponse({"detail": detail, "code": code}, status_code=status)
    return handler


# ===================================================================== factory
def create_api(settings: Settings | None = None) -> FastAPI:
    st = ApiState(settings or Settings.from_env())

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await st.engine.dispose()

    api = FastAPI(title="Turnwettkampf-Manager API v2", lifespan=lifespan)
    api.state.wk = st
    for exc, status, code in (
        (PermissionDenied, 403, "PERMISSION_DENIED"),
        (RegistrationClosed, 409, "REGISTRATION_CLOSED"),
        (InvalidState, 409, "INVALID_STATE"),
        (PendingRuleError, 409, "PENDING_RULE"),
        (ValueError, 422, "INVALID_VALUE"),
        (KeyError, 404, "NOT_FOUND"),
    ):
        api.add_exception_handler(exc, _error(status, code))

    # ----------------------------------------------------------------- auth helpers
    def client_key(request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if st.settings.trust_proxy and forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def start_session(response: Response, claims: dict) -> str:
        hours, secure = st.settings.session_hours, st.settings.cookie_secure
        csrf = secrets.token_urlsafe(24)
        response.set_cookie(SESSION_COOKIE, encode_session(claims, st.settings.secret_key, hours),
                            httponly=True, secure=secure, samesite="strict", max_age=hours * 3600, path="/")
        response.set_cookie(CSRF_COOKIE, csrf, httponly=False, secure=secure, samesite="strict",
                            max_age=hours * 3600, path="/")
        return csrf

    def check_csrf(request: Request) -> None:
        if request.method in MUTATING:
            cookie = request.cookies.get(CSRF_COOKIE, "")
            header = request.headers.get(CSRF_HEADER, "")
            if not cookie or not hmac.compare_digest(cookie, header):
                raise HTTPException(403, "CSRF token missing or wrong")

    async def resolve(request: Request, cid: str | None) -> Actor:
        await st.ensure_ready()
        claims = decode_session(request.cookies.get(SESSION_COOKIE, ""), st.settings.secret_key)
        if claims is None:
            raise HTTPException(401, "not logged in")
        check_csrf(request)
        kind = claims.get("kind")
        if kind == "staff":
            async with st.sessions() as db:
                account = await db.get(StaffAccount, claims["sid"])
            if account is None or not account.active:
                raise HTTPException(401, "account disabled")
            return STAFF_ROLES[account.role](account.username)
        if cid is None or claims.get("cid") != cid:
            raise HTTPException(403, "session belongs to another competition")
        if kind == "club":
            async with st.sessions() as db:
                invite = await db.get(ClubInvite, claims["inv"])
            if invite is None or invite.revoked:
                raise HTTPException(401, "invite revoked")
            return Actor.club_admin(invite.club, f"Meldung {invite.club}")
        if kind == "seat":
            return actor_from_json(claims["actor"])
        raise HTTPException(401, "unknown session")

    async def staff_actor(request: Request) -> Actor:
        actor = await resolve(request, None)
        if actor.role not in STAFF:
            raise HTTPException(403, "staff only")
        return actor

    async def comp_actor(request: Request, cid: str) -> Actor:
        return await resolve(request, cid)

    def require(actor: Actor, *roles: Role) -> None:
        if actor.role not in roles:
            raise PermissionDenied(f"requires one of {[r.value for r in roles]}")

    async def run(cid: str, actor: Actor | None, command: str, args: dict, content: bytes | None = None):
        rt = await st.runtime(cid)
        return await rt.execute(st.sessions, actor, command, args, content)

    # ----------------------------------------------------------------- auth
    @api.get("/health")
    async def health():
        return {"status": "ok"}

    @api.post("/auth/staff")
    async def login_staff(body: StaffLogin, request: Request, response: Response):
        await st.ensure_ready()
        key = "staff:" + client_key(request)
        if st.limiter.blocked(key):
            raise HTTPException(429, "too many failed logins, wait a few minutes")
        async with st.sessions() as db:
            account = (await db.execute(select(StaffAccount).where(StaffAccount.username == body.username))).scalars().first()
        ok = await asyncio.to_thread(verify_password, body.password, account.password_hash if account else DUMMY_HASH)
        if not (account and account.active and ok):
            st.limiter.fail(key)
            raise HTTPException(401, "wrong username or password")
        st.limiter.reset(key)
        csrf = start_session(response, {"kind": "staff", "sid": account.id})
        return {"kind": "staff", "role": account.role, "name": account.username, "csrf": csrf}

    @api.post("/auth/club")
    async def login_club(body: ClubLogin, request: Request, response: Response):
        await st.ensure_ready()
        key = "club:" + client_key(request)
        if st.limiter.blocked(key):
            raise HTTPException(429, "too many failed logins, wait a few minutes")
        async with st.sessions() as db:
            invite = await db.get(ClubInvite, token_hash(body.token))
        if invite is None or invite.revoked:
            st.limiter.fail(key)
            raise HTTPException(401, "invalid invite link")
        st.limiter.reset(key)
        csrf = start_session(response, {"kind": "club", "cid": invite.competition_id, "inv": invite.token_hash})
        return {"kind": "club", "club": invite.club, "competition_id": invite.competition_id, "csrf": csrf}

    @api.post("/auth/seat")
    async def login_seat(body: SeatLogin, request: Request, response: Response):
        await st.ensure_ready()
        key = "seat:" + client_key(request)
        if st.limiter.blocked(key):
            raise HTTPException(429, "too many failed PIN attempts, wait a few minutes")
        try:
            actor = await run(body.competition_id, None, "login", {"pin": body.pin})
        except (PermissionDenied, HTTPException):
            st.limiter.fail(key)
            raise HTTPException(401, "wrong PIN") from None
        st.limiter.reset(key)
        csrf = start_session(response, {"kind": "seat", "cid": body.competition_id, "actor": actor_to_json(actor)})
        return {"kind": "seat", "competition_id": body.competition_id, "panel": actor.panel, "seat": actor.seat,
                "apparatus": actor.apparatus, "durchgang": actor.durchgang,
                "roles": sorted(actor.seat_roles), "csrf": csrf}

    @api.post("/auth/logout")
    async def logout(response: Response):
        response.delete_cookie(SESSION_COOKIE, path="/")
        response.delete_cookie(CSRF_COOKIE, path="/")
        return {"ok": True}

    @api.get("/auth/me")
    async def me(request: Request):
        await st.ensure_ready()
        claims = decode_session(request.cookies.get(SESSION_COOKIE, ""), st.settings.secret_key)
        if claims is None:
            raise HTTPException(401, "not logged in")
        actor = await resolve(request, claims.get("cid"))
        return {"kind": claims["kind"], "competition_id": claims.get("cid"), "role": actor.role.value,
                "name": actor.name, "club": actor.club, "panel": actor.panel, "seat": actor.seat,
                "apparatus": actor.apparatus, "roles": sorted(actor.seat_roles)}

    @api.post("/staff", status_code=201)
    async def create_staff(body: StaffCreate, actor: Actor = Depends(staff_actor)):
        require(actor, Role.ORGANISER)
        async with st.sessions() as db:
            exists = (await db.execute(select(StaffAccount).where(StaffAccount.username == body.username))).scalars().first()
            if exists:
                raise HTTPException(409, "username taken")
            db.add(StaffAccount(username=body.username, role=body.role,
                                password_hash=await asyncio.to_thread(hash_password, body.password)))
            await db.commit()
        return {"username": body.username, "role": body.role}

    # ----------------------------------------------------------------- competitions
    @api.post("/competitions", status_code=201)
    async def create_competition(body: CompetitionCreate, actor: Actor = Depends(staff_actor)):
        require(actor, Role.ORGANISER)
        try:
            competition = parse_competition(body.config_yaml)
        except (yaml.YAMLError, KeyError, TypeError) as exc:
            raise ValueError(f"invalid competition YAML: {exc}") from None
        if not COMPETITION_ID.match(competition.id):
            raise ValueError("competition id: 3–64 characters a–z, 0–9, '-'")
        async with st.sessions() as db:
            if await db.get(CompetitionRow, competition.id):
                raise HTTPException(409, "competition id exists")
            db.add(CompetitionRow(id=competition.id, name=competition.name, config_yaml=body.config_yaml,
                                  registration_deadline=body.registration_deadline.isoformat()))
            await db.commit()
        return {"id": competition.id, "name": competition.name}

    @api.get("/competitions")
    async def list_competitions(actor: Actor = Depends(staff_actor)):
        async with st.sessions() as db:
            rows = (await db.execute(select(CompetitionRow).order_by(CompetitionRow.created_at))).scalars().all()
        return [{"id": r.id, "name": r.name, "registration_deadline": r.registration_deadline} for r in rows]

    @api.get("/competitions/{cid}")
    async def get_competition(cid: str, actor: Actor = Depends(comp_actor)):
        rt = await st.runtime(cid)
        c = rt.competition
        return {"id": c.id, "name": c.name, "season": c.season, "gender": c.gender, "ruleset": c.ruleset,
                "apparatus": c.apparatus, "registration_deadline": rt.registration.deadline.isoformat(),
                "classes": to_json(list(c.classes.values())), "titles": c.titles}

    @api.post("/competitions/{cid}/club-invites", status_code=201)
    async def create_invite(cid: str, body: InviteCreate, actor: Actor = Depends(staff_actor)):
        require(actor, Role.ORGANISER)
        await st.runtime(cid)
        token = secrets.token_urlsafe(32)
        async with st.sessions() as db:
            db.add(ClubInvite(token_hash=token_hash(token), competition_id=cid, club=body.club))
            await db.commit()
        return {"club": body.club, "token": token}

    @api.post("/competitions/{cid}/club-invites/revoke")
    async def revoke_invites(cid: str, body: InviteCreate, actor: Actor = Depends(staff_actor)):
        require(actor, Role.ORGANISER)
        async with st.sessions() as db:
            invites = (await db.execute(select(ClubInvite).where(
                ClubInvite.competition_id == cid, ClubInvite.club == body.club))).scalars().all()
            for invite in invites:
                invite.revoked = True
            await db.commit()
        return {"revoked": len(invites)}

    @api.get("/competitions/{cid}/export")
    async def export(cid: str, actor: Actor = Depends(staff_actor)):
        require(actor, Role.ORGANISER)
        async with st.sessions() as db:
            row = await db.get(CompetitionRow, cid)
            if row is None:
                raise HTTPException(404, "competition not found")
            journal = (await db.execute(select(JournalRow).where(JournalRow.competition_id == cid)
                                        .order_by(JournalRow.seq))).scalars().all()
        return {"competition": {"id": row.id, "config_yaml": row.config_yaml,
                                "registration_deadline": row.registration_deadline},
                "journal": [{"seq": j.seq, "at": j.at, "actor": j.actor, "command": j.command,
                             "args": j.args, "result": j.result} for j in journal]}

    # ----------------------------------------------------------------- registration
    P = "/competitions/{cid}"

    @api.post(P + "/registration/open")
    async def open_registration(cid: str, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "open", {})
        return {"ok": True}

    @api.post(P + "/entries", status_code=201)
    async def add_entry(cid: str, body: EntryCreate, actor: Actor = Depends(comp_actor)):
        return to_json(await run(cid, actor, "add_entry", body.model_dump()))

    @api.get(P + "/entries")
    async def list_entries(cid: str, issues: bool = False, actor: Actor = Depends(comp_actor)):
        rt = await st.runtime(cid)
        if actor.role is Role.CLUB:
            entries = rt.registration.entries(club=actor.club)
        elif actor.role in STAFF:
            entries = rt.registration.entries()
        else:
            raise PermissionDenied("not allowed to list entries")
        if issues:
            entries = [e for e in entries if e.issues]
        return to_json(entries)

    @api.get(P + "/entries/{eid}")
    async def get_entry(cid: str, eid: str, actor: Actor = Depends(comp_actor)):
        entry = (await st.runtime(cid)).registration.entry(eid)
        if not (actor.role in STAFF or (actor.role is Role.CLUB and actor.club == entry.club)):
            raise PermissionDenied("not allowed to see this entry")
        return to_json(entry)

    @api.put(P + "/entries/{eid}/levels")
    async def update_levels(cid: str, eid: str, body: LevelsUpdate, actor: Actor = Depends(comp_actor)):
        return to_json(await run(cid, actor, "update_levels", {"entry_id": eid, "levels": body.levels}))

    @api.delete(P + "/entries/{eid}")
    async def withdraw(cid: str, eid: str, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "withdraw", {"entry_id": eid})
        return {"ok": True}

    @api.post(P + "/entries/{eid}/overrides")
    async def override_issue(cid: str, eid: str, body: OverrideCreate, actor: Actor = Depends(comp_actor)):
        return to_json(await run(cid, actor, "override_issue", {"entry_id": eid, **body.model_dump()}))

    @api.put(P + "/entries/{eid}/music")
    async def upload_music(cid: str, eid: str, request: Request,
                           filename: str = Query(min_length=1, max_length=200),
                           actor: Actor = Depends(comp_actor)):
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > MAX_MUSIC_BYTES:
            raise HTTPException(413, f"music file larger than {MAX_MUSIC_BYTES} bytes")
        content = await request.body()
        stored = await run(cid, actor, "attach_music",
                           {"entry_id": eid, "filename": filename, "sha256": hashlib.sha256(content).hexdigest()},
                           content=content)
        return {"music": stored}

    @api.get(P + "/entries/{eid}/music")
    async def download_music(cid: str, eid: str, actor: Actor = Depends(comp_actor)):
        rt = await st.runtime(cid)
        entry = rt.registration.entry(eid)
        allowed = (actor.role in STAFF
                   or (actor.role is Role.CLUB and actor.club == entry.club)
                   or (actor.role is Role.JUDGE and actor.apparatus == "Boden"))
        if not allowed:
            raise PermissionDenied("not allowed to play this music")
        content = rt.registration.music_content(eid)
        if content is None or entry.music is None:
            raise HTTPException(404, "no music uploaded")
        media = AUDIO_TYPES.get(entry.music.rsplit(".", 1)[-1], "application/octet-stream")
        return Response(content, media_type=media, headers={
            "Content-Disposition": f'attachment; filename="{entry.music}"',
            "X-Content-Type-Options": "nosniff",
        })

    @api.post(P + "/judges", status_code=201)
    async def add_judge(cid: str, body: JudgeCreate, actor: Actor = Depends(comp_actor)):
        return to_json(await run(cid, actor, "add_judge", body.model_dump()))

    @api.get(P + "/judges")
    async def list_judges(cid: str, actor: Actor = Depends(comp_actor)):
        rt = await st.runtime(cid)
        if actor.role is Role.CLUB:
            return to_json(rt.registration.judges(club=actor.club))
        require(actor, *STAFF)
        return to_json(rt.registration.judges())

    @api.get(P + "/judge-quota")
    async def judge_quota(cid: str, actor: Actor = Depends(comp_actor)):
        quota = (await st.runtime(cid)).registration.judge_quota()
        if actor.role is Role.CLUB:
            quota = {k: v for k, v in quota.items() if k == actor.club}
        else:
            require(actor, *STAFF)
        return {club: {"required": q.required, "registered": q.registered, "fulfilled": q.fulfilled}
                for club, q in quota.items()}

    @api.post(P + "/start-numbers")
    async def start_numbers(cid: str, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "assign_start_numbers", {})
        return {"ok": True}

    @api.get(P + "/riegen")
    async def riegen(cid: str, max_size: int = Query(ge=1, le=50), actor: Actor = Depends(comp_actor)):
        require(actor, Role.ORGANISER, Role.HEAD_JUDGE)
        return build_riegen((await st.runtime(cid)).registration.entries(), max_size=max_size)

    # ----------------------------------------------------------------- panels
    def gymnast(rt: Runtime, entry_id: str, apparatus: str) -> dict:
        e = rt.registration.entry(entry_id)
        return {"entry_id": e.id, "name": f"{e.first_name} {e.last_name}", "club": e.club,
                "start_number": e.start_number, "class_code": e.class_code, "level": e.levels.get(apparatus),
                "status": rt.desk.status(entry_id=e.id, apparatus=apparatus)}

    @api.post(P + "/panels", status_code=201)
    async def create_panel(cid: str, body: PanelCreate, actor: Actor = Depends(comp_actor)):
        return {"panel": await run(cid, actor, "create_panel", body.model_dump())}

    @api.get(P + "/panels")
    async def list_panels(cid: str, actor: Actor = Depends(comp_actor)):
        require(actor, *STAFF)
        return to_json((await st.runtime(cid)).desk.panels())

    @api.get(P + "/panels/{pid}")
    async def get_panel(cid: str, pid: str, actor: Actor = Depends(comp_actor)):
        if not (actor.role in STAFF or (actor.role is Role.JUDGE and actor.panel == pid)):
            raise PermissionDenied("not your panel")
        rt = await st.runtime(cid)
        info = rt.desk.panel(pid)
        return {**to_json(info),
                "current": gymnast(rt, info.current, info.apparatus) if info.current else None,
                "queue": [gymnast(rt, e, info.apparatus) for e in info.start_order]}

    @api.put(P + "/panels/{pid}/start-order")
    async def set_start_order(cid: str, pid: str, body: StartOrder, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "set_start_order", {"panel": pid, "entry_ids": body.entry_ids})
        return {"ok": True}

    @api.post(P + "/panels/{pid}/pins")
    async def issue_pins(cid: str, pid: str, body: PinRequest, actor: Actor = Depends(comp_actor)):
        return {"pins": await run(cid, actor, "issue_pins", {"panel": pid, "seat": body.seat})}

    @api.post(P + "/panels/{pid}/defer")
    async def defer(cid: str, pid: str, body: EntryRef, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "defer", {"panel": pid, "entry_id": body.entry_id})
        return {"ok": True}

    @api.post(P + "/panels/{pid}/not-started")
    async def not_started(cid: str, pid: str, body: EntryRef, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "mark_not_started", {"panel": pid, "entry_id": body.entry_id})
        return {"ok": True}

    @api.post(P + "/panels/{pid}/start-signal")
    async def start_signal(cid: str, pid: str, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "start_signal", {"panel": pid})
        return {"ok": True}

    # ----------------------------------------------------------------- performances
    Q = P + "/performances/{eid}/{apparatus}"

    @api.get(Q)
    async def view(cid: str, eid: str, apparatus: str, attempt: int = Query(1, ge=1, le=3),
                   actor: Actor = Depends(comp_actor)):
        rt = await st.runtime(cid)
        return to_json(rt.desk.view(by=actor, entry_id=eid, apparatus=apparatus, attempt=attempt))

    @api.post(Q + "/e-marks")
    async def submit_e(cid: str, eid: str, apparatus: str, body: EMark, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "submit_e", {"entry_id": eid, "apparatus": apparatus, **body.model_dump()})
        return {"ok": True}

    @api.put(Q + "/p-difficulty")
    async def p_difficulty(cid: str, eid: str, apparatus: str, body: PDifficulty, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "set_p_difficulty", {"entry_id": eid, "apparatus": apparatus, **body.model_dump()})
        return {"ok": True}

    @api.put(Q + "/vault")
    async def vault(cid: str, eid: str, apparatus: str, body: VaultCode, actor: Actor = Depends(comp_actor)):
        if apparatus != "Sprung":
            raise ValueError("vault codes only on Sprung")
        await run(cid, actor, "set_vault", {"entry_id": eid, **body.model_dump()})
        return {"ok": True}

    @api.put(Q + "/d")
    async def set_d(cid: str, eid: str, apparatus: str, body: PointValue, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "set_d", {"entry_id": eid, "apparatus": apparatus, **body.model_dump()})
        return {"ok": True}

    @api.put(Q + "/neutral")
    async def set_neutral(cid: str, eid: str, apparatus: str, body: PointValue, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "set_neutral", {"entry_id": eid, "apparatus": apparatus, **body.model_dump()})
        return {"ok": True}

    @api.post(Q + "/confirm")
    async def confirm(cid: str, eid: str, apparatus: str, actor: Actor = Depends(comp_actor)):
        return to_json(await run(cid, actor, "confirm", {"entry_id": eid, "apparatus": apparatus}))

    @api.post(Q + "/paper-entry")
    async def paper_entry(cid: str, eid: str, apparatus: str, body: PaperEntry, actor: Actor = Depends(comp_actor)):
        await run(cid, actor, "paper_entry", {"entry_id": eid, "apparatus": apparatus, **body.model_dump()})
        return {"ok": True}

    @api.post(Q + "/corrections")
    async def correct(cid: str, eid: str, apparatus: str, body: Correction, actor: Actor = Depends(comp_actor)):
        return to_json(await run(cid, actor, "correct", {"entry_id": eid, "apparatus": apparatus, **body.model_dump()}))

    @api.get(Q + "/audit")
    async def audit(cid: str, eid: str, apparatus: str, actor: Actor = Depends(comp_actor)):
        require(actor, Role.ORGANISER, Role.HEAD_JUDGE, Role.APPEALS)
        return to_json((await st.runtime(cid)).desk.audit_log(entry_id=eid, apparatus=apparatus))

    # ----------------------------------------------------------------- files: import, print, export
    def _file(content: bytes, media_type: str, filename: str) -> Response:
        return Response(content, media_type=media_type, headers={
            "Content-Disposition": f'attachment; filename="{filename}"', "X-Content-Type-Options": "nosniff"})

    def _class_list(classes: str | None) -> list[str] | None:
        return [c.strip().upper() for c in classes.split(",") if c.strip()] if classes else None

    @api.post(P + "/entries-import")
    async def import_entries(cid: str, request: Request, actor: Actor = Depends(comp_actor)):
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > MAX_IMPORT_BYTES:
            raise HTTPException(413, "Excel file larger than 5 MB")
        content = await request.body()
        if len(content) > MAX_IMPORT_BYTES:
            raise HTTPException(413, "Excel file larger than 5 MB")
        rows, first_row = read_entry_rows(content)
        result = await run(cid, actor, "import_entries", {"rows": rows, "first_row": first_row})
        body = to_json(result)
        if result.errors:
            return JSONResponse({"detail": "the file has errors; nothing was imported", "code": "IMPORT_ERRORS",
                                 **body}, status_code=422)
        return body

    @api.get(P + "/entry-template.xlsx")
    async def download_template(cid: str, actor: Actor = Depends(comp_actor)):
        rt = await st.runtime(cid)
        return _file(entry_template(rt.competition), XLSX_MEDIA_TYPE, f"Anmeldung_{cid}.xlsx")

    @api.get(P + "/certificate-layout")
    async def get_layout(cid: str, actor: Actor = Depends(comp_actor)):
        require(actor, *PRINT_ROLES)
        return (await st.runtime(cid)).certificate_layout.to_dict()

    @api.put(P + "/certificate-layout")
    async def set_layout(cid: str, request: Request, actor: Actor = Depends(comp_actor)):
        data = await request.json()
        if not isinstance(data, dict):
            raise ValueError("layout must be a JSON object")
        CertificateLayout.from_dict(data)   # validate before journaling
        layout = await run(cid, actor, "set_certificate_layout", {"layout": data})
        return layout.to_dict()

    @api.get(P + "/certificates.pdf")
    async def print_certificates(cid: str, classes: str | None = Query(None, max_length=500),
                                 max_place: int | None = Query(None, ge=1, le=100),
                                 provisional: bool = False, actor: Actor = Depends(comp_actor)):
        require(actor, *PRINT_ROLES)
        rt = await st.runtime(cid)
        certs = certificates(rt.desk, rt.certificate_layout, class_codes=_class_list(classes),
                             max_place=max_place, allow_provisional=provisional)
        if not certs:
            raise HTTPException(404, "no ranked gymnasts for this selection")
        return _file(render_certificates(certs, rt.certificate_layout), "application/pdf", f"Urkunden_{cid}.pdf")

    @api.get(P + "/certificates-calibration.pdf")
    async def calibration(cid: str, actor: Actor = Depends(comp_actor)):
        require(actor, *PRINT_ROLES)
        rt = await st.runtime(cid)
        return _file(render_calibration(rt.certificate_layout), "application/pdf", "Urkunden_Probedruck.pdf")

    @api.get(P + "/results.xlsx")
    async def results_excel(cid: str, classes: str | None = Query(None, max_length=500),
                            actor: Actor = Depends(comp_actor)):
        require(actor, *STAFF)
        rt = await st.runtime(cid)
        return _file(results_workbook(rt.desk, class_codes=_class_list(classes)), XLSX_MEDIA_TYPE,
                     f"Ergebnisse_{cid}.xlsx")

    # ----------------------------------------------------------------- live & results
    @api.get(P + "/events")
    async def events(cid: str, cursor: int = Query(0, ge=0), actor: Actor = Depends(comp_actor)):
        items, next_cursor = (await st.runtime(cid)).desk.events_since(cursor)
        return {"events": to_json(items), "cursor": next_cursor}

    @api.get(P + "/results/{class_code}")
    async def results(cid: str, class_code: str, actor: Actor = Depends(comp_actor)):
        rt = await st.runtime(cid)
        if class_code not in rt.competition.classes:
            raise HTTPException(404, "unknown class")
        return to_json(rt.desk.class_results(class_code))

    @api.get(P + "/titles/{name}")
    async def title(cid: str, name: str, actor: Actor = Depends(comp_actor)):
        return to_json((await st.runtime(cid)).desk.title(name))

    return api
