"""Site endpoints outside /api/v2 (health, CSRF cookie) and the browser hardening sent by
Django (found missing by the DAST scan): a strict Content Security Policy on every response,
static files without a wildcard CORS header, JSON errors under /api/."""
import pytest
from django.conf import settings


def test_health_is_public(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_csrf_endpoint_sets_the_cookie(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200 and "csrftoken" in response.cookies


def test_every_response_carries_a_strict_content_security_policy(client):
    policy = client.get("/api/health")["Content-Security-Policy"]
    for directive in ("default-src 'self'", "script-src 'self'", "object-src 'none'", "frame-ancestors 'none'"):
        assert directive in policy
    assert "unsafe-eval" not in policy and "script-src 'self' 'unsafe-inline'" not in policy


def test_static_files_are_not_shared_with_other_origins():
    assert settings.WHITENOISE_ALLOW_ALL_ORIGINS is False


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/api/nothing-here", "/api/v2/competitions/x/entries/y/"])
def test_unknown_api_paths_answer_json(client, settings, path):
    settings.DEBUG = False   # Django shows its debug page otherwise
    response = client.get(path)
    assert response.status_code == 404 and response.json()["code"] == "NOT_FOUND"


def test_server_errors_under_api_are_json(rf):
    from config.errors import internal_error
    assert internal_error(rf.get("/api/v2/me")).status_code == 500
    assert b"SERVER_ERROR" in internal_error(rf.get("/api/v2/me")).content
    assert internal_error(rf.get("/admin/")).status_code == 500
