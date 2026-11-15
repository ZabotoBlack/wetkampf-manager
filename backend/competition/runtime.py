"""One live ``Registration`` + ``JudgingDesk`` per competition, persisted as a journal.

Every accepted command is appended to the journal as (time, actor, command, args).
When a competition is first used in a process, the journal is replayed with the recorded
times, PINs and seat sessions, which rebuilds exactly the same state (domain ids are
sequential, so replay is deterministic). State lives in process memory, so the app must
run as a single process (Daphne in the container does).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import threading
from collections import deque
from dataclasses import asdict
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from domain.actors import Actor, Role
from domain.certificates import DEFAULT_LAYOUT, CertificateLayout
from domain.competition import parse_competition
from domain.errors import PermissionDenied
from domain.judging import JudgingDesk, random_pin, random_session
from domain.points import pts
from domain.registration import Registration

from .models import Blob, CompetitionRecord, JournalEntry

REGISTRATION_COMMANDS = {
    "open", "add_entry", "update_levels", "withdraw", "override_issue", "add_judge",
    "attach_music", "assign_start_numbers", "import_entries",
}
DESK_COMMANDS = {
    "create_panel", "set_start_order", "issue_pins", "login", "defer", "mark_not_started",
    "start_signal", "submit_e", "set_p_difficulty", "set_vault", "set_d", "set_neutral",
    "confirm", "paper_entry", "correct",
}


class MutableClock:
    def __init__(self) -> None:
        self.now = timezone.now()

    def __call__(self) -> dt.datetime:
        return self.now


def actor_to_json(actor: Actor) -> dict:
    data = asdict(actor)
    data["role"] = actor.role.value
    data["seat_roles"] = sorted(actor.seat_roles)
    return data


def actor_from_json(data: dict) -> Actor:
    return Actor(**{**data, "role": Role(data["role"]), "seat_roles": frozenset(data.get("seat_roles", ()))})


def to_json(value: Any) -> Any:
    """Domain values → JSON. Decimals become strings so no precision is lost."""
    if isinstance(value, Decimal):
        return str(pts(value))
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, (frozenset, set)):
        return sorted(to_json(v) for v in value)
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if isinstance(value, dict):
        return {str(k): to_json(v) for k, v in value.items()}
    if hasattr(value, "__dataclass_fields__"):
        return {k: to_json(getattr(value, k)) for k in value.__dataclass_fields__}
    if isinstance(getattr(value, "value", None), str):   # Enum
        return value.value
    return value


class CompetitionNotFound(LookupError):
    pass


class Runtime:
    def __init__(self, record: CompetitionRecord):
        self.competition_id = record.id
        self.competition = parse_competition(record.config_yaml)
        self.clock = MutableClock()
        self.registration = Registration(self.competition, deadline=record.registration_deadline, clock=self.clock)
        self._replay_pins: deque[str] = deque()
        self._replay_sessions: deque[str] = deque()
        tolerance = settings.WK_E_TOLERANCE
        self.desk = JudgingDesk(
            self.competition, self.registration, clock=self.clock,
            e_tolerance=None if tolerance is None else pts(tolerance),
            pin_factory=self._pin, session_factory=self._session,
        )
        self.certificate_layout: CertificateLayout = DEFAULT_LAYOUT
        self.lock = threading.Lock()
        self.seq = 0
        self.broken = False

    def _pin(self) -> str:
        return self._replay_pins.popleft() if self._replay_pins else random_pin()

    def _session(self) -> str:
        return self._replay_sessions.popleft() if self._replay_sessions else random_session()

    # --- applying commands -------------------------------------------------------
    def _apply(self, actor: Actor | None, command: str, args: dict, content: bytes | None) -> Any:
        if command == "login":
            return self.desk.login(**args)
        if command == "set_certificate_layout":
            if actor is None or actor.role not in (Role.ORGANISER, Role.SECRETARY):
                raise PermissionDenied("organiser or secretary only")
            self.certificate_layout = CertificateLayout.from_dict(args["layout"])
            return self.certificate_layout
        if command == "attach_music":
            call = {k: v for k, v in args.items() if k != "sha256"}
            return self.registration.attach_music(by=actor, content=content, **call)
        if command in REGISTRATION_COMMANDS:
            return getattr(self.registration, command)(by=actor, **args)
        if command in DESK_COMMANDS:
            return getattr(self.desk, command)(by=actor, **args)
        raise ValueError(f"unknown command {command!r}")

    @staticmethod
    def _journal_result(command: str, result: Any) -> dict | None:
        if command == "issue_pins":
            return {"pins": [[seat, pin] for seat, pin in result.items()]}
        if command == "login":
            return {"session": result.session}
        return None

    def execute(self, actor: Actor | None, command: str, args: dict, content: bytes | None = None) -> Any:
        with self.lock:
            if self.broken:
                raise RuntimeError("competition state is reloading; retry")
            at = timezone.now()
            self.clock.now = at
            result = self._apply(actor, command, args, content)   # domain errors propagate, nothing stored
            try:
                with transaction.atomic():
                    if content is not None:
                        Blob.objects.get_or_create(sha256=hashlib.sha256(content).hexdigest(),
                                                   defaults={"content": content})
                    JournalEntry.objects.create(
                        competition_id=self.competition_id, seq=self.seq + 1, at=at,
                        actor=actor_to_json(actor) if actor is not None else {}, command=command,
                        args=args, result=self._journal_result(command, result),
                    )
            except Exception:
                self.broken = True   # memory is ahead of the database: rebuild from the journal
                raise
            self.seq += 1
            return result

    # --- replay ------------------------------------------------------------------
    @classmethod
    def load(cls, record: CompetitionRecord) -> Runtime:
        runtime = cls(record)
        for entry in record.journal.order_by("seq"):
            content = None
            if entry.command == "attach_music":
                blob = Blob.objects.filter(sha256=entry.args["sha256"]).first()
                content = bytes(blob.content) if blob else None
            runtime.clock.now = entry.at
            if entry.command == "issue_pins":
                runtime._replay_pins.extend(pin for _, pin in entry.result["pins"])
            elif entry.command == "login":
                runtime._replay_sessions.append(entry.result["session"])
            actor = actor_from_json(entry.actor) if entry.actor else None
            try:
                runtime._apply(actor, entry.command, entry.args, content)
            except Exception as exc:
                raise RuntimeError(f"journal replay failed at {record.id}#{entry.seq} ({entry.command})") from exc
            runtime.seq = entry.seq
        return runtime


class Registry:
    """Live runtimes of this process, loaded on first use."""

    def __init__(self) -> None:
        self._runtimes: dict[str, Runtime] = {}
        self._lock = threading.Lock()

    def get(self, competition_id: str) -> Runtime:
        runtime = self._runtimes.get(competition_id)
        if runtime is not None and not runtime.broken:
            return runtime
        with self._lock:
            runtime = self._runtimes.get(competition_id)
            if runtime is None or runtime.broken:
                record = CompetitionRecord.objects.filter(pk=competition_id).first()
                if record is None:
                    raise CompetitionNotFound(competition_id)
                runtime = Runtime.load(record)
                self._runtimes[competition_id] = runtime
            return runtime

    def clear(self) -> None:
        """Forget all runtimes (tests; simulates a process restart)."""
        with self._lock:
            self._runtimes.clear()


registry = Registry()
