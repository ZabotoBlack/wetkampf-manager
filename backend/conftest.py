"""Root pytest configuration: phase gating for the executable specification.

Every test under tests/spec/ must carry ``@pytest.mark.phase(n)``.
- n <= spec_phase (pytest.ini): the test is mandatory and must pass.
- n >  spec_phase: the test is skipped as "scheduled for phase n".

``@pytest.mark.pending("reason")`` marks a spec that is blocked by an open
question (see docs/competition-software-plan.md §6). It is skipped and listed.

This file is covered by the spec lock (tests/spec/SPEC.lock).
"""
from pathlib import Path

import pytest

SPEC_DIR = Path(__file__).parent / "tests" / "spec"


def pytest_addoption(parser):
    parser.addini("spec_phase", "current roadmap phase; later spec phases are skipped", default="0")


def pytest_configure(config):
    config.addinivalue_line("markers", "phase(n): roadmap phase from which this spec is mandatory")
    config.addinivalue_line("markers", "pending(reason): spec blocked by an open question")


def pytest_collection_modifyitems(config, items):
    current = int(config.getini("spec_phase"))
    missing = []
    for item in items:
        if SPEC_DIR not in Path(str(item.fspath)).resolve().parents:
            continue
        pending = item.get_closest_marker("pending")
        if pending is not None:
            item.add_marker(pytest.mark.skip(reason=f"PENDING: {pending.args[0]}"))
            continue
        marker = item.get_closest_marker("phase")
        if marker is None:
            missing.append(item.nodeid)
            continue
        phase = int(marker.args[0])
        if phase > current:
            item.add_marker(pytest.mark.skip(reason=f"scheduled for phase {phase} (current: {current})"))
    if missing:
        raise pytest.UsageError(
            "Spec tests without @pytest.mark.phase(n):\n  " + "\n  ".join(missing)
        )
