"""Competition configuration (from an Ausschreibung as YAML) and entry checks."""
from __future__ import annotations

import datetime as dt
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import yaml

from domain.errors import PendingRuleError
from domain.points import pts
from domain.ranking import TitleResult, title_holders

__all__ = ["Competition", "CompetitionClass", "Issue", "PendingRuleError", "load_competition", "parse_competition"]

PROGRAMS = {"P_W", "P_M", "KM_W", "KM_M"}


@dataclass(frozen=True)
class Issue:
    code: str  # BIRTH_YEAR_NOT_IN_CLASS | UNKNOWN_APPARATUS | APPARATUS_MISSING | LEVEL_NOT_ALLOWED
    apparatus: str | None = None
    message: str = ""


@dataclass(frozen=True)
class CompetitionClass:
    code: str
    program: str
    level: str | None
    jahrgang_min: int | None
    jahrgang_max: int | None
    levels: dict[str, list[str]]

    def accepts_birth_year(self, year: int) -> bool:
        return (self.jahrgang_min is None or year >= self.jahrgang_min) and (
            self.jahrgang_max is None or year <= self.jahrgang_max
        )


@dataclass
class Competition:
    id: str
    name: str
    season: int
    gender: str
    ruleset: str
    apparatus: list[str]
    display_decimals: int
    vault_counts: str
    judges_per_gymnasts: int
    classes: dict[str, CompetitionClass]
    bars: dict[str, list[str]] = field(default_factory=dict)
    vaults: dict[str, Decimal | None] = field(default_factory=dict)
    titles: dict[str, list[list[str]]] = field(default_factory=dict)
    date: dt.date | None = None

    def find_class(self, program: str, birth_year: int, level: str | None = None) -> str | None:
        for cls in self.classes.values():
            if cls.program != program or not cls.accepts_birth_year(birth_year):
                continue
            if cls.level is not None and cls.level != level:
                continue
            return cls.code
        return None

    def allowed_levels(self, class_code: str, apparatus: str) -> list[str]:
        return list(self.classes[class_code].levels[apparatus])

    def check_entry(self, class_code: str, birth_year: int, declared: Mapping[str, str]) -> list[Issue]:
        cls = self.classes[class_code]
        issues: list[Issue] = []
        if not cls.accepts_birth_year(birth_year):
            issues.append(Issue("BIRTH_YEAR_NOT_IN_CLASS", message=f"Jahrgang {birth_year} not in {class_code}"))
        for app in declared:
            if app not in self.apparatus:
                issues.append(Issue("UNKNOWN_APPARATUS", app))
        for app in self.apparatus:
            if app not in declared:
                issues.append(Issue("APPARATUS_MISSING", app))
            elif declared[app] not in cls.levels[app]:
                issues.append(Issue("LEVEL_NOT_ALLOWED", app, f"{declared[app]} not allowed in {class_code}"))
        return issues

    def bars_devices(self, level: str) -> set[str]:
        return set(self.bars[level])

    def vault_d(self, code: str) -> Decimal:
        value = self.vaults[code]
        if value is None:
            raise PendingRuleError(f"D-value of vault {code} is not defined yet")
        return value

    def required_judges(self, gymnasts: int) -> int:
        if gymnasts < 0:
            raise ValueError("negative number of gymnasts")
        return math.ceil(gymnasts / self.judges_per_gymnasts)

    def title(self, name: str, totals_by_class: Mapping[str, Mapping[str, Decimal]]) -> TitleResult:
        levels = []
        for class_codes in self.titles[name]:
            merged: dict[str, Decimal] = {}
            for code in class_codes:
                merged.update(totals_by_class.get(code, {}))
            levels.append(merged)
        return title_holders(levels)


def _as_date(value) -> dt.date | None:
    if value is None or isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value))


def _yaml_points(value) -> Decimal | None:
    # YAML reads 8.0 as float; str() of such short literals is exact.
    return None if value is None else pts(str(value))


def load_competition(path: str | Path) -> Competition:
    return parse_competition(Path(path).read_text(encoding="utf-8"))


def parse_competition(text: str) -> Competition:
    """Build a competition from Ausschreibung YAML text (see tests/spec/fixtures)."""
    raw = yaml.safe_load(text)
    if not isinstance(raw, dict) or not isinstance(raw.get("competition"), dict):
        raise ValueError("competition YAML needs a 'competition' section")
    meta = raw["competition"]
    apparatus = list(meta["apparatus"])

    classes: dict[str, CompetitionClass] = {}
    for c in raw["classes"]:
        if c["program"] not in PROGRAMS:
            raise ValueError(f"unknown program {c['program']!r} in class {c['code']}")
        level = c.get("level")
        levels = c.get("levels") or {app: [level] for app in apparatus}
        unknown = set(levels) - set(apparatus)
        if unknown or set(apparatus) - set(levels):
            raise ValueError(f"class {c['code']}: levels must cover exactly {apparatus}")
        jahrgang = c.get("jahrgang", {})
        classes[c["code"]] = CompetitionClass(
            code=c["code"], program=c["program"], level=level,
            jahrgang_min=jahrgang.get("min"), jahrgang_max=jahrgang.get("max"),
            levels={k: list(v) for k, v in levels.items()},
        )

    titles = {name: t["levels"] for name, t in (raw.get("titles") or {}).items()}
    for name, groups in titles.items():
        for code in (code for group in groups for code in group):
            if code not in classes:
                raise ValueError(f"title {name}: unknown class {code}")

    return Competition(
        id=meta["id"], name=meta["name"], season=int(meta["season"]), gender=meta["gender"],
        ruleset=meta["ruleset"], apparatus=apparatus,
        display_decimals=int(meta.get("display_decimals", 3)),
        vault_counts=meta.get("vault_counts", "best"),
        judges_per_gymnasts=int(meta["judges_per_gymnasts"]),
        classes=classes,
        bars={k: list(v) for k, v in (raw.get("bars_devices") or {}).items()},
        vaults={k: _yaml_points(v.get("d")) for k, v in (raw.get("vaults") or {}).items()},
        titles=titles,
        date=_as_date(meta.get("date")),
    )
