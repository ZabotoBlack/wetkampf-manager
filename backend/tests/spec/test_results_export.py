"""Spec: download the results list (Ergebnisliste) as an Excel file.

Source: user request 14 Nov 2026: "download the board list as excel file". Plan §2.3.5.
One sheet per class (competition order) with places, gymnast data, apparatus
scores, total and status. Scores are real numbers in Excel shown with 3 decimals.
"""
import io

import pytest
from openpyxl import load_workbook

from domain.points import pts
from domain.results_table import results_table
from fileio.excel import results_workbook

pytestmark = pytest.mark.phase(1)

APPARATUS = ("Sprung", "Barren", "Balken", "Boden")
ANNA = {"Sprung": ("1.0", "1.0"), "Barren": ("1.0", "1.2"), "Balken": ("1.0", "1.4"), "Boden": ("0.8", "1.0")}
HEADERS = ["Platz", "Startnummer", "Vorname", "Nachname", "Jahrgang", "Verein", "Wettkampfklasse",
           *APPARATUS, "Gesamt", "Status"]


def judge(desk, panels, entry, deductions, d=None, only=APPARATUS):
    for app in only:
        _, seats = panels[app]
        if d is not None:
            desk.set_d(by=seats["D1"], entry_id=entry.id, apparatus=app, value=d)
        e1, e2 = deductions[app] if isinstance(deductions, dict) else deductions
        desk.submit_e(by=seats["D1"], entry_id=entry.id, apparatus=app, deduction=e1)
        desk.submit_e(by=seats["D2"], entry_id=entry.id, apparatus=app, deduction=e2)
        desk.confirm(by=seats["D1"], entry_id=entry.id, apparatus=app)


def test_results_table_columns_and_rows(desk, registration, organiser, all_panels, field):
    registration.assign_start_numbers(by=organiser)   # W26: Albrecht 1, Brandl 2, Dietl 3; WK35: Christl 4
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.berta, ("2.0", "2.0"))
    table = results_table(desk, "W26")
    assert table.headers == HEADERS
    assert table.rows == [
        [1, 2, "Berta", "Brandl", 2015, "TV Beta", "W26", pts(15), pts(15), pts(15), pts(15), pts(60), "vollständig"],
        [2, 1, "Anna", "Albrecht", 2015, "TSV Alpha", "W26",
         pts("15.0"), pts("14.9"), pts("13.8"), pts("15.1"), pts("58.8"), "vollständig"],
    ]


def test_open_and_not_started_apparatus_are_empty_cells(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA, only=("Sprung", "Barren"))
    boden, seats = all_panels["Boden"]
    desk.mark_not_started(by=seats["D1"], panel=boden, entry_id=field.anna.id)
    (row,) = results_table(desk, "W26").rows
    assert row[7:13] == [pts("15.0"), pts("14.9"), None, None, pts("29.9"), "vorläufig"]


def test_workbook_has_one_sheet_per_class_with_results(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.berta, ("2.0", "2.0"))
    judge(desk, all_panels, field.clara, ("1.5", "1.7"), d="5.0")
    wb = load_workbook(io.BytesIO(results_workbook(desk)))
    assert wb.sheetnames == ["W26", "WK35"]
    ws = wb["W26"]
    assert [c.value for c in ws[1]] == HEADERS
    assert [c.value for c in ws[2]][:4] == [1, None, "Berta", "Brandl"]
    total = ws.cell(row=3, column=HEADERS.index("Gesamt") + 1)
    assert total.value == 58.8 and total.number_format == "0.000"


def test_workbook_for_selected_classes(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.clara, ("1.5", "1.7"), d="5.0")
    assert load_workbook(io.BytesIO(results_workbook(desk, class_codes=["WK35"]))).sheetnames == ["WK35"]
