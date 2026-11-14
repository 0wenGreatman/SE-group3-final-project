"""Automatic verification signs out only the initiating browser, before consume."""
from fastapi.testclient import TestClient
from sqlalchemy import text
import pytest
from app.service import digest
from app.domain import now
from test_api import app, client, fresh_rate_limits, HEADERS, post, login, registration
from test_profile_polls import outbox_token

@pytest.mark.parametrize("session", ["same", "different", "none"])
def test_auto_verification_logout_order_privacy_and_other_devices(app, client, monkeypatch, session):
    values = registration()
    with TestClient(app, headers=HEADERS) as owner, TestClient(app, headers=HEADERS) as device:
        post(owner, "/auth/register", values, 201)
        link = outbox_token(app, values["email"])
        owner_id = owner.get("/api/state").json()["user"]["id"]
        login(device, "luffy")
        if session == "same": post(client, "/auth/login", {"email": values["email"], "password": values["password"]})
        elif session == "different": login(client, "luffy")
        old = client.cookies.get("joinpal_session")
        consume = app.state.service.consume
        def checked(*args, **kwargs):
            if old:
                with app.state.db.engine.connect() as conn:
                    assert conn.scalar(text("SELECT COUNT(*) FROM api_session WHERE token_hash=:hash"), {"hash": digest(old)}) == 0
            return consume(*args, **kwargs)
        monkeypatch.setattr(app.state.service, "consume", checked)
        logout = client.post("/api/auth/logout")
        assert logout.status_code == 200 and "max-age=0" in logout.headers["set-cookie"].lower()
        response = client.post("/api/auth/verify", json={"token": link})
        assert response.status_code == 200
        assert response.json() == {"ok": True, "purpose": "REGISTRATION", "sessionMatch": "none"}
        assert "set-cookie" not in response.headers
        assert "no-store" in response.headers["cache-control"]
        assert client.get("/api/state").json()["user"] is None
        assert owner.get("/api/state").json()["user"]["id"] == owner_id
        assert owner.get("/api/state").json()["user"]["verified"]
        assert device.get("/api/state").json()["user"]["id"] == "luffy"

@pytest.mark.parametrize("failure", ["invalid", "expired", "used", "wrong-purpose", "suspended", "mismatch", "malformed"])
def test_auto_verification_failure_still_logs_out_without_mutating_token_owner(app, client, failure):
    values = registration()
    with TestClient(app, headers=HEADERS) as owner, TestClient(app, headers=HEADERS) as device:
        post(owner, "/auth/register", values, 201)
        link = outbox_token(app, values["email"])
        uid = owner.get("/api/state").json()["user"]["id"]
        with app.state.db.engine.begin() as conn:
            if failure == "expired": conn.execute(text("UPDATE email_verification SET expires_at=:at WHERE token_hash=:hash"), {"at": now(), "hash": digest(link)})
            if failure == "used": conn.execute(text("UPDATE email_verification SET used_at=:at WHERE token_hash=:hash"), {"at": now(), "hash": digest(link)})
            if failure == "wrong-purpose":
                app.state.service.issue(conn, conn.execute(text("SELECT * FROM user WHERE user_id=:id"), {"id": uid}).mappings().one(), "RESET")
            if failure == "suspended": conn.execute(text("UPDATE user SET account_status='SUSPENDED' WHERE user_id=:id"), {"id": uid})
            if failure == "mismatch": conn.execute(text("UPDATE email_verification SET target_email='mismatch@example.test' WHERE token_hash=:hash"), {"hash": digest(link)})
        if failure == "wrong-purpose": link = outbox_token(app, values["email"], "reset")
        login(device, "luffy"); login(client, "luffy")
        old = client.cookies.get("joinpal_session")
        logout = client.post("/api/auth/logout")
        assert logout.status_code == 200 and "max-age=0" in logout.headers["set-cookie"].lower()
        response = client.post("/api/auth/verify", json={} if failure == "malformed" else {"token": "invalid" if failure == "invalid" else link})
        assert response.status_code in (400, 403, 422)
        assert "set-cookie" not in response.headers
        assert client.get("/api/state").json()["user"] is None
        assert device.get("/api/state").json()["user"]["id"] == "luffy"
        with app.state.db.engine.connect() as conn:
            assert conn.scalar(text("SELECT COUNT(*) FROM api_session WHERE token_hash=:hash"), {"hash": digest(old)}) == 0
            assert conn.scalar(text("SELECT email_verified_at FROM user WHERE user_id=:id"), {"id": uid}) is None
            if failure not in ("used", "wrong-purpose"):
                assert conn.scalar(text("SELECT used_at FROM email_verification WHERE token_hash=:hash"), {"hash": digest(link)}) is None

def test_get_scanner_does_not_verify_or_logout(app, client):
    values = registration(); post(client, "/auth/register", values, 201)
    link = outbox_token(app, values["email"])
    assert client.get("/api/auth/verify").status_code in (404, 405)
    assert client.get("/api/state").json()["user"]["verified"] is False
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT used_at FROM email_verification WHERE token_hash=:hash"), {"hash": digest(link)}) is None


@pytest.mark.parametrize("collision", [False, True])
def test_logout_then_email_change_preserves_other_sessions(app, client, collision):
    import uuid
    values = registration()
    target = f"changed-{uuid.uuid4().hex}@example.com"
    with TestClient(app, headers=HEADERS) as owner, TestClient(app, headers=HEADERS) as device:
        post(owner, "/auth/register", values, 201)
        post(owner, "/auth/verify", {"token": outbox_token(app, values["email"])})
        owner_id = owner.get("/api/state").json()["user"]["id"]
        post(owner, "/account/email-change", {"email": target, "password": values["password"]})
        link = outbox_token(app, target)
        if collision:
            taken = registration(); taken["email"] = target
            post(client, "/auth/register", taken, 201)
        login(client, "luffy"); login(device, "luffy")
        post(client, "/auth/logout")
        result = client.post("/api/auth/verify", json={"token": link})
        assert result.status_code == (409 if collision else 200)
        assert "set-cookie" not in result.headers
        assert client.get("/api/state").json()["user"] is None
        assert device.get("/api/state").json()["user"]["id"] == "luffy"
        updated = owner.get("/api/state").json()["user"]
        assert updated["id"] == owner_id and updated["email"] == (values["email"] if collision else target)
        with app.state.db.engine.connect() as conn:
            used = conn.scalar(text("SELECT used_at FROM email_verification WHERE token_hash=:hash"), {"hash": digest(link)})
            assert (used is None) == collision


def test_logout_then_throttled_verify_preserves_token_owner_and_other_device(app, client, monkeypatch):
    values = registration()
    with TestClient(app, headers=HEADERS) as owner, TestClient(app, headers=HEADERS) as device:
        post(owner, "/auth/register", values, 201); link = outbox_token(app, values["email"])
        login(client, "luffy"); login(device, "luffy"); post(client, "/auth/logout")
        rate = app.state.service.rate
        monkeypatch.setattr(app.state.service, "rate", lambda key, *args: False if key.startswith("token:") else rate(key, *args))
        post(client, "/auth/verify", {"token": link}, 429)
        assert client.get("/api/state").json()["user"] is None
        assert not owner.get("/api/state").json()["user"]["verified"]
        assert device.get("/api/state").json()["user"]["id"] == "luffy"
        with app.state.db.engine.connect() as conn:
            assert conn.scalar(text("SELECT used_at FROM email_verification WHERE token_hash=:hash"), {"hash": digest(link)}) is None


def test_logout_database_failure_uses_existing_error_handler(client, app, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    def failed(_): raise SQLAlchemyError("test database unavailable")
    monkeypatch.setattr(app.state.service, "logout", failed)
    response = client.post("/api/auth/logout")
    assert response.status_code == 503
    assert response.json()["message"] == "資料庫暫時無法使用，請稍後重試"
