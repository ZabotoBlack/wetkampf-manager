"""Browser hardening sent by Django (found missing by the DAST scan): a strict Content
Security Policy on every response; static files without a wildcard CORS header."""
from django.conf import settings


def test_every_response_carries_a_strict_content_security_policy(client):
    policy = client.get("/api/health")["Content-Security-Policy"]
    for directive in ("default-src 'self'", "script-src 'self'", "object-src 'none'", "frame-ancestors 'none'"):
        assert directive in policy
    assert "unsafe-eval" not in policy and "script-src 'self' 'unsafe-inline'" not in policy


def test_static_files_are_not_shared_with_other_origins():
    assert settings.WHITENOISE_ALLOW_ALL_ORIGINS is False
