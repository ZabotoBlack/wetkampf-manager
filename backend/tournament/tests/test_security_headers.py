"""Browser hardening sent by Django (found missing by the DAST scan): a strict Content
Security Policy on every response; static files without a wildcard CORS header."""
import pytest
from django.conf import settings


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
    assert internal_error(rf.get("/api/scores/")).status_code == 500
    assert b"SERVER_ERROR" in internal_error(rf.get("/api/scores/")).content
    assert internal_error(rf.get("/admin/")).status_code == 500
