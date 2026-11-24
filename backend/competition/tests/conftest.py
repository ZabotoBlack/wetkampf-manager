import pytest

from competition.runtime import registry
from competition.security import login_limiter


@pytest.fixture(autouse=True)
def fast_password_hashing(settings):
    """Production hashing (PBKDF2, ~1M iterations) costs about a second per login or new
    account; tests check who may log in, not the hash strength."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def fresh_process():
    """Every test starts like a fresh server process: no loaded competitions, no failed logins."""
    registry.clear()
    login_limiter.clear()
    yield
    registry.clear()
    login_limiter.clear()
