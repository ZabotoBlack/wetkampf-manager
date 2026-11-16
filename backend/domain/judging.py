"""The judging flow: panels, seat login, marks, D1 confirm, corrections, live events,
results. Specified by tests/spec/test_judging_flow.py and test_results_flow.py.

In-memory and framework-free. A persistence layer stores this state; the HTTP layer
only translates requests into these calls.
"""
from __future__ import annotations

import secrets
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from domain.actors import Actor, Role
from domain.audit import AuditEntry
from domain.competition import Competition
from domain.errors import InvalidState, PendingRuleError, PermissionDenied
from domain.points import ZERO, pts
from domain.ranking import TitleResult, allaround_total, competition_ranking
from domain.registration import Entry, Registration
from domain.scoring import Averaging, Score, best_vault, e_note, final_score

VAULT = "Sprung"
D_ROLES = ("D1", "D2")
E_ROLES = ("E1", "E2", "E3", "E4")
STEP = pts("0.05")
TEN = pts(10)
OPEN, CONFIRMED, NOT_STARTED = "open", "confirmed", "not_started"


def random_pin() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def random_session() -> str:
    return secrets.token_urlsafe(24)


@dataclass(frozen=True)
class Event:
    seq: int
    type: str
    panel: str | None
    entry_id: str | None
    data: dict[str, Any]


@dataclass(frozen=True)
class PerformanceView:
    status: str
    marks: dict[str, Decimal]
    missing: tuple[str, ...]
    d: Decimal | None
    neutral: Decimal
    e: Decimal | None
    final: Decimal | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ResultRow:
    entry_id: str
    place: int
    total: Decimal
    scores: dict[str, Decimal]
    complete: bool
    club: str
    name: str


@dataclass(frozen=True)
class PanelInfo:
    id: str
    apparatus: str
    durchgang: int
    mode: str
    seats: dict[str, frozenset[str]]
    start_order: tuple[str, ...]
    current: str | None


@dataclass
class _Attempt:
    marks: dict[str, Decimal] = field(default_factory=dict)
    d: Decimal | None = None          # direct D (Kür, paper entry, correction)
    level: str | None = None          # P-Stufen: performed level, if not the declared one
    wde: Decimal = ZERO
    vault: str | None = None          # P-Stufen vault code, if not the declared one
    neutral: Decimal = ZERO

    @property
    def touched(self) -> bool:
        return bool(self.marks) or self.d is not None or self.level is not None or self.vault is not None \
            or self.neutral != ZERO or self.wde != ZERO


@dataclass
class _Performance:
    attempts: dict[int, _Attempt]
    status: str = OPEN
    score: Score | None = None


@dataclass
class _Panel:
    id: str
    apparatus: str
    durchgang: int
    seats: dict[str, frozenset[str]]
    mode: str
    start_order: list[str] = field(default_factory=list)
    pins: dict[str, str] = field(default_factory=dict)   # seat -> pin

    @property
    def e_roles(self) -> tuple[str, ...]:
        roles = {r for rs in self.seats.values() for r in rs}
        return tuple(r for r in E_ROLES if r in roles)


class JudgingDesk:
    def __init__(self, competition: Competition, registration: Registration,
                 clock: Callable[[], datetime], e_tolerance: Decimal | None = None,
                 pin_factory: Callable[[], str] | None = None,
                 session_factory: Callable[[], str] | None = None):
        """``pin_factory``/``session_factory`` default to ``secrets``; a persistence layer
        injects recorded values to replay a journal deterministically."""
        self.competition = competition
        self._pin_factory = pin_factory or random_pin
        self._session_factory = session_factory or random_session
        self.registration = registration
        self._clock = clock
        self._tolerance = None if e_tolerance is None else pts(e_tolerance)
        self._averaging = Averaging.DTB_M if competition.gender == "M" else Averaging.DTB_W
        self._panels: dict[str, _Panel] = {}
        self._pins: dict[str, tuple[str, str]] = {}          # pin -> (panel, seat)
        self._sessions: dict[str, tuple[str, str]] = {}      # session -> (panel, seat)
        self._performances: dict[tuple[str, str], _Performance] = {}
        self._keys: dict[str, tuple] = {}
        self._audit: list[AuditEntry] = []
        self._events: list[Event] = []
        self._current: dict[str, str | None] = {}

    # ================================================================ helpers
    def _entry(self, entry_id: str) -> Entry:
        try:
            return self.registration.entry(entry_id)
        except KeyError:
            raise ValueError(f"unknown entry {entry_id!r}") from None

    def _perf(self, entry_id: str, apparatus: str) -> _Performance:
        if apparatus not in self.competition.apparatus:
            raise ValueError(f"unknown apparatus {apparatus!r}")
        self._entry(entry_id)
        key = (entry_id, apparatus)
        if key not in self._performances:
            count = 2 if apparatus == VAULT else 1
            self._performances[key] = _Performance(attempts={n: _Attempt() for n in range(1, count + 1)})
        return self._performances[key]

    def _attempt(self, perf: _Performance, attempt: int) -> _Attempt:
        if attempt not in perf.attempts:
            raise ValueError(f"attempt {attempt} not allowed here")
        return perf.attempts[attempt]

    def _open_perf(self, entry_id: str, apparatus: str) -> _Performance:
        perf = self._perf(entry_id, apparatus)
        if perf.status != OPEN:
            raise InvalidState(f"performance is {perf.status}")
        return perf

    def _seat(self, by: Actor) -> tuple[_Panel, frozenset[str]]:
        if by.role is not Role.JUDGE or by.session is None:
            raise PermissionDenied("not a judge seat")
        bound = self._sessions.get(by.session)
        if bound is None or bound != (by.panel, by.seat):
            raise PermissionDenied("seat session is not valid (re-seated or forged)")
        panel = self._panels[bound[0]]
        return panel, panel.seats[bound[1]]

    def _seat_at(self, by: Actor, entry_id: str, apparatus: str,
                 role: str | None = None) -> tuple[_Panel, frozenset[str]]:
        panel, roles = self._seat(by)
        if panel.apparatus != apparatus:
            raise PermissionDenied("seat belongs to another apparatus")
        if role is not None and role not in roles:
            raise PermissionDenied(f"{role} only")
        if entry_id not in panel.start_order:
            raise ValueError("gymnast is not in this panel's start order")
        return panel, roles

    def _panel_d1(self, by: Actor, panel_id: str) -> _Panel:
        panel, roles = self._seat(by)
        if panel.id != panel_id or "D1" not in roles:
            raise PermissionDenied("D1 of this panel only")
        return panel

    def _paper_panel(self, entry_id: str, apparatus: str) -> _Panel:
        for panel in self._panels.values():
            if panel.mode == "paper" and panel.apparatus == apparatus and entry_id in panel.start_order:
                return panel
        raise InvalidState("no paper panel for this gymnast and apparatus")

    def _panel_for(self, entry_id: str, apparatus: str) -> _Panel:
        for panel in self._panels.values():
            if panel.apparatus == apparatus and entry_id in panel.start_order:
                return panel
        raise InvalidState("gymnast is not on any panel for this apparatus")

    def _require(self, by: Actor, *roles: Role) -> None:
        if by.role not in roles:
            raise PermissionDenied(f"requires one of {[r.value for r in roles]}")

    def _log(self, by: Actor, action: str, entry_id: str | None, apparatus: str | None, **kwargs) -> None:
        self._audit.append(AuditEntry(at=self._clock(), actor=by.name, role=by.role.value, action=action,
                                      entry_id=entry_id, apparatus=apparatus, **kwargs))

    def _emit(self, type_: str, panel: str | None, entry_id: str | None, **data) -> None:
        self._events.append(Event(seq=len(self._events) + 1, type=type_, panel=panel, entry_id=entry_id, data=data))

    def _refresh_queues(self) -> None:
        for panel in self._panels.values():
            now = self.current(panel.id)
            if self._current.get(panel.id, "<unset>") != now:
                self._current[panel.id] = now
                self._emit("current_changed", panel.id, now, apparatus=panel.apparatus)

    # ================================================================ scoring
    def _program(self, entry: Entry) -> str:
        return self.competition.classes[entry.class_code].program

    def _d(self, entry: Entry, apparatus: str, att: _Attempt) -> Decimal:
        if att.d is not None:
            return att.d
        if not self._program(entry).startswith("P_"):
            raise InvalidState("D-Note has not been entered")
        if apparatus == VAULT:
            return self.competition.vault_d(att.vault or entry.levels[VAULT])
        level = att.level or entry.levels[apparatus]
        return max(ZERO, pts(int(level[1:])) - att.wde)

    def _complete(self, panel: _Panel, att: _Attempt) -> bool:
        return all(r in att.marks for r in panel.e_roles)

    def _attempt_score(self, entry: Entry, apparatus: str, panel: _Panel, att: _Attempt) -> Score:
        if not self._complete(panel, att):
            raise InvalidState("E-marks are missing")
        e = e_note([att.marks[r] for r in panel.e_roles], self._averaging)
        return final_score(d=self._d(entry, apparatus, att), e=e, neutral=att.neutral)

    def _score(self, entry_id: str, apparatus: str, panel: _Panel, perf: _Performance) -> Score:
        entry = self._entry(entry_id)
        scores = []
        for number, att in sorted(perf.attempts.items()):
            if number == 1 or att.touched:
                scores.append(self._attempt_score(entry, apparatus, panel, att))
        return best_vault(scores)

    def _publish(self, entry_id: str, apparatus: str, perf: _Performance, score: Score, event: str,
                 panel: _Panel) -> None:
        perf.score = score
        self._emit(event, panel.id, entry_id, apparatus=apparatus, d=score.d, e=score.e,
                   neutral=score.neutral, final=score.final)

    @staticmethod
    def _deduction(value) -> Decimal:
        value = pts(value)
        if not ZERO <= value <= TEN or value % STEP != 0:
            raise ValueError("E-deduction must be 0.00–10.00 in steps of 0.05")
        return value

    @staticmethod
    def _non_negative(value) -> Decimal:
        value = pts(value)
        if value < 0:
            raise ValueError("value must not be negative")
        return value

    # ================================================================ panels & seats
    def create_panel(self, by: Actor, apparatus: str, durchgang: int,
                     seats: Mapping[str, Sequence[str]], mode: str = "devices") -> str:
        self._require(by, Role.HEAD_JUDGE, Role.ORGANISER)
        if apparatus not in self.competition.apparatus:
            raise ValueError(f"unknown apparatus {apparatus!r}")
        if mode not in ("devices", "paper"):
            raise ValueError("mode must be 'devices' or 'paper'")
        all_roles = [r for rs in seats.values() for r in rs]
        if not seats or any(not rs for rs in seats.values()):
            raise ValueError("every seat needs at least one role")
        if set(all_roles) - set(D_ROLES + E_ROLES):
            raise ValueError(f"unknown roles {sorted(set(all_roles) - set(D_ROLES + E_ROLES))}")
        if len(all_roles) != len(set(all_roles)):
            raise ValueError("a role can only be held once per panel")
        e_count = sum(r in E_ROLES for r in all_roles)
        if "D1" not in all_roles or e_count == 0:
            raise ValueError("a panel needs D1 and at least one E-judge")
        if self._averaging is Averaging.DTB_W and e_count == 3:
            raise ValueError("GTw panels have 1, 2 or 4 E-judges")
        panel_id = f"{apparatus}-DG{durchgang}-{len(self._panels) + 1}"
        self._panels[panel_id] = _Panel(id=panel_id, apparatus=apparatus, durchgang=durchgang,
                                        seats={s: frozenset(rs) for s, rs in seats.items()}, mode=mode)
        return panel_id

    def set_start_order(self, by: Actor, panel: str, entry_ids: Sequence[str]) -> None:
        self._require(by, Role.HEAD_JUDGE, Role.ORGANISER)
        for entry_id in entry_ids:
            self._entry(entry_id)
        self._panels[panel].start_order = list(entry_ids)
        self._refresh_queues()

    def issue_pins(self, by: Actor, panel: str, seat: str | None = None) -> dict[str, str]:
        self._require(by, Role.HEAD_JUDGE, Role.ORGANISER)
        p = self._panels[panel]
        if p.mode != "devices":
            raise InvalidState("paper panels have no seat logins")
        targets = [seat] if seat is not None else list(p.seats)
        issued = {}
        for s in targets:
            if s not in p.seats:
                raise ValueError(f"unknown seat {s!r}")
            old = p.pins.pop(s, None)
            if old is not None:
                self._pins.pop(old, None)
            self._sessions = {k: v for k, v in self._sessions.items() if v != (panel, s)}
            pin = self._new_pin()
            self._pins[pin] = (panel, s)
            p.pins[s] = pin
            issued[s] = pin
        return issued

    def _new_pin(self) -> str:
        while True:
            pin = self._pin_factory()
            if pin not in self._pins:
                return pin

    def login(self, pin: str) -> Actor:
        bound = self._pins.get(pin)
        if bound is None:
            raise PermissionDenied("unknown PIN")
        panel = self._panels[bound[0]]
        session = self._session_factory()
        self._sessions[session] = bound
        return Actor(role=Role.JUDGE, name=f"{panel.apparatus} {bound[1]} (DG {panel.durchgang})",
                     apparatus=panel.apparatus, durchgang=panel.durchgang, panel=panel.id,
                     seat=bound[1], seat_roles=panel.seats[bound[1]], session=session)

    def panel(self, panel_id: str) -> PanelInfo:
        p = self._panels[panel_id]
        return PanelInfo(id=p.id, apparatus=p.apparatus, durchgang=p.durchgang, mode=p.mode,
                         seats=dict(p.seats), start_order=tuple(p.start_order), current=self.current(p.id))

    def panels(self) -> list[PanelInfo]:
        return [self.panel(pid) for pid in self._panels]

    # ================================================================ queue
    def current(self, panel: str) -> str | None:
        p = self._panels[panel]
        for entry_id in p.start_order:
            if self._perf(entry_id, p.apparatus).status == OPEN:
                return entry_id
        return None

    def defer(self, by: Actor, panel: str, entry_id: str) -> None:
        p = self._panel_d1(by, panel)
        if entry_id not in p.start_order:
            raise ValueError("gymnast is not in this panel's start order")
        self._open_perf(entry_id, p.apparatus)
        p.start_order.remove(entry_id)
        p.start_order.append(entry_id)
        self._log(by, "defer", entry_id, p.apparatus)
        self._refresh_queues()

    def mark_not_started(self, by: Actor, panel: str, entry_id: str) -> None:
        p = self._panel_d1(by, panel)
        if entry_id not in p.start_order:
            raise ValueError("gymnast is not in this panel's start order")
        self._open_perf(entry_id, p.apparatus).status = NOT_STARTED
        self._log(by, "not_started", entry_id, p.apparatus)
        self._refresh_queues()

    def start_signal(self, by: Actor, panel: str) -> None:
        p = self._panel_d1(by, panel)
        entry_id = self.current(panel)
        if entry_id is None:
            raise InvalidState("nobody is waiting at this apparatus")
        music = self._entry(entry_id).music if p.apparatus == "Boden" else None
        self._emit("start_signal", panel, entry_id, apparatus=p.apparatus, music=music)

    # ================================================================ marks & D1 input
    def submit_e(self, by: Actor, entry_id: str, apparatus: str, deduction, attempt: int = 1,
                 key: str | None = None) -> None:
        panel, roles = self._seat_at(by, entry_id, apparatus)
        e_roles = [r for r in panel.e_roles if r in roles]
        if not e_roles:
            raise PermissionDenied("this seat gives no E-marks")
        role = e_roles[0]
        perf = self._perf(entry_id, apparatus)
        att = self._attempt(perf, attempt)
        value = self._deduction(deduction)
        fingerprint = (entry_id, apparatus, attempt, role, value)
        if key is not None and key in self._keys:
            if self._keys[key] != fingerprint:
                raise ValueError("idempotency key reused for a different mark")
            return
        if perf.status != OPEN:
            raise InvalidState(f"performance is {perf.status}")
        old = att.marks.get(role)
        att.marks[role] = value
        if key is not None:
            self._keys[key] = fingerprint
        self._log(by, "e_mark", entry_id, apparatus, field=role, old=old, new=value)
        self._emit("mark_received", panel.id, entry_id, apparatus=apparatus, attempt=attempt, role=role)

    def set_p_difficulty(self, by: Actor, entry_id: str, apparatus: str, level: str,
                         wde: Sequence = (), attempt: int = 1) -> None:
        self._seat_at(by, entry_id, apparatus, role="D1")
        entry = self._entry(entry_id)
        if not self._program(entry).startswith("P_") or apparatus == VAULT:
            raise ValueError("P-Stufen difficulty applies to P classes outside the vault")
        if level not in self.competition.allowed_levels(entry.class_code, apparatus):
            raise ValueError(f"{level} is not allowed in {entry.class_code} on {apparatus}")
        total_wde = sum((self._non_negative(v) for v in wde), ZERO)
        att = self._attempt(self._open_perf(entry_id, apparatus), attempt)
        old = (att.level or entry.levels[apparatus], att.wde)
        att.level, att.wde = level, total_wde
        self._log(by, "difficulty", entry_id, apparatus, field="level/wde", old=old, new=(level, total_wde))

    def set_vault(self, by: Actor, entry_id: str, code: str, attempt: int = 1) -> None:
        self._seat_at(by, entry_id, VAULT, role="D1")
        entry = self._entry(entry_id)
        if not self._program(entry).startswith("P_"):
            raise ValueError("vault codes apply to P classes; enter D directly for Kür")
        if code not in self.competition.allowed_levels(entry.class_code, VAULT):
            raise ValueError(f"vault {code} is not allowed in {entry.class_code}")
        att = self._attempt(self._open_perf(entry_id, VAULT), attempt)
        old = att.vault or entry.levels[VAULT]
        att.vault = code
        self._log(by, "difficulty", entry_id, VAULT, field="vault", old=old, new=code)

    def set_d(self, by: Actor, entry_id: str, apparatus: str, value, attempt: int = 1) -> None:
        self._seat_at(by, entry_id, apparatus, role="D1")
        if self._program(self._entry(entry_id)).startswith("P_"):
            raise ValueError("P-Stufen D comes from the level (use set_p_difficulty / set_vault)")
        value = self._non_negative(value)
        att = self._attempt(self._open_perf(entry_id, apparatus), attempt)
        old, att.d = att.d, value
        self._log(by, "difficulty", entry_id, apparatus, field="d", old=old, new=value)

    def set_neutral(self, by: Actor, entry_id: str, apparatus: str, value, attempt: int = 1) -> None:
        self._seat_at(by, entry_id, apparatus, role="D1")
        value = self._non_negative(value)
        att = self._attempt(self._open_perf(entry_id, apparatus), attempt)
        old, att.neutral = att.neutral, value
        self._log(by, "neutral", entry_id, apparatus, field="neutral", old=old, new=value)

    # ================================================================ view & confirm
    def view(self, by: Actor, entry_id: str, apparatus: str, attempt: int = 1) -> PerformanceView:
        if by.role is Role.JUDGE:
            panel, roles = self._seat_at(by, entry_id, apparatus)
            own_e = [r for r in panel.e_roles if r in roles]
            hidden = "D1" not in roles and any(r not in self._attempt(self._perf(entry_id, apparatus), attempt).marks
                                               for r in own_e)
        elif by.role in (Role.ORGANISER, Role.HEAD_JUDGE, Role.APPEALS, Role.SECRETARY):
            panel, hidden = self._panel_for(entry_id, apparatus), False
        else:
            raise PermissionDenied("not allowed to view judge marks")
        perf = self._perf(entry_id, apparatus)
        att = self._attempt(perf, attempt)
        missing = tuple(r for r in panel.e_roles if r not in att.marks)
        if hidden:
            return PerformanceView(perf.status, {}, missing, None, att.neutral, None, None, ())
        entry = self._entry(entry_id)
        try:
            d = self._d(entry, apparatus, att)
        except (InvalidState, PendingRuleError):   # D not entered yet / D-value not defined yet
            d = None
        e = final = None
        if not missing:
            e = e_note([att.marks[r] for r in panel.e_roles], self._averaging)
            if d is not None:
                final = final_score(d=d, e=e, neutral=att.neutral).final
        warnings = ()
        values = list(att.marks.values())
        if self._tolerance is not None and len(values) >= 2 and max(values) - min(values) > self._tolerance:
            warnings = ("E_TOLERANCE",)
        return PerformanceView(perf.status, dict(sorted(att.marks.items())), missing, d, att.neutral, e, final,
                               warnings)

    def difficulty(self, by: Actor, entry_id: str, apparatus: str, attempt: int = 1) -> dict[str, Any]:
        """D1's inputs for one attempt, so a reloaded D1 screen shows them again: performed
        level / vault (None = the declared one), W.d.E. total and a directly entered D."""
        if by.role is Role.JUDGE:
            self._seat_at(by, entry_id, apparatus, role="D1")
        elif by.role not in (Role.ORGANISER, Role.HEAD_JUDGE, Role.APPEALS, Role.SECRETARY):
            raise PermissionDenied("not allowed to view D1 inputs")
        att = self._attempt(self._perf(entry_id, apparatus), attempt)
        return {"level": att.level, "wde": att.wde, "vault": att.vault, "d": att.d}

    def confirm(self, by: Actor, entry_id: str, apparatus: str) -> Score:
        if by.role is Role.SECRETARY:
            panel = self._paper_panel(entry_id, apparatus)
        else:
            panel, _ = self._seat_at(by, entry_id, apparatus, role="D1")
        perf = self._open_perf(entry_id, apparatus)
        score = self._score(entry_id, apparatus, panel, perf)   # raises before any change
        perf.status = CONFIRMED
        self._log(by, "confirm", entry_id, apparatus, new=score.final)
        self._publish(entry_id, apparatus, perf, score, "score_published", panel)
        self._refresh_queues()
        return score

    def status(self, entry_id: str, apparatus: str) -> str:
        return self._perf(entry_id, apparatus).status

    def published(self, entry_id: str, apparatus: str) -> Score | None:
        perf = self._perf(entry_id, apparatus)
        return perf.score if perf.status == CONFIRMED else None

    # ================================================================ fallback & corrections
    def paper_entry(self, by: Actor, entry_id: str, apparatus: str, e_marks: Mapping[str, Any],
                    d=None, neutral=None, attempt: int = 1) -> None:
        self._require(by, Role.SECRETARY)
        panel = self._paper_panel(entry_id, apparatus)
        if set(e_marks) - set(panel.e_roles):
            raise ValueError(f"panel E-roles are {panel.e_roles}")
        marks = {r: self._deduction(v) for r, v in e_marks.items()}
        new_d = None if d is None else self._non_negative(d)
        new_neutral = None if neutral is None else self._non_negative(neutral)
        att = self._attempt(self._open_perf(entry_id, apparatus), attempt)
        att.marks = marks
        if new_d is not None:
            att.d = new_d
        if new_neutral is not None:
            att.neutral = new_neutral
        self._log(by, "paper_entry", entry_id, apparatus,
                  new={"marks": marks, "d": new_d, "neutral": new_neutral, "attempt": attempt})

    def correct(self, by: Actor, entry_id: str, apparatus: str, reason: str, *, attempt: int = 1,
                d=None, neutral=None, e_marks: Mapping[str, Any] | None = None) -> Score:
        if by.role is Role.JUDGE:
            panel, _ = self._seat_at(by, entry_id, apparatus, role="D1")
        elif by.role in (Role.HEAD_JUDGE, Role.APPEALS):
            panel = self._panel_for(entry_id, apparatus)
        else:
            raise PermissionDenied("only D1, the Kampfrichtereinsatzleitung or the Schiedsgericht may correct")
        if not reason or not reason.strip():
            raise ValueError("a correction needs a reason")
        perf = self._perf(entry_id, apparatus)
        if perf.status != CONFIRMED:
            raise InvalidState("only published scores are corrected")
        att = self._attempt(perf, attempt)
        entry = self._entry(entry_id)
        changes: list[tuple[str, Any, Any]] = []
        new_marks = dict(att.marks)
        for role, value in (e_marks or {}).items():
            if role not in panel.e_roles:
                raise ValueError(f"panel E-roles are {panel.e_roles}")
            new_marks[role] = self._deduction(value)
            changes.append((role, att.marks.get(role), new_marks[role]))
        new_d = None if d is None else self._non_negative(d)
        if new_d is not None:
            changes.append(("d", self._d(entry, apparatus, att), new_d))
        new_neutral = None if neutral is None else self._non_negative(neutral)
        if new_neutral is not None:
            changes.append(("neutral", att.neutral, new_neutral))
        if not changes:
            raise ValueError("nothing to correct")
        backup = (dict(att.marks), att.d, att.neutral)
        att.marks = new_marks
        att.d = new_d if new_d is not None else att.d
        att.neutral = new_neutral if new_neutral is not None else att.neutral
        try:
            score = self._score(entry_id, apparatus, panel, perf)
        except Exception:
            att.marks, att.d, att.neutral = backup
            raise
        for field_name, old, new in changes:
            self._log(by, "correction", entry_id, apparatus, field=field_name, old=old, new=new,
                      reason=reason.strip())
        self._publish(entry_id, apparatus, perf, score, "score_corrected", panel)
        return score

    def audit_log(self, entry_id: str, apparatus: str) -> list[AuditEntry]:
        return [a for a in self._audit if a.entry_id == entry_id and a.apparatus == apparatus]

    @property
    def cursor(self) -> int:
        """Sequence number of the latest event (0 before the first)."""
        return self._events[-1].seq if self._events else 0

    def events_since(self, cursor: int) -> tuple[list[Event], int]:
        events = [e for e in self._events if e.seq > cursor]
        return events, (events[-1].seq if events else cursor)

    # ================================================================ results
    def class_results(self, class_code: str) -> list[ResultRow]:
        rows = []
        for entry in self.registration.entries():
            if entry.class_code != class_code:
                continue
            scores, done = {}, True
            for app in self.competition.apparatus:
                perf = self._perf(entry.id, app)
                if perf.status == CONFIRMED:
                    scores[app] = perf.score.final
                elif perf.status == OPEN:
                    done = False
            if scores:
                rows.append((entry, scores, done, allaround_total(list(scores.values()))))
        places = competition_ranking({entry.id: total for entry, _, _, total in rows})
        result = [
            ResultRow(entry_id=entry.id, place=places[entry.id], total=total, scores=scores, complete=done,
                      club=entry.club, name=f"{entry.first_name} {entry.last_name}")
            for entry, scores, done, total in rows
        ]
        names = {e.id: (e.last_name, e.first_name) for e in self.registration.entries()}
        return sorted(result, key=lambda r: (r.place, names[r.entry_id]))

    def title(self, name: str) -> TitleResult:
        codes = {code for group in self.competition.titles[name] for code in group}
        totals = {code: {r.entry_id: r.total for r in self.class_results(code)} for code in codes}
        return self.competition.title(name, totals)
