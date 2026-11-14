"""Append-only audit trail entries."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class AuditEntry:
    at: datetime
    actor: str
    role: str
    action: str
    entry_id: str | None = None
    apparatus: str | None = None
    field: str | None = None
    old: Any = None
    new: Any = None
    reason: str | None = None
