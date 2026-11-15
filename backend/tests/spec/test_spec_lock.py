"""Guard: the executable specification must not change without an approved update.

If this fails, a spec file was edited. Either revert the edit, or (only after the change
was explicitly approved) run:  python tools/spec_lock.py update --reason "…"
"""
import pytest

from tools import spec_lock

pytestmark = pytest.mark.phase(0)


def test_spec_files_match_lock():
    changes = spec_lock.diff()
    assert changes == {"changed": [], "added": [], "removed": []}, (
        "Spec changed without approval: "
        f"{changes}. Revert, or after approval run `python tools/spec_lock.py update --reason ...`"
    )
