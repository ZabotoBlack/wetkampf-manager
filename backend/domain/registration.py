"""Registration: club portal + organiser. Specified by tests/spec/test_registration.py."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from domain.actors import Actor, Role
from domain.audit import AuditEntry
from domain.bulk_import import ImportResult, identity, parse_rows
from domain.competition import Competition, Issue
from domain.errors import PermissionDenied, RegistrationClosed

MAX_MUSIC_BYTES = 15 * 1024 * 1024
JUDGE_AREAS = {"P", "LK"}
_GERMAN = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})


@dataclass(frozen=True)
class Entry:
    id: str
    club: str
    first_name: str
    last_name: str
    birth_year: int
    class_code: str
    levels: dict[str, str]
    late: bool = False
    issues: tuple[Issue, ...] = ()
    music: str | None = None
    start_number: int | None = None


@dataclass(frozen=True)
class Judge:
    id: str
    club: str
    name: str
    area: str
    license: str
    excluded_apparatus: str | None = None


@dataclass(frozen=True)
class Quota:
    required: int
    registered: int

    @property
    def fulfilled(self) -> bool:
        return self.registered >= self.required


def _slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.translate(_GERMAN))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")


def music_filename(club: str, last_name: str, first_name: str, extension: str) -> str:
    """Ausschreibung: ``Verein_Nachname_Vorname``; safe for any file system."""
    ext = _slug(extension.lower())
    return f"{_slug(club)}_{_slug(last_name)}_{_slug(first_name)}.{ext}"


def _audio_extension(filename: str, content: bytes) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    head = content[:12]
    ok = {
        "mp3": head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0),
        "wav": head[:4] == b"RIFF" and head[8:12] == b"WAVE",
        "m4a": head[4:8] == b"ftyp",
    }
    if ext not in ok:
        raise ValueError(f"unsupported music format: .{ext}")
    if not ok[ext]:
        raise ValueError("file content is not a valid audio file")
    return ext


class Registration:
    def __init__(self, competition: Competition, deadline: datetime, clock: Callable[[], datetime]):
        self.competition = competition
        self.deadline = deadline
        self._clock = clock
        self._open = False
        self._entries: dict[str, Entry] = {}
        self._overrides: dict[str, set[tuple[str, str | None]]] = {}
        self._judges: dict[str, Judge] = {}
        self._music: dict[str, bytes] = {}
        self._audit: list[AuditEntry] = []
        self._seq = 0

    # --- permissions -------------------------------------------------------------
    def _require_organiser(self, by: Actor) -> None:
        if by.role is not Role.ORGANISER:
            raise PermissionDenied("organiser only")

    def _require_writer(self, by: Actor, club: str) -> bool:
        """Organiser any time after opening; a club for itself until the deadline. Returns 'late'."""
        if by.role is Role.ORGANISER:
            if not self._open:
                raise RegistrationClosed("registration is not open")
            return self._clock() > self.deadline
        if by.role is not Role.CLUB or by.club != club:
            raise PermissionDenied("clubs may only register for themselves")
        if not self._open or self._clock() > self.deadline:
            raise RegistrationClosed("registration is closed")
        return False

    def _log(self, by: Actor, action: str, entry_id: str | None = None, **kwargs) -> None:
        self._audit.append(AuditEntry(at=self._clock(), actor=by.name, role=by.role.value,
                                      action=action, entry_id=entry_id, **kwargs))

    def _next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}{self._seq:05d}"

    def _issues(self, entry_id: str, class_code: str, birth_year: int, levels: Mapping[str, str]) -> tuple[Issue, ...]:
        overridden = self._overrides.get(entry_id, set())
        return tuple(i for i in self.competition.check_entry(class_code, birth_year, levels)
                     if (i.code, i.apparatus) not in overridden)

    # --- lifecycle ---------------------------------------------------------------
    @property
    def is_open(self) -> bool:
        """Opened by the organiser (clubs are also bound by the deadline)."""
        return self._open

    def open(self, by: Actor) -> None:
        self._require_organiser(by)
        self._open = True
        self._log(by, "open_registration")

    # --- entries -----------------------------------------------------------------
    def add_entry(self, by: Actor, club: str, first_name: str, last_name: str, birth_year: int,
                  class_code: str, levels: Mapping[str, str]) -> Entry:
        late = self._require_writer(by, club)
        if class_code not in self.competition.classes:
            raise ValueError(f"unknown class {class_code!r}")
        return self._create_entry(by, club, first_name, last_name, birth_year, class_code, levels, late)

    def _create_entry(self, by: Actor, club: str, first_name: str, last_name: str, birth_year: int,
                      class_code: str, levels: Mapping[str, str], late: bool) -> Entry:
        entry_id = self._next_id("E")
        entry = Entry(id=entry_id, club=club, first_name=first_name, last_name=last_name,
                      birth_year=birth_year, class_code=class_code, levels=dict(levels), late=late,
                      issues=self._issues(entry_id, class_code, birth_year, levels))
        self._entries[entry_id] = entry
        self._log(by, "add_entry", entry_id)
        return entry

    def import_entries(self, by: Actor, rows: Sequence[Mapping[str, Any]], first_row: int = 2) -> ImportResult:
        """Bulk registration. Any row error → nothing is imported; known gymnasts are skipped."""
        actor_club = by.club if by.role is Role.CLUB else None
        late = self._require_writer(by, actor_club or "")
        drafts, errors = parse_rows(self.competition, rows, first_row, actor_club)
        if errors:
            return ImportResult(created=(), skipped=(), errors=tuple(errors))
        known = {identity(e.club, e.first_name, e.last_name, e.birth_year) for e in self._entries.values()}
        created, skipped = [], []
        for draft in drafts:
            if draft.key in known:
                skipped.append(draft.row)
                continue
            known.add(draft.key)
            created.append(self._create_entry(by, draft.club, draft.first_name, draft.last_name,
                                              draft.birth_year, draft.class_code, draft.levels, late))
        self._log(by, "import_entries", field="entries", new=len(created))
        return ImportResult(created=tuple(created), skipped=tuple(skipped), errors=())

    def entry(self, entry_id: str) -> Entry:
        return self._entries[entry_id]

    def entries(self, club: str | None = None) -> list[Entry]:
        return [e for e in self._entries.values() if club is None or e.club == club]

    def entries_with_issues(self) -> list[Entry]:
        return [e for e in self._entries.values() if e.issues]

    def update_levels(self, by: Actor, entry_id: str, levels: Mapping[str, str]) -> Entry:
        entry = self._entries[entry_id]
        self._require_writer(by, entry.club)
        updated = replace(entry, levels=dict(levels),
                          issues=self._issues(entry_id, entry.class_code, entry.birth_year, levels))
        self._entries[entry_id] = updated
        self._log(by, "update_levels", entry_id, field="levels", old=entry.levels, new=updated.levels)
        return updated

    def withdraw(self, by: Actor, entry_id: str) -> None:
        entry = self._entries[entry_id]
        self._require_writer(by, entry.club)
        del self._entries[entry_id]
        self._music.pop(entry_id, None)
        self._log(by, "withdraw", entry_id)

    def override_issue(self, by: Actor, entry_id: str, code: str, apparatus: str | None, reason: str) -> Entry:
        self._require_organiser(by)
        if not reason or not reason.strip():
            raise ValueError("an override needs a reason")
        entry = self._entries[entry_id]
        if not any(i.code == code and i.apparatus == apparatus for i in entry.issues):
            raise ValueError(f"entry has no open issue {code} ({apparatus})")
        self._overrides.setdefault(entry_id, set()).add((code, apparatus))
        updated = replace(entry, issues=self._issues(entry_id, entry.class_code, entry.birth_year, entry.levels))
        self._entries[entry_id] = updated
        self._log(by, "override_issue", entry_id, field=code, apparatus=apparatus, reason=reason.strip())
        return updated

    def audit_log(self) -> list[AuditEntry]:
        return list(self._audit)

    # --- judges ------------------------------------------------------------------
    def add_judge(self, by: Actor, club: str, name: str, area: str, license: str,
                  excluded_apparatus: str | None = None) -> Judge:
        self._require_writer(by, club)
        if area not in JUDGE_AREAS:
            raise ValueError(f"judge area must be one of {sorted(JUDGE_AREAS)}")
        if excluded_apparatus is not None and excluded_apparatus not in self.competition.apparatus:
            raise ValueError(f"unknown apparatus {excluded_apparatus!r}")
        judge = Judge(id=self._next_id("J"), club=club, name=name, area=area, license=license,
                      excluded_apparatus=excluded_apparatus)
        self._judges[judge.id] = judge
        self._log(by, "add_judge", field="judge", new=judge.id)
        return judge

    def judges(self, club: str | None = None) -> list[Judge]:
        return [j for j in self._judges.values() if club is None or j.club == club]

    def judge_quota(self) -> dict[str, Quota]:
        clubs = {e.club for e in self._entries.values()} | {j.club for j in self._judges.values()}
        return {
            club: Quota(
                required=self.competition.required_judges(len(self.entries(club))),
                registered=len(self.judges(club)),
            )
            for club in sorted(clubs)
        }

    # --- music -------------------------------------------------------------------
    def attach_music(self, by: Actor, entry_id: str, filename: str, content: bytes) -> str:
        entry = self._entries[entry_id]
        self._require_writer(by, entry.club)
        if not content:
            raise ValueError("empty file")
        if len(content) > MAX_MUSIC_BYTES:
            raise ValueError(f"music file larger than {MAX_MUSIC_BYTES} bytes")
        ext = _audio_extension(filename, content)
        stored = music_filename(entry.club, entry.last_name, entry.first_name, ext)
        self._music[entry_id] = bytes(content)
        self._entries[entry_id] = replace(entry, music=stored)
        self._log(by, "attach_music", entry_id, field="music", old=entry.music, new=stored)
        return stored

    def music_content(self, entry_id: str) -> bytes | None:
        return self._music.get(entry_id)

    # --- start numbers -----------------------------------------------------------
    def assign_start_numbers(self, by: Actor) -> None:
        self._require_organiser(by)
        class_rank = {code: i for i, code in enumerate(self.competition.classes)}
        used = [e.start_number for e in self._entries.values() if e.start_number is not None]
        number = max(used, default=0)
        pending = sorted(
            (e for e in self._entries.values() if e.start_number is None),
            key=lambda e: (class_rank[e.class_code], e.last_name, e.first_name, e.id),
        )
        for entry in pending:
            number += 1
            self._entries[entry.id] = replace(entry, start_number=number)
        self._log(by, "assign_start_numbers")
