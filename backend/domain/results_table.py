"""The results list (Ergebnisliste) of one class as a table for exports.

Specified by tests/spec/test_results_export.py; written to Excel by ``fileio.excel``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FIXED_COLUMNS = ["Platz", "Startnummer", "Vorname", "Nachname", "Jahrgang", "Verein", "Wettkampfklasse"]
COMPLETE, PROVISIONAL = "vollständig", "vorläufig"


@dataclass(frozen=True)
class ResultTable:
    class_code: str
    headers: list[str]
    rows: list[list[Any]]
    score_columns: tuple[int, ...]   # 0-based indexes of point columns


def results_table(desk, class_code: str) -> ResultTable:
    competition = desk.competition
    if class_code not in competition.classes:
        raise ValueError(f"unknown class {class_code!r}")
    apparatus = list(competition.apparatus)
    headers = FIXED_COLUMNS + apparatus + ["Gesamt", "Status"]
    rows = []
    for result in desk.class_results(class_code):
        entry = desk.registration.entry(result.entry_id)
        rows.append([
            result.place, entry.start_number, entry.first_name, entry.last_name, entry.birth_year,
            entry.club, entry.class_code,
            *[result.scores.get(app) for app in apparatus],
            result.total, COMPLETE if result.complete else PROVISIONAL,
        ])
    first = len(FIXED_COLUMNS)
    return ResultTable(class_code=class_code, headers=headers, rows=rows,
                       score_columns=tuple(range(first, first + len(apparatus) + 1)))
