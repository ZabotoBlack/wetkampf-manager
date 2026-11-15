"""Configuration from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass

_DEV_SECRET = "insecure-dev-secret-change-me-not-for-production"


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    production: bool = False
    cookie_secure: bool = True
    session_hours: int = 14            # one competition day
    trust_proxy: bool = False          # use X-Forwarded-For (only behind Caddy)
    pin_attempts_per_window: int = 10  # failed logins per client before 429
    pin_window_seconds: int = 300
    e_tolerance: str | None = "0.5"    # plan §0: warning above 0.5
    bootstrap_username: str | None = None
    bootstrap_password: str | None = None

    def __post_init__(self):
        if self.production and (self.secret_key == _DEV_SECRET or len(self.secret_key) < 32):
            raise RuntimeError("SECRET_KEY must be a strong value (32+ characters) in production")

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.getenv("ENV", "development").lower()
        url = os.getenv("API_DATABASE_URL") or os.getenv("DATABASE_URL") or "sqlite+aiosqlite:///./wettkampf.db"
        return cls(
            database_url=url,
            secret_key=os.getenv("SECRET_KEY") or _DEV_SECRET,
            production=env == "production",
            cookie_secure=os.getenv("COOKIE_SECURE", "true").lower() == "true",
            session_hours=int(os.getenv("API_SESSION_HOURS", "14")),
            trust_proxy=os.getenv("TRUST_PROXY", "false").lower() == "true",
            e_tolerance=os.getenv("E_TOLERANCE", "0.5") or None,
            bootstrap_username=os.getenv("BOOTSTRAP_ADMIN_USERNAME") or None,
            bootstrap_password=os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or None,
        )
