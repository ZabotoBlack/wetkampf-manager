"""Excel (.xlsx): bulk registration import, registration template, results list.

openpyxl parses the XML with defusedxml when it is installed (see requirements.txt).
"""
from __future__ import annotations

import datetime as dt
import io
import zipfile
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from domain.bulk_import import CLUB_COLUMN, MAX_ROWS, REQUIRED
from domain.competition import Competition
from domain.results_table import results_table

MAX_COLUMNS = 50
MAX_SCANNED_ROWS = 20_000      # formatted-but-empty rows count here, not towards MAX_ROWS
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_BOLD = Font(bold=True)


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _cell(value: Any) -> Any:
    """Cell value → JSON-safe value (rows are journaled as JSON)."""
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def read_entry_rows(content: bytes) -> tuple[list[dict[str, Any]], int]:
    """Rows of the first sheet as dicts (header → value) and the sheet row of the first data row."""
    if not content:
        raise ValueError("empty file")
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError, TypeError):
        raise ValueError("not a valid Excel file (.xlsx)") from None
    try:
        sheet = workbook.worksheets[0]
        header: list[str | None] | None = None
        header_row = 0
        rows: list[dict[str, Any]] = []
        filled = 0
        for number, values in enumerate(sheet.iter_rows(values_only=True, max_col=MAX_COLUMNS), start=1):
            if number > MAX_SCANNED_ROWS:
                raise ValueError(f"file has more than {MAX_SCANNED_ROWS} rows")
            if header is None:
                if all(_blank(v) for v in values):
                    continue
                header = [None if _blank(v) else str(v).strip() for v in values]
                header_row = number
                present = {h.casefold() for h in header if h}
                missing = [c for c in REQUIRED if c.casefold() not in present]
                if missing:
                    raise ValueError(f"missing column(s): {', '.join(missing)}")
                continue
            # rows may be shorter than the header (trailing empty cells)
            row = {h: _cell(v) for h, v in zip(header, values, strict=False) if h}
            if not all(_blank(v) for v in row.values()):
                filled += 1
                if filled > MAX_ROWS:
                    raise ValueError(f"at most {MAX_ROWS} gymnasts per file")
            rows.append(row)
    finally:
        workbook.close()
    if header is None:
        raise ValueError("no header row found")
    while rows and all(_blank(v) for v in rows[-1].values()):
        rows.pop()
    return rows, header_row + 1


def _save(workbook: Workbook) -> bytes:
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _header(sheet, headers: Sequence[str], widths: Sequence[int] | None = None) -> None:
    sheet.append(list(headers))
    for cell in sheet[1]:
        cell.font = _BOLD
    sheet.freeze_panes = "A2"
    for index, header in enumerate(headers, start=1):
        width = widths[index - 1] if widths else max(10, len(header) + 2)
        sheet.column_dimensions[get_column_letter(index)].width = width


def entry_template(competition: Competition) -> bytes:
    """Empty registration sheet plus a 'Klassen' sheet listing classes and allowed levels."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Anmeldung"
    _header(sheet, [*REQUIRED, CLUB_COLUMN, *competition.apparatus],
            [16, 18, 10, 17, 24, *[10] * len(competition.apparatus)])
    classes = workbook.create_sheet("Klassen")
    _header(classes, ["Wettkampfklasse", "Programm", "Jahrgang von", "Jahrgang bis", *competition.apparatus])
    for cls in competition.classes.values():
        classes.append([cls.code, cls.program, cls.jahrgang_min, cls.jahrgang_max,
                        *[", ".join(cls.levels[a]) for a in competition.apparatus]])
    return _save(workbook)


def results_workbook(desk, class_codes: Sequence[str] | None = None) -> bytes:
    """Results list: one sheet per class that has results, in competition order."""
    workbook = Workbook()
    workbook.remove(workbook.active)
    for code in desk.competition.classes:
        if class_codes is not None and code not in class_codes:
            continue
        table = results_table(desk, code)
        if not table.rows:
            continue
        sheet = workbook.create_sheet(title=code[:31])
        _header(sheet, table.headers)
        for row in table.rows:
            sheet.append(row)
        for row_cells in sheet.iter_rows(min_row=2):
            for index in table.score_columns:
                row_cells[index].number_format = "0.000"
    if not workbook.sheetnames:
        workbook.create_sheet("Ergebnisse").append(["Noch keine Ergebnisse"])
    return _save(workbook)
