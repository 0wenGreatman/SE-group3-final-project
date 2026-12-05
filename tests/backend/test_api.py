"""Integration tests against an isolated, disposable MySQL database and local SMTP."""
import itertools
import os
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text, select
from sqlalchemy.engine import URL, make_url
from app.config import Settings
from app.main import create_app
from app.domain import now
from app.cli import demo_time, seed
from app.service import DEMO_PASSWORD, digest
from app.mail import deliver_pending

HEADERS = {"X-JoinPal-Request": "1"}


@pytest.fixture(scope="module")
def app():
    settings = Settings()
    assert settings.environment == "development", "Run tests only with local development configuration"
    database = make_url(settings.database_url)
    assert database.host in {"127.0.0.1", "localhost", "::1"}, "Integration tests require local MySQL"
    assert not database.query, "Integration tests require a direct local MySQL URL"
    root_url = URL.create(database.drivername, username="root", password=os.environ["MYSQL_ROOT_PASSWORD"],
                          host=database.host, port=database.port)
    name = "joinpal_test_" + uuid.uuid4().hex
    assert re.fullmatch(r"joinpal_test_[a-f0-9]{32}", name)
    root = create_engine(root_url)
    try:
        with root.begin() as conn:
            conn.execute(text(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
        try:
            test_settings = replace(settings, database_url=root_url.set(database=name).render_as_string(hide_password=False))
            instance = create_app(test_settings)
            try:
                instance.state.db.migrate()
                seed(instance.state.db, test_settings)
                yield instance
            finally:
                instance.state.db.engine.dispose()
        finally:
            with root.begin() as conn:
                conn.execute(text(f"DROP DATABASE `{name}`"))
    finally:
        root.dispose()


@pytest.fixture(autouse=True)
def fresh_rate_limits(app):
    # Limits are per client IP, and every test here shares one.
    with app.state.db.engine.begin() as conn:
        conn.execute(text("DELETE FROM api_rate_limit"))
        conn.execute(text("DELETE FROM api_rolling_attempt"))
        conn.execute(text("DELETE FROM api_rolling_gate"))


class EditorClient(TestClient):
    """Edits an event as a host who has just loaded it: a PUT without "version" sends the current one.

    Tests about stale or missing versions pass "version" themselves (None means the key is sent empty)."""

    def put(self, url, *args, json=None, **kwargs):
        match = re.fullmatch(r"/api/events/([^/]+)", str(url))
        if match and isinstance(json, dict) and "version" not in json:
            with self.app.state.db.engine.connect() as conn:
                current = conn.scalar(text("SELECT version FROM event WHERE event_id=:id"), {"id": match[1]})
            json = {**json, "version": current}
        return super().put(url, *args, json=json, **kwargs)


@pytest.fixture
def client(app):
    with EditorClient(app, headers=HEADERS) as client:
        yield client


def post(client, path, data=None, expected=200):
    response = client.post("/api" + path, json=data or {})
    assert response.status_code == expected, response.text
    return response.json()


def login(client, who="luffy", password=DEMO_PASSWORD):
    post(client, "/auth/login", {"email": who + "@example.com", "password": password})


def form(mode="AUTO", capacity=2):
    day = (now() + timedelta(days=10)).replace(hour=9, minute=0, second=0)
    return dict(title="API 整合驗收活動", description="這是後端整合測試建立的活動。", region="臺北市", location="測試集合處",
                type="SOCIAL", approvalMode=mode, categories=["CAT-006"], capacity=str(capacity),
                startAt=day.strftime("%Y-%m-%dT%H:%M"), endAt=(day + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
                regStartAt=(now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"), regEndAt=(day - timedelta(minutes=90)).strftime("%Y-%m-%dT%H:%M"))


def create_event(client, mode="AUTO", capacity=2):
    login(client)
    return post(client, "/events", {"values": form(mode, capacity), "publish": True}, 201)["id"]


def registration():
    return dict(name="測試會員", nickname="測試夥伴", email=f"test-{uuid.uuid4().hex}@example.com",
                password="測試密碼 with spaces 2026!", confirmPassword="測試密碼 with spaces 2026!", birthday="2000-01-01", gender="OTHER")


def email_token(app, address, route):
    deliver_pending(app.state.db, app.state.settings)
    messages_url = f"{app.state.settings.mailpit_url}/api/v1/messages"
    for _ in range(30):
        messages = httpx.get(messages_url, params={"limit": 200}, trust_env=False).json()["messages"]
        for message in messages:
            if any(to["Address"] == address for to in message["To"]):
                content = httpx.get(f"{app.state.settings.mailpit_url}/api/v1/message/{message['ID']}",
                                    trust_env=False).json()["Text"]
                match = re.search(r"/#/" + route + r"/([\w-]+)", content)
                if match:
                    return match[1]
        time.sleep(0.1)
    pytest.fail("SMTP verification message not delivered to Mailpit")


def test_public_snapshot_has_totals_without_member_pii(client):
    response = client.get("/api/state")
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "api" and len(data["events"]) >= 6
    assert data["registrations"] == [] and data["notifications"] == []
    assert all(set(u) == {"id", "nickname", "bio", "city", "tint"} for u in data["users"])
    assert next(e for e in data["events"] if e["id"] == "hike")["approvedCount"] == 2
    assert "no-store" in response.headers["cache-control"]


def test_registration_smtp_verification_cookie_and_password_reset(app, client):
    values = registration()
    response = client.post("/api/auth/register", json=values)
    assert response.status_code == 201, response.text
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api" in cookie
    assert client.get("/api/state").json()["user"]["verified"] is False
    post(client, "/events/sea/registrations", expected=403)
    verify_token = email_token(app, values["email"], "verify")
    post(client, "/auth/verify", {"token": verify_token})
    post(client, "/auth/verify", {"token": verify_token}, 400)
    assert client.get("/api/state").json()["user"]["verified"]
    post(client, "/auth/password-email", {"email": values["email"]})
    reset_token = email_token(app, values["email"], "reset")
    post(client, "/auth/reset-password", {"token": reset_token, "password": "brand-new-password-2026!", "confirmPassword": "wrong"}, 422)
    # The first failure must not consume the token; all other sessions are revoked on success.
    with TestClient(app, headers=HEADERS) as second:
        post(second, "/auth/login", {"email": values["email"], "password": values["password"]})
        post(client, "/auth/reset-password", {"token": reset_token, "password": "brand-new-password-2026!", "confirmPassword": "brand-new-password-2026!"})
        assert second.get("/api/state").json()["user"] is None
    post(client, "/auth/login", {"email": values["email"], "password": values["password"]}, 401)
    post(client, "/auth/login", {"email": values["email"], "password": "brand-new-password-2026!"})
    post(client, "/auth/reset-password", {"token": reset_token, "password": "another-password-2026!", "confirmPassword": "another-password-2026!"}, 400)


def test_validation_unknown_fields_and_csrf(client):
    values = registration()
    values["birthday"] = now().strftime("%Y-%m-%d")
    assert "birthday" in post(client, "/auth/register", values, 422)["fields"]
    values["ownerId"] = "luffy"
    response = client.post("/api/auth/register", json=values)
    assert response.status_code == 422
    assert values["password"] not in response.text
    response = client.post("/api/auth/login", json={"email": "luffy@example.com", "password": DEMO_PASSWORD}, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    response = client.post("/api/auth/logout", headers={"X-JoinPal-Request": ""})
    assert response.status_code == 403


def test_manual_ownership_privacy_and_notifications(client):
    event_id = create_event(client, "MANUAL", 1)
    post(client, f"/events/{event_id}/registrations", expected=403)
    login(client, "zoro")
    row = post(client, f"/events/{event_id}/registrations", expected=201)
    assert row["status"] == "PENDING"
    post(client, f"/registrations/{row['id']}/review", {"decision": "APPROVED"}, 403)
    post(client, f"/events/{event_id}/registrations", expected=409)
    login(client, "luffy")
    state = client.get("/api/state").json()
    person = next(u for u in state["users"] if u["id"] == "zoro")
    assert person["email"] == "zoro@example.com" and "birthday" not in person
    assert post(client, f"/registrations/{row['id']}/review", {"decision": "APPROVED"})["status"] == "APPROVED"
    login(client, "zoro")
    state = client.get("/api/state").json()
    assert any(n["eventId"] == event_id and n["title"] == "報名已核准" for n in state["notifications"])
    assert all(r["userId"] == "zoro" for r in state["registrations"] if r["eventId"] == event_id)
    post(client, "/notifications/read-all")
    assert all(n["readAt"] for n in client.get("/api/state").json()["notifications"])
    login(client, "nami")
    waiting = post(client, f"/events/{event_id}/registrations", expected=201)
    login(client)
    assert post(client, f"/registrations/{waiting['id']}/review", {"decision": "APPROVED"})["status"] == "WAITLISTED"
    login(client, "nami")
    assert next(r for r in client.get("/api/state").json()["registrations"] if r["id"] == waiting["id"])["rank"] == 1


def test_concurrent_last_seat_and_duplicate_request(app, client):
    event_id = create_event(client, capacity=1)
    def apply_as(who):
        # Independent HTTP clients/sessions and SQL connections.
        with TestClient(app, headers=HEADERS) as other:
            login(other, who)
            return post(other, f"/events/{event_id}/registrations", expected=201)["status"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(pool.map(apply_as, ["zoro", "nami", "sanji"]))
    assert sorted(outcomes) == ["APPROVED", "WAITLISTED", "WAITLISTED"]
    event_id = create_event(client, capacity=2)
    login(client, "zoro")
    session_cookie = client.cookies.get("joinpal_session")
    def duplicate(_):
        with TestClient(app, headers=HEADERS) as other:
            other.cookies.set("joinpal_session", session_cookie, path="/api")
            return other.post(f"/api/events/{event_id}/registrations", json={}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(duplicate, range(2))) == [201, 409]


def test_drafts_edit_constraints_and_location_notification(client):
    login(client)
    event_id = post(client, "/events", {"values": {"title": "僅標題草稿"}}, 201)["id"]
    post(client, "/auth/logout")
    assert event_id not in [e["id"] for e in client.get("/api/state").json()["events"]]
    login(client)
    values = form()
    assert client.put(f"/api/events/{event_id}", json={"values": values, "publish": True}).status_code == 200
    login(client, "zoro")
    post(client, f"/events/{event_id}/registrations", expected=201)
    login(client)
    values["location"] = "更改後的集合處"
    assert client.put(f"/api/events/{event_id}", json={"values": values, "publish": True}).status_code == 200
    values["approvalMode"] = "MANUAL"
    assert client.put(f"/api/events/{event_id}", json={"values": values, "publish": True}).status_code == 400
    login(client, "zoro")
    assert any(n["title"] == "活動地點更新" and n["eventId"] == event_id for n in client.get("/api/state").json()["notifications"])


def test_expired_verification_is_rejected(app, client):
    values = registration()
    post(client, "/auth/register", values, 201)
    token = email_token(app, values["email"], "verify")
    table = app.state.db.table("email_verification")
    with app.state.db.engine.begin() as conn:
        conn.execute(table.update().where(table.c.token_hash == digest(token)).values(expires_at=now()))
    post(client, "/auth/verify", {"token": token}, 400)
    assert not client.get("/api/state").json()["user"]["verified"]


def test_seed_and_migration_preserve_existing_data(app, client):
    event_id = create_event(client)
    app.state.db.migrate()
    seed(app.state.db, app.state.settings)
    assert event_id in [e["id"] for e in client.get("/api/state").json()["events"]]


def test_production_config_has_no_demo_access(app):
    production = create_app(replace(app.state.settings, environment="production", dev_tools=False, cookie_secure=True))
    with TestClient(production, headers=HEADERS) as client:
        data = client.get("/api/state").json()
        assert data["demoAccounts"] == [] and data["mailpitUrl"] is None and data["devTools"] is False


def test_review_cutoff_is_independent_of_registration_cutoff(app, client):
    event_id = create_event(client, "MANUAL")
    login(client, "zoro")
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    events = app.state.db.table("event")
    with app.state.db.engine.begin() as conn:
        conn.execute(events.update().where(events.c.event_id == event_id).values(registration_end_at=now() - timedelta(minutes=1)))
    login(client)
    # Registration closed, but review is still allowed until start - 30m.
    post(client, f"/registrations/{registration_id}/review", {"decision": "APPROVED"})
    second = create_event(client, "MANUAL")
    login(client, "zoro")
    pending = post(client, f"/events/{second}/registrations", expected=201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(events.update().where(events.c.event_id == second).values(start_at=now() + timedelta(minutes=29),
                     registration_end_at=now() - timedelta(hours=2)))
    login(client)
    post(client, f"/registrations/{pending}/review", {"decision": "APPROVED"}, 400)
    assert next(r for r in client.get("/api/state").json()["registrations"] if r["id"] == pending)["status"] == "PENDING"


def test_cohost_cannot_apply_and_rejection_keeps_history(app, client):
    event_id = create_event(client, "MANUAL")
    orgs = app.state.db.table("event_organizer")
    with app.state.db.engine.begin() as conn:
        conn.execute(orgs.insert().values(organizer_id=str(uuid.uuid4()), event_id=event_id, user_id="zoro", assigned_by="luffy", assigned_at=now()))
    login(client, "zoro")
    post(client, f"/events/{event_id}/registrations", expected=403)
    login(client, "nami")
    row = post(client, f"/events/{event_id}/registrations", expected=201)
    login(client, "zoro")
    post(client, f"/registrations/{row['id']}/review", {"decision": "REJECTED", "reason": " "}, 422)
    post(client, f"/registrations/{row['id']}/review", {"decision": "REJECTED", "reason": "本次名單不符合條件"})
    login(client, "nami")
    post(client, f"/events/{event_id}/registrations", expected=201)
    rows = [r for r in client.get("/api/state").json()["registrations"] if r["eventId"] == event_id]
    assert sorted(r["status"] for r in rows) == ["PENDING", "REJECTED"]


def test_resend_cooldown_revokes_old_token_and_email_is_case_insensitive(app, client):
    values = registration()
    post(client, "/auth/register", values, 201)
    old_token = email_token(app, values["email"], "verify")
    duplicate = {**values, "email": values["email"].upper()}
    post(client, "/auth/register", duplicate, 409)
    post(client, "/auth/verification-email", {"email": values["email"]})
    table, rates = app.state.db.table("email_verification"), app.state.db.table("api_rolling_attempt")
    with app.state.db.engine.begin() as conn:
        row = conn.execute(select(table).where(table.c.token_hash == digest(old_token))).mappings().one()
        assert row["expires_at"] > now()
        conn.execute(rates.update().where(rates.c.gate_key == digest("mail:VERIFY:" + values["email"].lower())).values(occurred_at=now() - timedelta(seconds=120)))
    post(client, "/auth/verification-email", {"email": values["email"]})
    post(client, "/auth/verify", {"token": old_token}, 400)
    new_token = email_token(app, values["email"], "verify")
    assert new_token != old_token
    post(client, "/auth/verify", {"token": new_token})


ROOM_CODES = (f"{n:06d}" for n in itertools.count(7))


def private_form(code=None, **changes):
    return {**form(), "visibility": "PRIVATE_ROOM", "roomCode": next(ROOM_CODES) if code is None else code, **changes}


def create_private_event(client, code=None):
    login(client)
    values = private_form(code)
    return post(client, "/events", {"values": values, "publish": True}, 201)["id"], values["roomCode"]


def event_ids(client):
    return {e["id"] for e in client.get("/api/state").json()["events"]}


def test_private_event_requires_unique_code_and_stays_hidden(client):
    login(client)
    for bad in ("", "12345", "1234567", "12a456", "１２３４５６"):
        post(client, "/events", {"values": private_form(bad), "publish": True}, 422)
    post(client, "/events", {"values": {**form(), "roomCode": "123456"}, "publish": True}, 422)
    post(client, "/events", {"values": {**form(), "visibility": "INVITATION_ONLY"}, "publish": True}, 422)
    event_id, code = create_private_event(client)
    assert code.startswith("0")
    host_view = next(e for e in client.get("/api/state").json()["events"] if e["id"] == event_id)
    assert host_view["roomCode"] == code and host_view["visibility"] == "PRIVATE_ROOM"
    post(client, "/events", {"values": private_form(code), "publish": True}, 409)

    # A draft occupies its code too, but cannot be found with it.
    draft_code = next(ROOM_CODES)
    post(client, "/events", {"values": private_form(draft_code), "publish": False}, 201)
    post(client, "/events", {"values": private_form(draft_code), "publish": True}, 409)

    login(client, "zoro")
    post(client, "/rooms/verify", {"code": draft_code}, 404)
    assert event_id not in event_ids(client)
    post(client, f"/events/{event_id}/registrations", expected=404)
    client.cookies.clear()
    assert event_id not in event_ids(client)
    post(client, "/rooms/verify", {"code": code}, 401)


def test_room_code_grants_access_but_not_approval(client):
    event_id, code = create_private_event(client)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": "999999"}, 404)
    assert post(client, "/rooms/verify", {"code": f" {code} "})["eventId"] == event_id
    data = client.get("/api/state").json()
    event = next(e for e in data["events"] if e["id"] == event_id)
    assert event["roomCode"] == "" and event["createdBy"] is None
    assert not [r for r in data["registrations"] if r["eventId"] == event_id]
    assert post(client, f"/events/{event_id}/registrations", expected=201)["status"] == "APPROVED"


def test_private_mode_and_code_lock_after_publish(client):
    event_id, code = create_private_event(client)
    values = private_form(code)
    assert client.put(f"/api/events/{event_id}", json={"values": {**values, "visibility": "PUBLIC", "roomCode": ""}, "publish": False}).status_code == 400
    assert client.put(f"/api/events/{event_id}", json={"values": private_form(next(ROOM_CODES)), "publish": False}).status_code == 400
    assert client.put(f"/api/events/{event_id}", json={"values": {**values, "title": "新的名稱"}, "publish": False}).status_code == 200
    public_id = post(client, "/events", {"values": form(), "publish": True}, 201)["id"]
    assert client.put(f"/api/events/{public_id}", json={"values": private_form(), "publish": False}).status_code == 400


def test_draft_can_replace_code_but_old_code_is_never_reused(client):
    login(client)
    first, second = next(ROOM_CODES), next(ROOM_CODES)
    event_id = post(client, "/events", {"values": private_form(first), "publish": False}, 201)["id"]
    assert client.put(f"/api/events/{event_id}", json={"values": private_form(second), "publish": False}).status_code == 200
    # A taken code no longer blocks a draft: it saves without reserving the code, and publishing refuses it.
    assert post(client, "/events", {"values": private_form(first), "publish": False}, 201)["roomCodeTaken"] is True
    post(client, "/events", {"values": private_form(first), "publish": True}, 409)
    assert client.put(f"/api/events/{event_id}", json={"values": form(), "publish": False}).status_code == 200
    assert post(client, "/events", {"values": private_form(second), "publish": False}, 201)["roomCodeTaken"] is True
    post(client, "/events", {"values": private_form(second), "publish": True}, 409)


def test_change_room_code_keeps_active_registrants_only(app, client):
    event_id, old = create_private_event(client)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": old})
    post(client, f"/events/{event_id}/registrations", expected=201)
    login(client, "nami")
    post(client, "/rooms/verify", {"code": old})
    assert event_id in event_ids(client)
    post(client, f"/events/{event_id}/room-code", {"code": next(ROOM_CODES)}, 403)

    login(client)
    post(client, f"/events/{event_id}/room-code", {"code": old}, 409)
    post(client, f"/events/{event_id}/room-code", {"code": "12345"}, 422)
    new = next(ROOM_CODES)
    post(client, f"/events/{event_id}/room-code", {"code": new})

    login(client, "nami")
    assert event_id not in event_ids(client)
    post(client, f"/events/{event_id}/registrations", expected=404)
    post(client, "/rooms/verify", {"code": old}, 404)
    post(client, "/rooms/verify", {"code": new})
    assert event_id in event_ids(client)
    login(client, "zoro")
    assert event_id in event_ids(client)

    # A successor Owner has no change-code right, and the window closes at check-in.
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id = 'nami' WHERE event_id = :id"), {"id": event_id})
    login(client, "nami")
    post(client, f"/events/{event_id}/room-code", {"code": next(ROOM_CODES)}, 403)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id = 'luffy', registration_start_at = :start - INTERVAL 3 HOUR, "
                          "registration_end_at = :start - INTERVAL 2 HOUR, start_at = :start WHERE event_id = :id"),
                     {"id": event_id, "start": now() + timedelta(minutes=20)})
    login(client)
    post(client, f"/events/{event_id}/room-code", {"code": next(ROOM_CODES)}, 400)


def test_private_event_existence_is_hidden_from_direct_requests(client):
    event_id, code = create_private_event(client)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": code})
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    login(client, "nami")
    assert client.put(f"/api/events/{event_id}", json={"values": private_form(code), "publish": False}).status_code == 404
    post(client, f"/registrations/{registration_id}/review", {"decision": "APPROVED"}, 404)
    post(client, f"/events/{event_id}/room-code", {"code": next(ROOM_CODES)}, 404)
    # Having access is not management: the same requests are refused as forbidden.
    post(client, "/rooms/verify", {"code": code})
    assert client.put(f"/api/events/{event_id}", json={"values": private_form(code), "publish": False}).status_code == 403
    post(client, f"/registrations/{registration_id}/review", {"decision": "APPROVED"}, 403)


def test_room_code_guesses_are_rate_limited(client):
    login(client, "sanji")
    for _ in range(5):
        post(client, "/rooms/verify", {"code": "999998"}, 404)
    post(client, "/rooms/verify", {"code": "999998"}, 429)


def invite_form(**changes):
    return {**form(), "visibility": "INVITATION_ONLY", "capacity": "", **changes}


def create_invite_event(client, publish=True, **changes):
    login(client)
    return post(client, "/events", {"values": invite_form(**changes), "publish": publish}, 201)["id"]


def my_invitation(client, event_id):
    return next(i for i in client.get("/api/state").json()["invitations"] if i["eventId"] == event_id)


def invite_and_accept(client, event_id, who="zoro"):
    login(client)
    invitation_id = post(client, f"/events/{event_id}/invitations", {"userId": who}, 201)["id"]
    login(client, who)
    post(client, f"/invitations/{invitation_id}/accept")
    return invitation_id


def test_invitation_event_has_no_capacity_and_is_hidden(client):
    login(client)
    post(client, "/events", {"values": invite_form(capacity="5"), "publish": True}, 422)
    event_id = create_invite_event(client)
    assert next(e for e in client.get("/api/state").json()["events"] if e["id"] == event_id)["capacity"] is None
    login(client, "zoro")
    assert event_id not in event_ids(client)
    post(client, f"/events/{event_id}/registrations", expected=404)
    client.cookies.clear()
    assert event_id not in event_ids(client)


def test_invite_by_email_shows_nickname_and_refuses_invalid_targets(client):
    event_id = create_invite_event(client)
    assert post(client, f"/events/{event_id}/invitations/preview", {"reference": "ZORO@example.com"}) == {"id": "zoro", "nickname": "索隆"}
    for address in ("nobody@example.com", "luffy@example.com"):
        post(client, f"/events/{event_id}/invitations/preview", {"reference": address}, 404)
        post(client, f"/events/{event_id}/invitations", {"userId": address.split("@")[0]}, 404)
    post(client, f"/events/{event_id}/invitations", {"email": "not-an-email"}, 422)
    post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)
    post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 409)
    public_id = post(client, "/events", {"values": form(), "publish": True}, 201)["id"]
    post(client, f"/events/{public_id}/invitations", {"userId": "zoro"}, 400)
    login(client, "nami")
    post(client, f"/events/{event_id}/invitations", {"userId": "sanji"}, 404)


def test_accepted_invitation_allows_registration_without_capacity(client):
    event_id = create_invite_event(client)
    invitation_id = post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)["id"]
    login(client, "zoro")
    data = client.get("/api/state").json()
    note = next(n for n in data["notifications"] if n["invitationId"] == invitation_id)
    assert note["readAt"] is None and event_id in {e["id"] for e in data["events"]}
    post(client, f"/events/{event_id}/registrations", expected=403)
    post(client, f"/invitations/{invitation_id}/accept")
    post(client, f"/invitations/{invitation_id}/accept", expected=409)
    data = client.get("/api/state").json()
    assert next(n for n in data["notifications"] if n["invitationId"] == invitation_id)["readAt"]
    assert my_invitation(client, event_id)["usable"] is True
    assert post(client, f"/events/{event_id}/registrations", expected=201)["status"] == "APPROVED"
    assert my_invitation(client, event_id)["usable"] is False


def test_forwarded_invitation_gives_another_account_nothing(client):
    event_id = create_invite_event(client)
    invitation_id = post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)["id"]
    login(client, "sanji")
    post(client, f"/invitations/{invitation_id}/accept", expected=404)
    post(client, f"/invitations/{invitation_id}/decline", expected=404)
    post(client, f"/invitations/{invitation_id}/revoke", expected=404)
    data = client.get("/api/state").json()
    assert event_id not in {e["id"] for e in data["events"]}
    assert invitation_id not in {i["id"] for i in data["invitations"]}
    post(client, f"/events/{event_id}/registrations", expected=404)


def test_manual_invitation_review_approves_directly(client):
    event_id = create_invite_event(client, approvalMode="MANUAL")
    invite_and_accept(client, event_id)
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    login(client)
    assert post(client, f"/registrations/{registration_id}/review", {"decision": "APPROVED"})["status"] == "APPROVED"


def test_decline_removes_access_and_owner_can_invite_again(client):
    event_id = create_invite_event(client)
    invitation_id = post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)["id"]
    login(client, "zoro")
    post(client, f"/invitations/{invitation_id}/decline")
    assert event_id not in event_ids(client)
    assert my_invitation(client, event_id)["status"] == "DECLINED"
    invite_and_accept(client, event_id)
    assert event_id in event_ids(client)


def test_host_receives_invitations_oldest_first_not_by_id(app, client):
    event_id = create_invite_event(client)
    ids = []
    for who in ("zoro", "zoro", "sanji"):
        ids.append(post(client, f"/events/{event_id}/invitations", {"userId": who}, 201)["id"])
        if who == "zoro" and len(ids) == 1:
            login(client, "zoro")
            post(client, f"/invitations/{ids[0]}/decline")
            login(client)
    # Issue times run opposite to id order, so an unsorted read would come back by id.
    issued = sorted(ids, reverse=True)
    with app.state.db.engine.begin() as conn:
        for offset, invitation_id in enumerate(issued):
            conn.execute(text("UPDATE invitation SET issued_at=:at WHERE invitation_id=:id"),
                         {"at": now() - timedelta(minutes=10 - offset), "id": invitation_id})
    rows = [i["id"] for i in client.get("/api/state").json()["invitations"] if i["eventId"] == event_id]
    assert rows == issued


def test_rejected_applicant_needs_a_new_accepted_invitation(client):
    event_id = create_invite_event(client, approvalMode="MANUAL")
    invite_and_accept(client, event_id)
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    login(client)
    post(client, f"/registrations/{registration_id}/review", {"decision": "REJECTED", "reason": "名額已安排"})
    login(client, "zoro")
    post(client, f"/events/{event_id}/registrations", expected=403)
    invite_and_accept(client, event_id)
    assert post(client, f"/events/{event_id}/registrations", expected=201)["status"] == "PENDING"


def test_revoke_cancels_registration_notifies_and_removes_access(app, client):
    event_id = create_invite_event(client)
    invitation_id = invite_and_accept(client, event_id)
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    post(client, f"/invitations/{invitation_id}/revoke", expected=403)
    login(client)
    post(client, f"/invitations/{invitation_id}/revoke")
    post(client, f"/invitations/{invitation_id}/revoke", expected=409)
    host_view = client.get("/api/state").json()
    assert next(r for r in host_view["registrations"] if r["id"] == registration_id)["status"] == "CANCELLED"
    login(client, "zoro")
    data = client.get("/api/state").json()
    assert event_id not in {e["id"] for e in data["events"]}
    assert any(n["title"] == "活動邀請已撤銷" and n["eventId"] == event_id for n in data["notifications"])
    post(client, f"/invitations/{invitation_id}/accept", expected=409)
    post(client, f"/events/{event_id}/registrations", expected=404)


def test_draft_invitations_stay_hidden_until_publish(client):
    event_id = create_invite_event(client, publish=False)
    invitation_id = post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)["id"]
    login(client, "zoro")
    data = client.get("/api/state").json()
    assert event_id not in {e["id"] for e in data["events"]}
    assert invitation_id not in {i["id"] for i in data["invitations"]}
    assert invitation_id not in {n["invitationId"] for n in data["notifications"]}
    post(client, f"/invitations/{invitation_id}/accept", expected=404)
    login(client)
    assert client.put(f"/api/events/{event_id}", json={"values": invite_form(), "publish": True}).status_code == 200
    login(client, "zoro")
    assert [n["invitationId"] for n in client.get("/api/state").json()["notifications"]].count(invitation_id) == 1


def test_invitation_windows_and_successor_owner(app, client):
    event_id = create_invite_event(client)
    invitation_id = post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id = 'nami' WHERE event_id = :id"), {"id": event_id})
    login(client, "nami")
    post(client, f"/events/{event_id}/invitations", {"userId": "sanji"}, 403)
    post(client, f"/invitations/{invitation_id}/revoke", expected=403)
    # Responding closes with registration; revoking stays open until check-in.
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id = 'luffy', registration_start_at = :now - INTERVAL 2 DAY, "
                          "registration_end_at = :now - INTERVAL 1 DAY WHERE event_id = :id"), {"id": event_id, "now": now()})
    login(client, "zoro")
    post(client, f"/invitations/{invitation_id}/accept", expected=400)
    login(client)
    post(client, f"/invitations/{invitation_id}/revoke")
    other = post(client, f"/events/{event_id}/invitations", {"userId": "sanji"}, 201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET start_at = :start, end_at = :start + INTERVAL 2 HOUR WHERE event_id = :id"),
                     {"id": event_id, "start": now() + timedelta(minutes=20)})
    post(client, f"/invitations/{other}/revoke", expected=400)


def registered_event(app, client, who="zoro", phase="checkin"):
    """A public event with one approved registration, moved into the given phase."""
    event_id = create_event(client)
    login(client, who)
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    demo_time(app.state.db, app.state.settings, event_id, phase)
    return event_id, registration_id


def my_registration(client, registration_id):
    return next(r for r in client.get("/api/state").json()["registrations"] if r["id"] == registration_id)


def test_self_check_in_records_once_and_repeats_the_result(app, client):
    event_id, registration_id = registered_event(app, client)
    first = post(client, f"/events/{event_id}/check-in")
    assert first["status"] == "CHECKED_IN"
    again = post(client, f"/events/{event_id}/check-in")
    assert again == {"status": "ALREADY", "checkedAt": first["checkedAt"]}
    row = my_registration(client, registration_id)
    assert row["checkedInAt"] == first["checkedAt"] and row["checkInMethod"] == "SELF"
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT COUNT(*) FROM check_in WHERE registration_id = :id"), {"id": registration_id}) == 1
        assert conn.scalar(text("SELECT operator_id FROM check_in WHERE registration_id = :id"), {"id": registration_id}) == "zoro"


def test_check_in_window_boundaries(app, client):
    event_id, registration_id = registered_event(app, client)
    def move(start):
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE event SET registration_start_at = :start - INTERVAL 3 HOUR, registration_end_at = :start - INTERVAL 2 HOUR, "
                              "start_at = :start, end_at = :start + INTERVAL 1 HOUR WHERE event_id = :id"), {"id": event_id, "start": start})
    move(now() + timedelta(minutes=40))
    post(client, f"/events/{event_id}/check-in", expected=400)
    move(now() - timedelta(hours=1, seconds=5))
    post(client, f"/events/{event_id}/check-in", expected=400)
    login(client)
    post(client, f"/registrations/{registration_id}/check-in", expected=400)
    move(now() - timedelta(minutes=10))
    assert post(client, f"/registrations/{registration_id}/check-in")["checkedAt"]


def test_check_in_requires_approved_registration_and_access(app, client):
    event_id, registration_id = registered_event(app, client)
    login(client)
    post(client, f"/events/{event_id}/check-in", expected=403)
    login(client, "nami")
    post(client, f"/events/{event_id}/check-in", expected=403)
    private_id, code = create_private_event(client)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": code})
    private_registration = post(client, f"/events/{private_id}/registrations", expected=201)["id"]
    demo_time(app.state.db, app.state.settings, private_id, "checkin")
    login(client, "nami")
    post(client, f"/events/{private_id}/check-in", expected=404)
    post(client, f"/registrations/{private_registration}/check-in", expected=404)
    client.cookies.clear()
    post(client, f"/events/{event_id}/check-in", expected=401)


def test_pending_registration_cannot_check_in(app, client):
    event_id = create_event(client, mode="MANUAL")
    login(client, "zoro")
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    demo_time(app.state.db, app.state.settings, event_id, "checkin")
    post(client, f"/events/{event_id}/check-in", expected=403)
    login(client)
    post(client, f"/registrations/{registration_id}/check-in", expected=400)


def test_manual_check_in_is_host_only_and_audited(app, client):
    event_id, registration_id = registered_event(app, client)
    post(client, f"/registrations/{registration_id}/check-in", expected=403)
    login(client, "nami")
    post(client, f"/registrations/{registration_id}/check-in", expected=403)
    login(client)
    post(client, f"/registrations/{registration_id}/check-in")
    post(client, f"/registrations/{registration_id}/check-in", expected=409)
    row = my_registration(client, registration_id)
    assert row["checkInMethod"] == "MANUAL" and row["checkedInAt"]
    with app.state.db.engine.connect() as conn:
        log = conn.execute(text("SELECT actor_id, action, outcome FROM audit_log WHERE target_id = :id"), {"id": registration_id}).one()
        assert tuple(log) == ("luffy", "MANUAL_CHECK_IN", "SUCCESS")
        assert conn.scalar(text("SELECT operator_id FROM check_in WHERE registration_id = :id"), {"id": registration_id}) == "luffy"
    login(client, "zoro")
    assert post(client, f"/events/{event_id}/check-in")["status"] == "ALREADY"


def test_check_in_is_unique_across_registration_history(app, client):
    event_id, first = registered_event(app, client)
    post(client, f"/events/{event_id}/check-in")
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE registration SET status = 'CANCELLED' WHERE registration_id = :id"), {"id": first})
        conn.execute(text("INSERT INTO registration (registration_id, event_id, user_id, status, registered_at) "
                          "VALUES (:id, :event, 'zoro', 'APPROVED', NOW())"), {"id": "later-" + event_id[:20], "event": event_id})
    assert post(client, f"/events/{event_id}/check-in")["status"] == "ALREADY"
    login(client)
    post(client, f"/registrations/later-{event_id[:20]}/check-in", expected=409)


def test_concurrent_self_and_manual_check_in_record_once(app, client):
    event_id, registration_id = registered_event(app, client)
    with TestClient(app, headers=HEADERS) as host:
        login(host)
        with ThreadPoolExecutor(2) as pool:
            responses = list(pool.map(lambda call: call(), [
                lambda: client.post(f"/api/events/{event_id}/check-in", json={}),
                lambda: host.post(f"/api/registrations/{registration_id}/check-in", json={}),
            ]))
    assert all(r.status_code in (200, 409) for r in responses), [r.text for r in responses]
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT COUNT(*) FROM check_in WHERE registration_id = :id"), {"id": registration_id}) == 1


def test_taken_down_or_cancelled_event_blocks_check_in(app, client):
    event_id, registration_id = registered_event(app, client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status = 'TAKEN_DOWN' WHERE event_id = :id"), {"id": event_id})
    post(client, f"/events/{event_id}/check-in", expected=400)
    login(client)
    post(client, f"/registrations/{registration_id}/check-in", expected=400)


def test_invitation_event_check_in_after_revoke_is_refused(app, client):
    event_id = create_invite_event(client)
    invitation_id = invite_and_accept(client, event_id)
    post(client, f"/events/{event_id}/registrations", expected=201)
    login(client)
    post(client, f"/invitations/{invitation_id}/revoke")
    demo_time(app.state.db, app.state.settings, event_id, "checkin")
    login(client, "zoro")
    post(client, f"/events/{event_id}/check-in", expected=404)


def test_demo_time_is_development_only(app):
    with pytest.raises(RuntimeError):
        demo_time(app.state.db, replace(app.state.settings, dev_tools=False), "sea", "checkin")
    with pytest.raises(RuntimeError):
        demo_time(app.state.db, replace(app.state.settings, environment="production"), "sea", "checkin")


def ended_and_checked_in(app, client, who="zoro"):
    """A public event whose participant checked in and which has now ended."""
    event_id, registration_id = registered_event(app, client, who)
    post(client, f"/events/{event_id}/check-in")
    demo_time(app.state.db, app.state.settings, event_id, "ended")
    return event_id


def board(client):
    return client.get("/api/board").json()


def test_share_requires_ended_event_and_own_check_in(app, client):
    event_id, registration_id = registered_event(app, client)
    post(client, f"/events/{event_id}/reviews", {"rating": 5}, 400)
    login(client, "nami")
    post(client, f"/events/{event_id}/registrations", expected=400)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO registration (registration_id, event_id, user_id, status, registered_at) "
                          "VALUES (:id, :event, 'nami', 'APPROVED', NOW())"), {"id": "nami-" + event_id[:28], "event": event_id})
    login(client, "zoro")
    post(client, f"/events/{event_id}/check-in")
    demo_time(app.state.db, app.state.settings, event_id, "ended")
    login(client, "nami")
    post(client, f"/events/{event_id}/reviews", {"rating": 4}, 403)
    login(client)
    post(client, f"/events/{event_id}/reviews", {"rating": 4}, 403)
    login(client, "sanji")
    post(client, f"/events/{event_id}/reviews", {"rating": 4}, 403)
    login(client, "zoro")
    assert event_id in {e["eventId"] for e in board(client)["eligible"]}
    post(client, f"/events/{event_id}/reviews", {"rating": 5}, 201)
    assert event_id not in {e["eventId"] for e in board(client)["eligible"]}


def test_share_validation(app, client):
    event_id = ended_and_checked_in(app, client)
    for values in ({"rating": 0}, {"rating": 6}, {"rating": "5"}, {"rating": 3, "text": "好" * 301}, {"rating": 3, "extra": 1}):
        post(client, f"/events/{event_id}/reviews", values, 422)
    share_id = post(client, f"/events/{event_id}/reviews", {"rating": 3, "text": "  " + "好" * 300 + "  "}, 201)["id"]
    share = next(x for x in board(client)["shares"] if x["id"] == share_id)
    assert share["text"] == "好" * 300 and share["rating"] == 3 and share["mine"]


def test_one_live_share_self_delete_reposts_admin_delete_blocks(app, client):
    event_id = ended_and_checked_in(app, client)
    first = post(client, f"/events/{event_id}/reviews", {"rating": 4, "text": "第一次"}, 201)["id"]
    post(client, f"/events/{event_id}/reviews", {"rating": 5}, 409)
    post(client, f"/reviews/{first}/delete")
    post(client, f"/reviews/{first}/delete", expected=409)
    assert first not in {x["id"] for x in board(client)["shares"]}
    second = post(client, f"/events/{event_id}/reviews", {"rating": 5, "text": "重新發表"}, 201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE review SET delete_source = 'ADMIN', deleted_at = NOW() WHERE review_id = :id"), {"id": second})
    post(client, f"/events/{event_id}/reviews", {"rating": 5}, 403)
    assert event_id not in {e["eventId"] for e in board(client)["eligible"]}
    assert second not in {x["id"] for x in board(client)["shares"]}


def test_only_the_author_edits_or_deletes(app, client):
    event_id = ended_and_checked_in(app, client)
    share_id = post(client, f"/events/{event_id}/reviews", {"rating": 2, "text": "普通"}, 201)["id"]
    login(client, "nami")
    assert client.put(f"/api/reviews/{share_id}", json={"rating": 1}).status_code == 403
    post(client, f"/reviews/{share_id}/delete", expected=403)
    login(client, "zoro")
    assert client.put(f"/api/reviews/{share_id}", json={"rating": 5, "text": "改成很好"}).status_code == 200
    share = next(x for x in board(client)["shares"] if x["id"] == share_id)
    assert share["rating"] == 5 and share["text"] == "改成很好" and share["updatedAt"]
    assert client.put("/api/reviews/no-such-review", json={"rating": 5}).status_code == 404


def test_board_is_public_and_masks_restricted_events(app, client):
    public_id = ended_and_checked_in(app, client)
    post(client, f"/events/{public_id}/reviews", {"rating": 5, "text": "公開活動心得"}, 201)
    private_id, code = create_private_event(client)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": code})
    post(client, f"/events/{private_id}/registrations", expected=201)
    demo_time(app.state.db, app.state.settings, private_id, "checkin")
    post(client, f"/events/{private_id}/check-in")
    demo_time(app.state.db, app.state.settings, private_id, "ended")
    post(client, f"/events/{private_id}/reviews", {"rating": 4, "text": "私人活動心得"}, 201)
    client.cookies.clear()
    data = board(client)
    assert data["eligible"] == []
    by_text = {x["text"]: x for x in data["shares"]}
    public, private = by_text["公開活動心得"], by_text["私人活動心得"]
    assert public["event"] == {"id": public_id, "title": "API 整合驗收活動", "hostNickname": "魯夫", "hostId": "luffy", "visibility": "PUBLIC",
                               "region": "臺北市"}
    assert private["event"] == {"id": None, "title": "API 整合驗收活動", "hostNickname": "魯夫", "hostId": "luffy", "visibility": "PRIVATE_ROOM",
                                "region": None}
    assert set(private) == {"id", "event", "authorNickname", "rating", "text", "createdAt", "updatedAt", "mine"}
    assert private["authorNickname"] == "索隆" and not private["mine"]
    assert "測試集合處" not in str(data) and "後端整合測試建立的活動" not in str(data)


def test_taken_down_event_hides_shares_and_blocks_edits(app, client):
    event_id = ended_and_checked_in(app, client)
    share_id = post(client, f"/events/{event_id}/reviews", {"rating": 5, "text": "下架前的評價"}, 201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status = 'TAKEN_DOWN' WHERE event_id = :id"), {"id": event_id})
    assert share_id not in {x["id"] for x in board(client)["shares"]}
    assert client.put(f"/api/reviews/{share_id}", json={"rating": 1}).status_code == 400
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT delete_source FROM review WHERE review_id = :id"), {"id": share_id}) == "NONE"


def test_seeded_ended_event_is_ready_to_share(client):
    login(client, "zoro")
    data = board(client)
    assert "lighthouse" in {e["eventId"] for e in data["eligible"]}
    assert any(x["event"]["id"] == "lighthouse" and x["authorNickname"] == "娜美" for x in data["shares"])


def test_repeat_copies_settings_cohosts_and_invitations_only(app, client):
    event_id = create_invite_event(client, approvalMode="MANUAL", categories=["CAT-006", "CAT-007"])
    accepted = invite_and_accept(client, event_id, "zoro")
    post(client, f"/events/{event_id}/registrations", expected=201)
    login(client)
    declined = post(client, f"/events/{event_id}/invitations", {"userId": "nami"}, 201)["id"]
    revoked = post(client, f"/events/{event_id}/invitations", {"userId": "sanji"}, 201)["id"]
    post(client, f"/invitations/{revoked}/revoke")
    login(client, "nami")
    post(client, f"/invitations/{declined}/decline")
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO event_organizer (organizer_id, event_id, user_id, assigned_by, assigned_at) "
                          "VALUES (:id, :event, 'sanji', 'luffy', NOW())"), {"id": "org-" + event_id[:30], "event": event_id})
    login(client, "sanji")
    post(client, f"/events/{event_id}/repeat", expected=403)
    login(client)
    new_id = post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    assert new_id != event_id
    with app.state.db.engine.connect() as conn:
        row = conn.execute(text("SELECT * FROM event WHERE event_id = :id"), {"id": new_id}).mappings().one()
        assert row["source_event_id"] == event_id and row["created_by"] == "luffy" and row["published_at"] is None
        assert (row["visibility"], row["approval_mode"], row["capacity"], row["title"]) == ("INVITATION_ONLY", "MANUAL", None, "API 整合驗收活動")
        assert row["start_at"] is None and row["registration_start_at"] is None and row["status"] == "DRAFT"
        categories = conn.scalars(text("SELECT category_id FROM event_category WHERE event_id = :id ORDER BY category_id"), {"id": new_id}).all()
        assert categories == ["CAT-006", "CAT-007"]
        assert conn.scalars(text("SELECT user_id FROM event_organizer WHERE event_id = :id"), {"id": new_id}).all() == ["sanji"]
        invited = conn.execute(text("SELECT invitee_id, status FROM invitation WHERE event_id = :id ORDER BY invitee_id"), {"id": new_id}).all()
        assert [tuple(r) for r in invited] == [("nami", "ISSUED"), ("zoro", "ISSUED")]
        assert conn.scalar(text("SELECT COUNT(*) FROM registration WHERE event_id = :id"), {"id": new_id}) == 0
    # Copied invitations stay silent until the new draft is published.
    login(client, "zoro")
    assert new_id not in {n["eventId"] for n in client.get("/api/state").json()["notifications"]}
    assert accepted not in {i["id"] for i in client.get("/api/state").json()["invitations"] if i["eventId"] == new_id}


def test_repeat_private_event_needs_a_new_code_and_successor_can_repeat(app, client):
    event_id, code = create_private_event(client)
    new_id = post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    draft = next(e for e in client.get("/api/state").json()["events"] if e["id"] == new_id)
    assert draft["roomCode"] == "" and draft["visibility"] == "PRIVATE_ROOM" and draft["startAt"] is None
    post(client, "/events", {"values": private_form(code), "publish": True}, 409)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id = 'nami' WHERE event_id = :id"), {"id": event_id})
    login(client, "nami")
    successor_copy = post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    # The former Owner has no access left to this private event.
    login(client)
    post(client, f"/events/{event_id}/repeat", expected=404)
    post(client, f"/events/{new_id}/repeat", expected=400)
    login(client, "nami")
    assert next(e for e in client.get("/api/state").json()["events"] if e["id"] == successor_copy)["createdBy"] == "nami"



def test_taken_room_code_lets_a_draft_save_and_is_checked_before_publishing(app, client):
    """Issue: saving a draft must not fail on a taken code; the check happens at 確認發布資訊 and at publish."""
    _, taken = create_private_event(client)
    saved = post(client, "/events", {"values": private_form(taken, title="草稿"), "publish": False}, 201)
    assert saved["roomCodeTaken"] is True
    draft = next(e for e in client.get("/api/state").json()["events"] if e["id"] == saved["id"])
    assert draft["roomCode"] == "" and draft["publishedAt"] is None
    # The confirm step asks the server; nothing is reserved by checking.
    post(client, "/room-codes/check", {"code": taken, "eventId": saved["id"]}, 409)
    post(client, "/room-codes/check", {"code": "12345"}, 422)
    free = next(ROOM_CODES)
    assert post(client, "/room-codes/check", {"code": free, "eventId": saved["id"]}) == {"available": True}
    assert client.put(f"/api/events/{saved['id']}", json={"values": private_form(taken), "publish": True}).status_code == 409
    # A draft keeps its own reserved code: re-checking it is fine and an unchanged save does not report it as taken.
    response = client.put(f"/api/events/{saved['id']}", json={"values": private_form(free), "publish": False})
    # The refused publish above did not count as a save, so this is the draft's second version.
    assert response.json() == {"id": saved["id"], "roomCodeTaken": False, "version": 2}
    assert post(client, "/room-codes/check", {"code": free, "eventId": saved["id"]}) == {"available": True}
    # Another draft trying a reserved code keeps its previous code instead of losing it.
    replaced = client.put(f"/api/events/{saved['id']}", json={"values": private_form(taken), "publish": False}).json()
    assert replaced["roomCodeTaken"] is True
    assert next(e for e in client.get("/api/state").json()["events"] if e["id"] == saved["id"])["roomCode"] == free
    # Other accounts cannot use the check to confirm someone else's draft code is theirs.
    login(client, "zoro")
    post(client, "/room-codes/check", {"code": free, "eventId": saved["id"]}, 409)
    # With a free code the draft publishes normally.
    login(client)
    response = client.put(f"/api/events/{saved['id']}", json={"values": private_form(free), "publish": True})
    assert response.status_code == 200, response.text


def test_room_code_checks_share_the_reservation_rate_limit(client):
    login(client)
    for _ in range(20):
        post(client, "/room-codes/check", {"code": next(ROOM_CODES)})
    post(client, "/room-codes/check", {"code": next(ROOM_CODES)}, 429)


def test_draft_invitations_do_not_survive_publishing_as_another_access_mode(app, client):
    def zoro_view(event_id):
        login(client, "zoro")
        data = client.get("/api/state").json()
        return (event_id in {e["id"] for e in data["events"]}, [i for i in data["invitations"] if i["eventId"] == event_id],
                [n for n in data["notifications"] if n["eventId"] == event_id])

    # Invited while Invitation-only, then published as a Private Room.
    private = create_invite_event(client, publish=False)
    invitation = post(client, f"/events/{private}/invitations", {"userId": "zoro"}, 201)["id"]
    values = private_form()
    assert client.put(f"/api/events/{private}", json={"values": values, "publish": True}).status_code == 200
    assert zoro_view(private) == (False, [], [])
    post(client, f"/invitations/{invitation}/accept", expected=404)
    with app.state.db.engine.connect() as conn:
        row = conn.execute(text("SELECT status, revoked_at FROM invitation WHERE invitation_id=:id"), {"id": invitation}).one()
    assert row[0] == "REVOKED" and row[1] is not None
    post(client, f"/events/{private}/registrations", expected=404)
    post(client, "/rooms/verify", {"code": values["roomCode"]})
    assert post(client, f"/events/{private}/registrations", expected=201)["status"] == "APPROVED"

    # Published as Public: the event is listed, but no invitation card or notice.
    public = create_invite_event(client, publish=False)
    invitation = post(client, f"/events/{public}/invitations", {"userId": "zoro"}, 201)["id"]
    assert client.put(f"/api/events/{public}", json={"values": form(), "publish": True}).status_code == 200
    assert zoro_view(public) == (True, [], [])
    post(client, f"/invitations/{invitation}/decline", expected=404)

    # Switching away and back while still a draft keeps the list.
    kept = create_invite_event(client, publish=False)
    post(client, f"/events/{kept}/invitations", {"userId": "zoro"}, 201)
    assert client.put(f"/api/events/{kept}", json={"values": private_form(), "publish": False}).status_code == 200
    assert client.put(f"/api/events/{kept}", json={"values": invite_form(), "publish": True}).status_code == 200
    listed, invitations, notices = zoro_view(kept)
    assert listed and [i["status"] for i in invitations] == ["ISSUED"] and len(notices) == 1
