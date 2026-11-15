"""Spec lock: detects any change to the executable specification.

Usage (run from backend/):
    python tools/spec_lock.py check
    python tools/spec_lock.py update --reason "why the approved spec changed"

``update`` rewrites tests/spec/SPEC.lock and appends an entry to
docs/spec-changelog.md. Only run it after the spec change has been approved.
Line endings are normalised so Windows/Linux checkouts hash identically.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
REPO = BACKEND.parent
SPEC_DIR = BACKEND / "tests" / "spec"
LOCK_FILE = SPEC_DIR / "SPEC.lock"
CHANGELOG = REPO / "docs" / "spec-changelog.md"
EXTRA_GUARDED = [BACKEND / "conftest.py", BACKEND / "tools" / "spec_lock.py"]


def guarded_files() -> list[Path]:
    files = [
        p for p in SPEC_DIR.rglob("*")
        if p.is_file() and p != LOCK_FILE and "__pycache__" not in p.parts
    ]
    return sorted(files + EXTRA_GUARDED)


def digest(path: Path) -> str:
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def current_hashes() -> dict[str, str]:
    return {p.relative_to(BACKEND).as_posix(): digest(p) for p in guarded_files()}


def locked_hashes() -> dict[str, str]:
    if not LOCK_FILE.exists():
        return {}
    return json.loads(LOCK_FILE.read_text(encoding="utf-8"))["files"]


def diff() -> dict[str, list[str]]:
    now, locked = current_hashes(), locked_hashes()
    return {
        "changed": sorted(k for k in now if k in locked and now[k] != locked[k]),
        "added": sorted(k for k in now if k not in locked),
        "removed": sorted(k for k in locked if k not in now),
    }


def update(reason: str) -> dict[str, list[str]]:
    changes = diff()
    LOCK_FILE.write_text(
        json.dumps({"files": current_hashes()}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [f"\n## {_dt.date.today().isoformat()}: {reason}\n"]
    for kind in ("added", "changed", "removed"):
        for name in changes[kind]:
            lines.append(f"- {kind}: `{name}`\n")
    CHANGELOG.parent.mkdir(parents=True, exist_ok=True)
    with CHANGELOG.open("a", encoding="utf-8") as fh:
        fh.writelines(lines)
    return changes


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    upd = sub.add_parser("update")
    upd.add_argument("--reason", required=True)
    args = parser.parse_args(argv)

    if args.cmd == "check":
        changes = diff()
        if any(changes.values()):
            for kind, names in changes.items():
                for name in names:
                    print(f"{kind}: {name}")
            return 1
        print("spec lock OK")
        return 0
    changes = update(args.reason)
    print(f"spec lock updated: {sum(len(v) for v in changes.values())} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
