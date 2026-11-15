"""Spec: printing onto pre-printed certificates (Urkunden) for the prize presentation.

Source: user request 14 Nov 2026: "everything is pre-printed so only Vorname,
Nachname, Wettkampfklasse etc. needs to be printed". Plan §2.3.4, §1.11 (everyone
gets a certificate; places 1–3 get awards).
Decisions: the layout places each field at a position in mm (from the top-left
corner, y = text baseline), so it fits any pre-printed form; certificates are only
printed from final results unless provisional printing is explicitly allowed.
"""
import re
from decimal import Decimal

import pytest

from domain.certificates import FIELDS, Certificate, CertificateLayout, FieldPosition, Placement, certificates
from domain.errors import InvalidState
from fileio.certificate_pdf import render_calibration, render_certificates

pytestmark = pytest.mark.phase(1)

APPARATUS = ("Sprung", "Barren", "Balken", "Boden")
ANNA = {"Sprung": ("1.0", "1.0"), "Barren": ("1.0", "1.2"), "Balken": ("1.0", "1.4"), "Boden": ("0.8", "1.0")}
LAYOUT = CertificateLayout(fields={
    "name": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("140"), size_pt=24, align="center"),
    "wettkampfklasse": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("160")),
    "platz": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("180"), size_pt=20),
    "punkte": FieldPosition(x_mm=Decimal("150.5"), y_mm=Decimal("195"), size_pt=12, align="right"),
})


def judge(desk, panels, entry, deductions, d=None, only=APPARATUS):
    for app in only:
        _, seats = panels[app]
        if d is not None:
            desk.set_d(by=seats["D1"], entry_id=entry.id, apparatus=app, value=d)
        e1, e2 = deductions[app] if isinstance(deductions, dict) else deductions
        desk.submit_e(by=seats["D1"], entry_id=entry.id, apparatus=app, deduction=e1)
        desk.submit_e(by=seats["D2"], entry_id=entry.id, apparatus=app, deduction=e2)
        desk.confirm(by=seats["D1"], entry_id=entry.id, apparatus=app)


def texts(cert):
    return {p.field: p.text for p in cert.placements}


def test_one_certificate_per_ranked_gymnast_with_only_the_layout_fields(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)                  # 58.8
    judge(desk, all_panels, field.berta, ("2.0", "2.0"))       # 60.0
    certs = certificates(desk, LAYOUT, class_codes=["W26"])
    assert [(c.entry_id, c.class_code, c.place) for c in certs] == [(field.berta.id, "W26", 1), (field.anna.id, "W26", 2)]
    assert texts(certs[0]) == {"name": "Berta Brandl", "wettkampfklasse": "W26", "platz": "1.", "punkte": "60,000"}
    punkte = next(p for p in certs[1].placements if p.field == "punkte")
    assert (punkte.text, punkte.x_mm, punkte.y_mm, punkte.size_pt, punkte.align) == (
        "58,800", Decimal("150.5"), Decimal("195"), 12, "right")


def test_every_available_field(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    layout = CertificateLayout(fields={name: FieldPosition(x_mm=Decimal("20"), y_mm=Decimal(20 + 10 * i))
                                       for i, name in enumerate(FIELDS)})
    (cert,) = certificates(desk, layout, class_codes=["W26"])
    assert texts(cert) == {
        "vorname": "Anna", "nachname": "Albrecht", "name": "Anna Albrecht", "verein": "TSV Alpha",
        "jahrgang": "2015", "wettkampfklasse": "W26", "platz": "1.", "punkte": "58,800",
        "wettkampf": "Landkreismeisterschaft Gerätturnen weiblich 2026", "datum": "21.11.2026",
    }


def test_only_the_medal_places_if_asked(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.dora, ANNA)                  # tie with anna: both 1st
    judge(desk, all_panels, field.berta, ("3.0", "3.0"))       # 3rd
    certs = certificates(desk, LAYOUT, class_codes=["W26"], max_place=1)
    assert [(c.entry_id, c.place) for c in certs] == [(field.anna.id, 1), (field.dora.id, 1)]


def test_provisional_results_are_not_printed_unless_allowed(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA, only=("Sprung", "Barren"))
    with pytest.raises(InvalidState):
        certificates(desk, LAYOUT, class_codes=["W26"])
    assert len(certificates(desk, LAYOUT, class_codes=["W26"], allow_provisional=True)) == 1


def test_classes_are_printed_in_competition_order(desk, all_panels, field):
    judge(desk, all_panels, field.clara, ("1.5", "1.7"), d="5.0")
    judge(desk, all_panels, field.anna, ANNA)
    assert [c.class_code for c in certificates(desk, LAYOUT, class_codes=["WK35", "W26"])] == ["W26", "WK35"]
    assert [c.class_code for c in certificates(desk, LAYOUT)] == ["W26", "WK35"]     # default: all classes


@pytest.mark.parametrize("fields", [
    {"spitzname": {"x_mm": "10", "y_mm": "10"}},                          # unknown field
    {"name": {"x_mm": "230", "y_mm": "10"}},                              # off the A4 page
    {"name": {"x_mm": "-5", "y_mm": "10"}},
    {"name": {"x_mm": "10", "y_mm": "10", "align": "justify"}},
    {"name": {"x_mm": "10", "y_mm": "10", "size_pt": 200}},
])
def test_invalid_layouts_are_rejected(fields):
    with pytest.raises(ValueError):
        CertificateLayout.from_dict({"fields": fields})


def test_layout_survives_storage_as_plain_data():
    data = LAYOUT.to_dict()
    assert CertificateLayout.from_dict(data) == LAYOUT
    assert data["fields"]["punkte"] == {"x_mm": "150.5", "y_mm": "195", "size_pt": 12, "align": "right"}


def page_count(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?!s)", pdf))


def test_pdf_has_one_page_per_certificate(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.berta, ("2.0", "2.0"))
    pdf = render_certificates(certificates(desk, LAYOUT, class_codes=["W26"]), LAYOUT)
    assert pdf.startswith(b"%PDF") and page_count(pdf) == 2


def test_names_beyond_latin_1_still_print():
    cert = Certificate(entry_id="x", class_code="W26", place=1, placements=(
        Placement(field="name", text="Łucja Nowak-Müller", x_mm=Decimal("105"), y_mm=Decimal("140"),
                  size_pt=24, align="center"),))
    assert page_count(render_certificates([cert], LAYOUT)) == 1


def test_calibration_page_for_a_test_print_on_blank_paper():
    pdf = render_calibration(LAYOUT)
    assert pdf.startswith(b"%PDF") and page_count(pdf) == 1
