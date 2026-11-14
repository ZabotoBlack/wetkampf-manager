"""Spec: bulk registration from an Excel file (.xlsx).

Source: user request 14 Nov 2026: "upload an Excel file with Vorname, Nachname,
Jahrgang, Wettkampfklasse". Plan §2.1.3–2.1.4: same permissions and deadline as
single entries; eligibility problems stay warnings.
Decisions: a file with any invalid row imports nothing (fix and re-upload);
gymnasts that are already registered are skipped, so re-uploading is safe.
"""
import io
from datetime import timedelta

import pytest
from openpyxl import Workbook, load_workbook

from domain.errors import PermissionDenied, RegistrationClosed
from fileio.excel import entry_template, read_entry_rows

pytestmark = pytest.mark.phase(1)

HEADER = ("Vorname", "Nachname", "Jahrgang", "Wettkampfklasse")
APPARATUS = ("Sprung", "Barren", "Balken", "Boden")


def xlsx(*rows) -> bytes:
    wb = Workbook()
    for row in rows:
        wb.active.append(list(row))
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def import_file(registration, by, content):
    rows, first_row = read_entry_rows(content)
    return registration.import_entries(by=by, rows=rows, first_row=first_row)


# --- the four columns ----------------------------------------------------------------

def test_club_imports_vorname_nachname_jahrgang_wettkampfklasse(registration, club_a):
    result = import_file(registration, club_a, xlsx(
        HEADER,
        ("Anna", "Albrecht", 2015, "W26"),
        ("Clara", "Christl", 2012, "WK35"),
    ))
    assert result.errors == () and result.skipped == ()
    anna, clara = result.created
    assert (anna.first_name, anna.last_name, anna.birth_year, anna.class_code, anna.club) == (
        "Anna", "Albrecht", 2015, "W26", "TSV Alpha")
    assert clara.levels == {app: "LK3" for app in APPARATUS}          # Kür: level comes from the class
    assert anna.levels == {}                                          # P: levels still to be declared
    assert {(i.code, i.apparatus) for i in anna.issues} == {("APPARATUS_MISSING", a) for a in APPARATUS}
    assert [e.id for e in registration.entries()] == [anna.id, clara.id]


def test_optional_apparatus_columns_declare_the_p_levels(registration, club_a):
    (anna,) = import_file(registration, club_a, xlsx(
        HEADER + APPARATUS,
        ("Anna", "Albrecht", 2015, "W26", "P6", "p6", "P5", "P6"),
    )).created
    assert anna.levels == {"Sprung": "P6", "Barren": "P6", "Balken": "P5", "Boden": "P6"}
    assert anna.issues == ()


def test_headers_are_matched_loosely_and_extra_columns_ignored(registration, club_a):
    (anna,) = import_file(registration, club_a, xlsx(
        ("nachname", "Bemerkung", " VORNAME ", "wettkampfklasse", "Jahrgang"),
        ("Albrecht", "kommt später", "Anna", "W26", 2015),
    )).created
    assert (anna.first_name, anna.last_name, anna.class_code) == ("Anna", "Albrecht", "W26")


def test_cell_values_are_normalised(registration, club_a):
    created = import_file(registration, club_a, xlsx(
        HEADER,
        ("  Anna ", " Albrecht", 2015.0, " w26 "),
        ("Clara", "Christl", "2012", "wk 35"),
    )).created
    assert [(e.first_name, e.last_name, e.birth_year, e.class_code) for e in created] == [
        ("Anna", "Albrecht", 2015, "W26"), ("Clara", "Christl", 2012, "WK35")]


def test_empty_rows_are_ignored(registration, club_a):
    result = import_file(registration, club_a, xlsx(
        HEADER, ("Anna", "Albrecht", 2015, "W26"), (None, None, None, None), ("Clara", "Christl", 2012, "WK35")))
    assert len(result.created) == 2 and result.errors == ()


# --- errors: all or nothing ----------------------------------------------------------

def test_a_file_with_invalid_rows_imports_nothing_and_lists_every_problem(registration, club_a):
    result = import_file(registration, club_a, xlsx(
        HEADER,
        ("Anna", "Albrecht", 2015, "W26"),     # row 2: fine
        (None, "Brandl", 2015, "W26"),         # row 3: Vorname missing
        ("Clara", "Christl", "zwölf", "WK35"),  # row 4: Jahrgang not a year
        ("Dora", "Dietl", 2015, "W99"),        # row 5: unknown class
    ))
    assert result.created == ()
    assert {(e.row, e.column) for e in result.errors} == {(3, "Vorname"), (4, "Jahrgang"), (5, "Wettkampfklasse")}
    assert all(e.message for e in result.errors)
    assert registration.entries() == []


def test_eligibility_problems_stay_warnings(registration, club_a):
    (anna,) = import_file(registration, club_a, xlsx(HEADER, ("Anna", "Albrecht", 2012, "W26"))).created
    assert "BIRTH_YEAR_NOT_IN_CLASS" in {i.code for i in anna.issues}


def test_a_missing_required_column_rejects_the_file():
    with pytest.raises(ValueError, match="Jahrgang"):
        read_entry_rows(xlsx(("Vorname", "Nachname", "Wettkampfklasse"), ("Anna", "Albrecht", "W26")))


@pytest.mark.parametrize("content", [b"Vorname;Nachname\nAnna;Albrecht\n", b"\x00" * 100, b""])
def test_only_xlsx_files_are_read(content):
    with pytest.raises(ValueError):
        read_entry_rows(content)


def test_at_most_1000_gymnasts_per_file(registration, organiser):
    rows = [{"Vorname": f"V{i}", "Nachname": "N", "Jahrgang": 2015, "Wettkampfklasse": "W26", "Verein": "TSV Alpha"}
            for i in range(1001)]
    with pytest.raises(ValueError):
        registration.import_entries(by=organiser, rows=rows, first_row=2)


# --- duplicates ----------------------------------------------------------------------

def test_re_uploading_skips_gymnasts_already_registered(registration, club_a):
    content = xlsx(HEADER, ("Anna", "Albrecht", 2015, "W26"), ("Clara", "Christl", 2012, "WK35"))
    import_file(registration, club_a, content)
    again = import_file(registration, club_a, content)
    assert again.created == () and again.skipped == (2, 3) and again.errors == ()
    assert len(registration.entries()) == 2


def test_the_same_gymnast_twice_in_one_file_is_registered_once(registration, club_a):
    result = import_file(registration, club_a, xlsx(
        HEADER, ("Anna", "Albrecht", 2015, "W26"), ("anna", "ALBRECHT", 2015, "W26")))
    assert len(result.created) == 1 and result.skipped == (3,)


# --- who may import ------------------------------------------------------------------

def test_a_club_imports_only_for_itself(registration, club_a):
    result = import_file(registration, club_a, xlsx(
        HEADER + ("Verein",), ("Anna", "Albrecht", 2015, "W26", "TSV Alpha"), ("Berta", "Brandl", 2015, "W26", "TV Beta")))
    assert result.created == ()
    assert [(e.row, e.column) for e in result.errors] == [(3, "Verein")]


def test_the_organiser_imports_for_several_clubs_with_a_verein_column(registration, organiser):
    result = import_file(registration, organiser, xlsx(
        HEADER + ("Verein",), ("Anna", "Albrecht", 2015, "W26", "TSV Alpha"), ("Berta", "Brandl", 2015, "W26", None)))
    assert [(e.row, e.column) for e in result.errors] == [(3, "Verein")]
    result = import_file(registration, organiser, xlsx(
        HEADER + ("Verein",), ("Anna", "Albrecht", 2015, "W26", "TSV Alpha"), ("Berta", "Brandl", 2015, "W26", "TV Beta")))
    assert [e.club for e in result.created] == ["TSV Alpha", "TV Beta"]


def test_import_follows_the_registration_deadline(registration, club_a, organiser, clock, deadline):
    clock.now = deadline + timedelta(minutes=1)
    with pytest.raises(RegistrationClosed):
        import_file(registration, club_a, xlsx(HEADER, ("Anna", "Albrecht", 2015, "W26")))
    late = import_file(registration, organiser, xlsx(HEADER + ("Verein",), ("Anna", "Albrecht", 2015, "W26", "TSV Alpha")))
    assert late.created[0].late is True


def test_judging_roles_cannot_import(registration, head_judge):
    with pytest.raises(PermissionDenied):
        import_file(registration, head_judge, xlsx(HEADER, ("Anna", "Albrecht", 2015, "W26")))


# --- template ------------------------------------------------------------------------

def test_the_template_has_all_columns_and_imports_cleanly(lkm):
    content = entry_template(lkm)
    header = [c.value for c in next(load_workbook(io.BytesIO(content)).active.iter_rows(max_row=1))]
    assert header == ["Vorname", "Nachname", "Jahrgang", "Wettkampfklasse", "Verein", *APPARATUS]
    rows, first_row = read_entry_rows(content)
    assert (rows, first_row) == ([], 2)
