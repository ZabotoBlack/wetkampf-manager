"""Spec: the rules live in one framework-free place.

Source: plan §3 "Scoring formulas are pure functions in the backend (single source
of truth). The frontend shows previews but never decides the official score."
The HTTP/DB layers call ``domain``; ``domain`` never depends on them.
"""
import ast
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.phase(0)

DOMAIN = Path(__file__).resolve().parents[2] / "domain"
ALLOWED_THIRD_PARTY = {"yaml"}


def imported_top_level_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_domain_depends_only_on_the_standard_library_and_yaml():
    files = sorted(DOMAIN.glob("*.py"))
    assert files, "backend/domain is missing"
    for path in files:
        foreign = imported_top_level_modules(path) - set(sys.stdlib_module_names) - ALLOWED_THIRD_PARTY - {"domain"}
        assert not foreign, f"{path.name} imports {sorted(foreign)}"
