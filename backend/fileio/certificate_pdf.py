"""PDF for printing onto pre-printed certificates: text only, at the layout positions.

Print at 100 % ("tatsächliche Größe", no "fit to page"), otherwise positions shift.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from decimal import Decimal

from fpdf import FPDF

from domain.certificates import Certificate, CertificateLayout

FONT = "Helvetica"
# Letters without a Latin-1 form and without a decomposition (NFKD) → closest ASCII.
_FALLBACK = str.maketrans({"Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "Ħ": "H", "ħ": "h", "ı": "i",
                           "Œ": "OE", "œ": "oe", "–": "-", "—": "-", "„": '"', "“": '"', "”": '"',
                           "‚": "'", "‘": "'", "’": "'"})


def _printable(text: str) -> str:
    """The built-in PDF fonts cover Latin-1 (all German letters). Others are simplified."""
    try:
        text.encode("latin-1")
        return text
    except UnicodeEncodeError:
        pass
    out = []
    for char in text.translate(_FALLBACK):
        try:
            char.encode("latin-1")
            out.append(char)
        except UnicodeEncodeError:
            base = "".join(c for c in unicodedata.normalize("NFKD", char) if not unicodedata.combining(c))
            out.append(base if base and all(ord(c) < 256 for c in base) else "?")
    return "".join(out)


def _document(layout: CertificateLayout) -> FPDF:
    pdf = FPDF(unit="mm", format=(float(layout.page_width_mm), float(layout.page_height_mm)))
    pdf.set_auto_page_break(False)
    pdf.set_margins(0, 0, 0)
    pdf.set_creator("Turnwettkampf-Manager")
    return pdf


def _write(pdf: FPDF, text: str, x_mm: Decimal, y_mm: Decimal, size_pt: int, align: str) -> None:
    pdf.set_font(FONT, size=size_pt)
    text = _printable(text)
    width = pdf.get_string_width(text)
    x = float(x_mm) - (width / 2 if align == "center" else width if align == "right" else 0)
    pdf.text(x, float(y_mm), text)


def render_certificates(certs: Sequence[Certificate], layout: CertificateLayout) -> bytes:
    if not certs:
        raise ValueError("no certificates to print")
    pdf = _document(layout)
    for cert in certs:
        pdf.add_page()
        for p in cert.placements:
            _write(pdf, p.text, p.x_mm, p.y_mm, p.size_pt, p.align)
    return bytes(pdf.output())


def render_calibration(layout: CertificateLayout) -> bytes:
    """Test print on blank paper: a 10 mm ruler and a cross + label at every field position.
    Hold it against a pre-printed certificate to check and adjust the positions."""
    pdf = _document(layout)
    pdf.add_page()
    width, height = float(layout.page_width_mm), float(layout.page_height_mm)
    pdf.set_draw_color(150, 150, 150)
    pdf.set_line_width(0.1)
    pdf.set_font(FONT, size=6)
    for x in range(0, int(width) + 1, 10):
        pdf.line(x, 0, x, 3 if x % 50 else 6)
        if x and x % 50 == 0:
            pdf.text(x + 0.5, 8, str(x))
    for y in range(0, int(height) + 1, 10):
        pdf.line(0, y, 3 if y % 50 else 6, y)
        if y and y % 50 == 0:
            pdf.text(1, y - 0.8, str(y))
    pdf.set_font(FONT, size=9)
    pdf.text(15, 15, "Probedruck: auf leeres Papier drucken (100 %, nicht anpassen) und gegen die Vorlage halten.")
    pdf.set_draw_color(220, 0, 0)
    for name, pos in layout.fields.items():
        x, y = float(pos.x_mm), float(pos.y_mm)
        pdf.line(x - 3, y, x + 3, y)
        pdf.line(x, y - 3, x, y + 3)
        _write(pdf, f"[{name}]", pos.x_mm, pos.y_mm - Decimal("1"), pos.size_pt, pos.align)
    return bytes(pdf.output())
