"""Bulk registration rows (e.g. from an Excel file) → validated entry drafts.

Specified by tests/spec/test_bulk_import.py. Rows are plain dicts (column header →
cell value); reading the file format is done by ``fileio.excel``.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from domain.competition import Competition

REQUIRED = ("Vorname", "Nachname", "Jahrgang", "Wettkampfklasse")
CLUB_COLUMN = "Verein"
MAX_ROWS = 1000
MAX_NAME = 100


@dataclass(frozen=True)
class RowError:
    row: int
    column: str | None
    message: str


@dataclass(frozen=True)
class ImportResult:
    created: tuple            # tuple[Entry, ...]
    skipped: tuple[int, ...]  # rows of gymnasts that are already registered
    errors: tuple[RowError, ...]


@dataclass(frozen=True)
class EntryDraft:
    row: int
    club: str
    first_name: str
    last_name: str
    birth_year: int
    class_code: str
    levels: dict[str, str]

    @property
    def key(self) -> tuple:
        return identity(self.club, self.first_name, self.last_name, self.birth_year)


def identity(club: str, first_name: str, last_name: str, birth_year: int) -> tuple:
    return club.casefold(), first_name.casefold(), last_name.casefold(), birth_year


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _text(value: Any) -> str:
    return "" if _blank(value) else str(value).strip()


def _year(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, int) and 1900 <= value <= 2100:
        return value
    return None


def _required_name(row: Mapping[str, Any], column: str, number: int, errors: list[RowError]) -> str:
    value = _text(row.get(column.casefold()))
    if not value:
        errors.append(RowError(number, column, "Pflichtfeld fehlt"))
    elif len(value) > MAX_NAME:
        errors.append(RowError(number, column, f"höchstens {MAX_NAME} Zeichen"))
    return value


def parse_rows(competition: Competition, rows: Sequence[Mapping[str, Any]], first_row: int,
               actor_club: str | None) -> tuple[list[EntryDraft], list[RowError]]:
    """Validate every row. ``actor_club`` is the uploading club (None = organiser)."""
    if len(rows) > MAX_ROWS:
        raise ValueError(f"höchstens {MAX_ROWS} Turnerinnen/Turner pro Datei")
    drafts: list[EntryDraft] = []
    errors: list[RowError] = []
    for index, raw in enumerate(rows):
        number = first_row + index
        row = {str(k).strip().casefold(): v for k, v in raw.items() if k is not None}
        if all(_blank(v) for v in row.values()):
            continue
        row_errors: list[RowError] = []
        first_name = _required_name(row, "Vorname", number, row_errors)
        last_name = _required_name(row, "Nachname", number, row_errors)
        birth_year = _year(row.get("jahrgang"))
        if birth_year is None:
            row_errors.append(RowError(number, "Jahrgang", f"kein gültiger Jahrgang: {row.get('jahrgang')!r}"))

        raw_class = _text(row.get("wettkampfklasse"))
        class_code = raw_class.upper().replace(" ", "")
        if not raw_class:
            row_errors.append(RowError(number, "Wettkampfklasse", "Pflichtfeld fehlt"))
        elif class_code not in competition.classes:
            row_errors.append(RowError(number, "Wettkampfklasse", f"unbekannte Wettkampfklasse {raw_class!r}"))

        club = _text(row.get(CLUB_COLUMN.casefold()))
        if actor_club is not None:
            if club and club != actor_club:
                row_errors.append(RowError(number, CLUB_COLUMN, f"Verein muss {actor_club!r} sein"))
            club = actor_club
        elif not club:
            row_errors.append(RowError(number, CLUB_COLUMN, "Pflichtfeld fehlt (Upload durch die Wettkampfleitung)"))

        levels: dict[str, str] = {}
        for apparatus in competition.apparatus:
            value = _text(row.get(apparatus.casefold()))
            if value:
                levels[apparatus] = value.upper().replace(" ", "")
        cls = competition.classes.get(class_code)
        if cls is not None and cls.level is not None:
            for apparatus in competition.apparatus:
                levels.setdefault(apparatus, cls.level)

        if row_errors:
            errors.extend(row_errors)
        else:
            drafts.append(EntryDraft(number, club, first_name, last_name, birth_year, class_code, levels))
    return drafts, errors
