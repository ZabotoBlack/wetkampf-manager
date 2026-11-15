"""Legacy app: login, session cookies, refresh rotation, logout, demo PINs.

Source: README "Security Notes" (HttpOnly cookies, CSRF, demo auth off by default and
blocked in production, no JWT for localStorage, refresh sessions persisted and rotated,
rate limits) and the shared project rule that passwords are stored as scrypt hashes
(backend/api/security.py).
"""
import datetime as dt

import bcrypt
import pytest
from fastapi.testclient import TestClient

import auth
import main
import models
from tests.legacy.support import ADMIN_PERMISSIONS, Context, csrf, login


def set_cookies(response) -> dict[str, str]:
    return {c.split("=", 1)[0]: c for c in response.headers.get_list("set-cookie")}


def test_unknown_user_and_wrong_pin_are_rejected_alike(legacy):
    client, seed = legacy
    seed.user("judith", "1234")
    for username, pin in [("nobody", "1234"), ("judith", "4321")]:
        response = login(client, username, pin)
        assert (response.status_code, response.json()) == (401, {"detail": "Invalid credentials"})


def test_login_sets_session_cookies_and_returns_no_token(legacy):
    client, seed = legacy
    user_id = seed.user("judith", "1234", Context("JUDGE", ["submit:score"], apparatus="Balken"))
    response = login(client, "judith")
    assert response.status_code == 200
    assert response.json() == {"access_token": None, "token_type": "bearer", "user_id": user_id, "username": "judith",
                               "permissions": [{"role": "JUDGE", "club_id": None, "competition_id": None,
                                                "apparatus": "Balken", "permissions": ["submit:score"]}]}
    cookies = set_cookies(response)
    assert "HttpOnly" in cookies["access_token"] and "Secure" in cookies["access_token"]
    assert "HttpOnly" in cookies["refresh_token"] and "Path=/auth" in cookies["refresh_token"]
    assert "HttpOnly" not in cookies["csrf_token"]          # the frontend reads it for the CSRF header


def test_plain_pin_is_replaced_by_a_scrypt_hash_on_first_login(legacy):
    client, seed = legacy
    seed.user("judith", "1234")
    assert login(client, "judith").status_code == 200
    (user,) = seed.get(models.User, username="judith")
    assert user.pin is None and user.password_hash.startswith("scrypt$")
    assert login(client, "judith").status_code == 200
    assert login(client, "judith", "4321").status_code == 401


def test_existing_bcrypt_hash_still_works_and_is_upgraded(legacy):
    client, seed = legacy
    seed.user("judith", None, password_hash=bcrypt.hashpw(b"1234", bcrypt.gensalt(rounds=4)).decode())
    assert login(client, "judith", "4321").status_code == 401
    assert login(client, "judith").status_code == 200
    (user,) = seed.get(models.User, username="judith")
    assert user.password_hash.startswith("scrypt$")
    assert login(client, "judith").status_code == 200


def test_me_reads_the_session_cookie_or_a_bearer_token(legacy):
    client, seed = legacy
    seed.user("judith", "1234", Context("JUDGE", ["submit:score"]))
    login(client, "judith")
    assert client.get("/auth/me").json()["username"] == "judith"
    token = client.cookies.get("access_token")
    client.cookies.clear()
    assert client.get("/auth/me").status_code == 401
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and "csrf_token" in set_cookies(me)      # CSRF cookie is re-issued if missing


@pytest.mark.parametrize("token", [
    auth.create_refresh_token({"sub": "1", "jti": "x"}),                            # wrong token type
    auth.create_access_token({"sub": "1"}, expires_delta=dt.timedelta(minutes=-1)),  # expired
    auth.create_access_token({"sub": "1"})[:-2] + "xx",                              # tampered signature
    "not-a-jwt",
])
def test_invalid_access_tokens_are_rejected(legacy, token):
    client, _ = legacy
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_refresh_rotates_the_refresh_token(legacy):
    client, seed = legacy
    seed.user("judith", "1234", Context("JUDGE", ["submit:score"]))
    login(client, "judith")
    old = client.cookies.get("refresh_token")
    response = client.post("/auth/refresh")
    assert response.status_code == 200 and response.json()["permissions"][0]["role"] == "JUDGE"
    new = client.cookies.get("refresh_token")
    assert new and new != old
    client.cookies.clear()
    client.cookies.set("refresh_token", old, domain="testserver.local", path="/auth")
    assert client.post("/auth/refresh").status_code == 401                 # a used refresh token is dead
    client.cookies.clear()
    client.cookies.set("refresh_token", new, domain="testserver.local", path="/auth")
    assert client.post("/auth/refresh").status_code == 200


def test_refresh_needs_a_live_session(legacy):
    client, seed = legacy
    assert client.post("/auth/refresh").status_code == 401                 # no cookie
    seed.refresh_session("gone", expires_in=dt.timedelta(minutes=-1))
    expired = auth.create_refresh_token({"sub": "1", "jti": "gone"})
    client.cookies.set("refresh_token", expired, domain="testserver.local", path="/auth")
    assert client.post("/auth/refresh").status_code == 401
    (session,) = seed.get(models.RefreshSession, token_id="gone")
    assert session.revoked


def test_logout_needs_csrf_and_ends_the_session(legacy):
    client, seed = legacy
    seed.user("judith", "1234")
    login(client, "judith")
    refresh = client.cookies.get("refresh_token")
    assert client.post("/auth/logout").status_code == 403
    response = client.post("/auth/logout", headers=csrf(client))
    assert response.status_code == 200
    assert all("Max-Age=0" in c for c in set_cookies(response).values())
    client.cookies.clear()
    client.cookies.set("refresh_token", refresh, domain="testserver.local", path="/auth")
    assert client.post("/auth/refresh").status_code == 401


def test_login_is_rate_limited(legacy):
    client, seed = legacy
    seed.user("judith", "1234")
    statuses = [login(client, "judith", "0000").status_code for _ in range(11)]
    assert statuses == [401] * 10 + [429]


def test_session_cleanup_removes_expired_and_revoked_sessions(admin):
    client, seed = admin
    seed.refresh_session("expired", expires_in=dt.timedelta(minutes=-5))
    seed.refresh_session("revoked", expires_in=dt.timedelta(days=1), revoked=True)
    seed.refresh_session("live", expires_in=dt.timedelta(days=1))
    assert client.post("/auth/sessions/cleanup").status_code == 403        # CSRF
    response = client.post("/auth/sessions/cleanup", headers=csrf(client))
    assert response.json() == {"status": "ok", "deleted": 2}
    assert {s.token_id for s in seed.get(models.RefreshSession)} >= {"live"}


def test_session_cleanup_needs_user_management_permission(legacy):
    client, seed = legacy
    seed.user("judith", "1234", Context("JUDGE", ["submit:score"]))
    login(client, "judith")
    assert client.post("/auth/sessions/cleanup", headers=csrf(client)).status_code == 403


# --- Demo PINs -------------------------------------------------------------------

def test_demo_pins_are_off_by_default(legacy):
    client, _ = legacy
    assert login(client, "demo", "9999").status_code == 401


@pytest.mark.parametrize("pin, role, permissions", [
    ("9999", "ADMIN", ADMIN_PERMISSIONS),
    ("1234", "JUDGE", ["submit:score"]),
    ("1111", "COACH", ["manage:squads", "manage:gymnasts", "manage:teams"]),
])
def test_demo_pins_when_enabled(legacy, monkeypatch, pin, role, permissions):
    client, _ = legacy
    monkeypatch.setattr(main, "ENABLE_DEMO_AUTH", True)
    body = login(client, "demo", pin).json()
    assert (body["user_id"], body["permissions"][0]["role"]) == (0, role)
    assert sorted(body["permissions"][0]["permissions"]) == sorted(permissions)
    assert client.post("/auth/refresh").status_code == 200                 # demo sessions refresh too


@pytest.mark.parametrize("secret, demo, message", [
    ("short", False, "SECRET_KEY"),
    (auth.DEV_SECRET_KEY, False, "SECRET_KEY"),
    ("x" * 40, True, "ENABLE_DEMO_AUTH"),
])
def test_production_refuses_to_start_with_unsafe_settings(legacy, monkeypatch, secret, demo, message):
    monkeypatch.setattr(main, "IS_PRODUCTION", True)
    monkeypatch.setattr(main, "SECRET_KEY", secret)
    monkeypatch.setattr(main, "ENABLE_DEMO_AUTH", demo)
    with pytest.raises(RuntimeError, match=message):
        with TestClient(main.app):
            pass
