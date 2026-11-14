"""Passwords (scrypt), signed session cookies, CSRF double-submit, login rate limiting."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

import jwt

SESSION_COOKIE = "wk_session"
CSRF_COOKIE = "wk_csrf"
CSRF_HEADER = "X-CSRF-Token"
_ALGORITHM = "HS256"
_SCRYPT = dict(n=2**14, r=8, p=1, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, digest_b64 = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    digest = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt_b64), **_SCRYPT)
    return hmac.compare_digest(digest, base64.b64decode(digest_b64))


# Used to spend the same time on unknown usernames as on wrong passwords.
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def encode_session(claims: dict, secret: str, hours: int) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    return jwt.encode({**claims, "iat": now, "exp": now + dt.timedelta(hours=hours), "typ": "wk"},
                      secret, algorithm=_ALGORITHM)


def decode_session(token: str, secret: str) -> dict | None:
    try:
        claims = jwt.decode(token, secret, algorithms=[_ALGORITHM])
    except jwt.InvalidTokenError:
        return None
    return claims if claims.get("typ") == "wk" else None


class FailureLimiter:
    """Counts failed logins per client key in a sliding window."""

    def __init__(self, attempts: int, window_seconds: int, clock=time.monotonic):
        self.attempts, self.window, self._clock = attempts, window_seconds, clock
        self._failures: dict[str, deque] = defaultdict(deque)

    def _trim(self, key: str) -> deque:
        q, cutoff = self._failures[key], self._clock() - self.window
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        return len(self._trim(key)) >= self.attempts

    def fail(self, key: str) -> None:
        self._trim(key).append(self._clock())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
