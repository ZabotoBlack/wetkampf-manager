"""Certificates (Urkunden) printed onto pre-printed forms.

Specified by tests/spec/test_certificates.py. The layout puts each field at a
position in mm from the top-left corner (y = text baseline). Rendering to PDF is
done by ``fileio.certificate_pdf``.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from domain.errors import InvalidState
from domain.points import format_points

FIELDS = ("vorname", "nachname", "name", "verein", "jahrgang", "wettkampfklasse",
          "platz", "punkte", "wettkampf", "datum")
ALIGNMENTS = ("left", "center", "right")
A4 = (Decimal("210"), Decimal("297"))


def _mm(value: Any) -> Decimal:
    if isinstance(value, (bool, float)):
        raise TypeError("mm values must be str, int or Decimal")
    try:
        number = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError(f"not a number: {value!r}") from None
    if not number.is_finite() or number < 0:
        raise ValueError(f"invalid position: {value!r}")
    return number


@dataclass(frozen=True)
class FieldPosition:
    x_mm: Decimal
    y_mm: Decimal
    size_pt: int = 16
    align: str = "center"

    def __post_init__(self):
        object.__setattr__(self, "x_mm", _mm(self.x_mm))
        object.__setattr__(self, "y_mm", _mm(self.y_mm))
        if isinstance(self.size_pt, bool) or not isinstance(self.size_pt, int) or not 6 <= self.size_pt <= 72:
            raise ValueError("font size must be 6–72 pt")
        if self.align not in ALIGNMENTS:
            raise ValueError(f"align must be one of {ALIGNMENTS}")

    def to_dict(self) -> dict:
        return {"x_mm": str(self.x_mm), "y_mm": str(self.y_mm), "size_pt": self.size_pt, "align": self.align}


@dataclass(frozen=True)
class CertificateLayout:
    fields: Mapping[str, FieldPosition] = field(default_factory=dict)
    page_width_mm: Decimal = A4[0]
    page_height_mm: Decimal = A4[1]

    def __post_init__(self):
        object.__setattr__(self, "page_width_mm", _mm(self.page_width_mm))
        object.__setattr__(self, "page_height_mm", _mm(self.page_height_mm))
        if not (50 <= self.page_width_mm <= 500 and 50 <= self.page_height_mm <= 500):
            raise ValueError("page size must be 50–500 mm")
        object.__setattr__(self, "fields", dict(self.fields))
        for name, pos in self.fields.items():
            if name not in FIELDS:
                raise ValueError(f"unknown field {name!r}; available: {', '.join(FIELDS)}")
            if not isinstance(pos, FieldPosition):
                raise ValueError(f"field {name!r} needs a FieldPosition")
            if pos.x_mm > self.page_width_mm or pos.y_mm > self.page_height_mm:
                raise ValueError(f"field {name!r} is outside the page")

    def to_dict(self) -> dict:
        return {"page_width_mm": str(self.page_width_mm), "page_height_mm": str(self.page_height_mm),
                "fields": {name: pos.to_dict() for name, pos in self.fields.items()}}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CertificateLayout:
        fields = data.get("fields")
        if not isinstance(fields, Mapping):
            raise ValueError("layout needs 'fields'")
        try:
            positions = {name: FieldPosition(**pos) for name, pos in fields.items()}
        except TypeError as exc:
            raise ValueError(f"invalid field position: {exc}") from None
        return cls(fields=positions, page_width_mm=data.get("page_width_mm", A4[0]),
                   page_height_mm=data.get("page_height_mm", A4[1]))


DEFAULT_LAYOUT = CertificateLayout(fields={
    "name": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("150"), size_pt=26),
    "verein": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("162"), size_pt=14),
    "wettkampfklasse": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("180"), size_pt=16),
    "platz": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("200"), size_pt=22),
    "punkte": FieldPosition(x_mm=Decimal("105"), y_mm=Decimal("212"), size_pt=14),
})


@dataclass(frozen=True)
class Placement:
    field: str
    text: str
    x_mm: Decimal
    y_mm: Decimal
    size_pt: int
    align: str


@dataclass(frozen=True)
class Certificate:
    entry_id: str
    class_code: str
    place: int
    placements: tuple[Placement, ...]


def certificates(desk, layout: CertificateLayout, class_codes: Sequence[str] | None = None,
                 max_place: int | None = None, allow_provisional: bool = False) -> list[Certificate]:
    """One certificate per ranked gymnast, classes in competition order, places ascending."""
    competition = desk.competition
    if class_codes is not None:
        unknown = set(class_codes) - set(competition.classes)
        if unknown:
            raise ValueError(f"unknown classes: {sorted(unknown)}")
    result: list[Certificate] = []
    for code in competition.classes:
        if class_codes is not None and code not in class_codes:
            continue
        rows = desk.class_results(code)
        if not allow_provisional and any(not r.complete for r in rows):
            raise InvalidState(f"results of class {code} are still provisional")
        for row in rows:
            if max_place is not None and row.place > max_place:
                continue
            entry = desk.registration.entry(row.entry_id)
            values = {
                "vorname": entry.first_name,
                "nachname": entry.last_name,
                "name": f"{entry.first_name} {entry.last_name}",
                "verein": entry.club,
                "jahrgang": str(entry.birth_year),
                "wettkampfklasse": code,
                "platz": f"{row.place}.",
                "punkte": format_points(row.total, competition.display_decimals),
                "wettkampf": competition.name,
                "datum": competition.date.strftime("%d.%m.%Y") if competition.date else "",
            }
            placements = tuple(
                Placement(field=name, text=values[name], x_mm=pos.x_mm, y_mm=pos.y_mm,
                          size_pt=pos.size_pt, align=pos.align)
                for name, pos in layout.fields.items()
            )
            result.append(Certificate(entry_id=entry.id, class_code=code, place=row.place, placements=placements))
    return result
