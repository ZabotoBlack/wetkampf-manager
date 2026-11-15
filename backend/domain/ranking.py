"""Rankings, all-around totals, titles, team scoring, class merging."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from domain.points import ZERO, pts


def competition_ranking(results: Mapping[str, Decimal]) -> dict[str, int]:
    """'Gleicher Platz für gleiche Leistung': 1, 1, 3."""
    ordered = sorted(results.items(), key=lambda kv: pts(kv[1]), reverse=True)
    places: dict[str, int] = {}
    previous = None
    for index, (key, score) in enumerate(ordered):
        if previous is None or score != previous[1]:
            previous = (index + 1, score)
        places[key] = previous[0]
    return places


def allaround_total(scores: Sequence[Decimal]) -> Decimal:
    return sum((pts(s) for s in scores), ZERO)


@dataclass(frozen=True)
class TitleResult:
    holders: list[str]
    level_index: int | None
    tie: bool


def title_holders(levels: Sequence[Mapping[str, Decimal]]) -> TitleResult:
    """Best total in the first level that has starters; ties are flagged, not broken."""
    for index, totals in enumerate(levels):
        if totals:
            top = max(pts(v) for v in totals.values())
            holders = [k for k, v in totals.items() if pts(v) == top]
            return TitleResult(holders=holders, level_index=index, tie=len(holders) > 1)
    return TitleResult(holders=[], level_index=None, tie=False)


@dataclass(frozen=True)
class TeamMode:
    """N : M : K = team size : gymnasts per apparatus : scores counted per apparatus."""
    team_size: int
    per_apparatus: int
    counting: int

    def __post_init__(self):
        if not 1 <= self.counting <= self.per_apparatus <= self.team_size:
            raise ValueError("team mode requires 1 <= counting <= per_apparatus <= team_size")


def team_apparatus_score(mode: TeamMode, scores: Sequence[Decimal]) -> Decimal:
    if len(scores) > mode.per_apparatus:
        raise ValueError(f"at most {mode.per_apparatus} gymnasts per apparatus")
    best = sorted((pts(s) for s in scores), reverse=True)[: mode.counting]
    return sum(best, ZERO)


def team_total(mode: TeamMode, by_apparatus: Mapping[str, Sequence[Decimal]]) -> Decimal:
    return sum((team_apparatus_score(mode, s) for s in by_apparatus.values()), ZERO)


def merge_small_classes(counts: Sequence[tuple[str, int]], minimum: int) -> dict[str, str]:
    """Map each class below ``minimum`` entries to the next older class that is big enough
    (classes ordered young → old); the last classes fall back to the nearest previous one."""
    merges: dict[str, str] = {}
    for i, (code, n) in enumerate(counts):
        if n == 0 or n >= minimum:
            continue
        target = next((c for c, m in counts[i + 1:] if m >= minimum), None)
        if target is None:
            target = next((c for c, m in reversed(counts[:i]) if m >= minimum), None)
        if target is not None:
            merges[code] = target
    return merges
