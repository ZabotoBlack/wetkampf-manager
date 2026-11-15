import pytest

from competition.runtime import registry
from competition.security import login_limiter


@pytest.fixture(autouse=True)
def fresh_process():
    """Every test starts like a fresh server process: no loaded competitions, no failed logins."""
    registry.clear()
    login_limiter.clear()
    yield
    registry.clear()
    login_limiter.clear()
