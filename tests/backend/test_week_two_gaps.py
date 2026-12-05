"""Week-two boundaries against disposable MySQL, frozen clocks, and local SMTP."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import pytest
from sqlalchemy import text, event
from app.domain import now, millis, Problem
from app.gaps import MemberCorrection
from app.service import Service, digest
from test_api import (app, client, fresh_rate_limits, post, login, registration,
                      create_private_event, create_invite_event, HEADERS)
from test_profile_polls import create_poll


@pytest.fixture
def clock(monkeypatch):
    current = [now()]
    for module in ("app.service", "app.gaps", "app.domain", "app.account", "app.polls"):
        monkeypatch.setattr(module + ".now", lambda: current[0])
    return current


def scalar(app, sql, **values):
    with app.state.db.engine.connect() as conn:
        return conn.scalar(text(sql), values)


def token(client):
    return client.cookies.get("joinpal_session")


def test_invite_confirmation_keeps_id_after_email_reassignment(app, client):
    eid = create_invite_event(client)
    selected = post(client, f"/events/{eid}/invitations/preview", {"reference": "ZORO@example.com"})
    assert selected == {"id": "zoro", "nickname": "索隆"}
    assert post(client, f"/events/{eid}/invitations/preview", {"reference": "zoro"}) == selected
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET email='zoro-new@example.com' WHERE user_id='zoro'"))
        conn.execute(text("UPDATE user SET email='zoro@example.com' WHERE user_id='nami'"))
    try:
        iid = post(client, f"/events/{eid}/invitations", {"userId": selected["id"]}, 201)["id"]
        assert scalar(app, "SELECT invitee_id FROM invitation WHERE invitation_id=:id", id=iid) == "zoro"
        post(client, f"/events/{eid}/invitations", {"email": "zoro@example.com"}, 422)
    finally:
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE user SET email='nami@example.com' WHERE user_id='nami'"))
            conn.execute(text("UPDATE user SET email='zoro@example.com' WHERE user_id='zoro'"))


def test_invite_selection_revalidates_target_and_owner(app, client):
    eid = create_invite_event(client)
    post(client, f"/events/{eid}/invitations/preview", {"reference": "zoro"})
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET account_status='SUSPENDED' WHERE user_id='zoro'"))
    try:
        post(client, f"/events/{eid}/invitations", {"userId": "zoro"}, 404)
    finally:
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE user SET account_status='ACTIVE' WHERE user_id='zoro'"))
    login(client, "nami")
    post(client, f"/events/{eid}/invitations", {"userId": "zoro"}, 404)


def test_exact_invite_identity_rejects_accented_email_and_member_id(client):
    eid = create_invite_event(client)
    for reference in ("zóro@example.com", "zóro"):
        post(client, f"/events/{eid}/invitations/preview", {"reference": reference}, 404)
    post(client, f"/events/{eid}/invitations", {"userId": "zóro"}, 404)
    assert post(client, f"/events/{eid}/invitations/preview", {"reference": " ZORO@EXAMPLE.COM "})["id"] == "zoro"


@pytest.fixture
def admin(app, client):
    login(client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET platform_role='ADMIN' WHERE user_id='luffy'"))
    yield client
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET platform_role='USER', account_status='ACTIVE', email_verified_at=NOW() WHERE user_id='luffy'"))


def test_admin_exact_projection_partial_correction_and_atomic_audit(app, admin):
    found = post(admin, "/admin/members/lookup", {"reference": "ZORO@example.com"})
    assert set(found) == {"id", "nickname", "gender", "birthday"}
    assert post(admin, "/admin/members/lookup", {"reference": "zoro"}) == found
    post(admin, "/admin/members/lookup", {"reference": "zor"}, 404)
    response = admin.patch("/api/admin/members/zoro", json={"birthday": "2020-02-29", "reason": "😀" * 500, "confirmed": True})
    assert response.status_code == 200, response.text
    assert response.json()["gender"] == found["gender"]
    assert post(admin, "/admin/members/lookup", {"reference": "zoro"})["birthday"] == "2020-02-29"
    assert scalar(app, "SELECT account_status FROM user WHERE user_id='zoro'") == "ACTIVE"
    with app.state.db.engine.connect() as conn:
        row = conn.execute(text("SELECT * FROM audit_log WHERE action='CORRECT_MEMBER' AND target_id='zoro' ORDER BY occurred_at DESC")).mappings().first()
    assert row["actor_id"] == "luffy" and row["summary"] == "😀" * 500 and row["before_state"] is None
    assert json.loads(row["after_state"]) == {"changedFields": ["birthday"]}


@pytest.mark.parametrize("changes", [
    {}, {"gender": "INVALID"}, {"gender": None}, {"birthday": "2026-02-30"},
    {"birthday": "2999-01-01"}, {"birthday": "2020-2-01"}, {"birthday": None},
    {"gender": "OTHER", "reason": ""}, {"gender": "OTHER", "reason": "a" * 501},
    {"gender": "OTHER", "confirmed": False}, {"gender": "OTHER", "role": "ADMIN"},
])
def test_admin_rejects_invalid_corrections(admin, changes):
    assert admin.patch("/api/admin/members/zoro", json={"reason": "登錄錯誤", "confirmed": True, **changes}).status_code == 422


def test_admin_requires_reason_confirmation_and_actual_change(admin):
    target = post(admin, "/admin/members/lookup", {"reference": "zoro"})
    for body in ({"gender": target["gender"], "reason": "相同", "confirmed": True},
                 {"birthday": "2000-01-01", "confirmed": True}, {"birthday": "2000-01-01", "reason": "更正"}):
        assert admin.patch("/api/admin/members/zoro", json=body).status_code == 422


def test_admin_exact_email_and_member_identity(admin):
    for reference in ("zóro@example.com", "zóro"):
        post(admin, "/admin/members/lookup", {"reference": reference}, 404)
    assert post(admin, "/admin/members/lookup", {"reference": " ZORO@EXAMPLE.COM "})["id"] == "zoro"
    assert admin.patch("/api/admin/members/zóro", json={"birthday": "2010-01-01", "reason": "更正", "confirmed": True}).status_code == 404


def test_admin_audit_failure_rolls_back_correction(app, admin):
    before = post(admin, "/admin/members/lookup", {"reference": "zoro"})
    def fail_audit(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO audit_log"):
            raise RuntimeError("test audit failure")
    event.listen(app.state.db.engine, "before_cursor_execute", fail_audit)
    try:
        with pytest.raises(RuntimeError, match="test audit failure"):
            app.state.service.correct_member(token(admin), "zoro", MemberCorrection(birthday="2019-01-01", reason="更正", confirmed=True))
    finally:
        event.remove(app.state.db.engine, "before_cursor_execute", fail_audit)
    assert post(admin, "/admin/members/lookup", {"reference": "zoro"}) == before


def test_admin_authorization_is_not_public_role_or_owner(app, client):
    login(client)
    post(client, "/admin/members/lookup", {"reference": "zoro"}, 403)
    assert client.patch("/api/admin/members/zoro", json={"gender": "OTHER", "reason": "更正", "confirmed": True}).status_code == 403
    post(client, "/admin/members/lookup", {"reference": "zoro", "role": "ADMIN"}, 422)
    client.cookies.clear()
    post(client, "/admin/members/lookup", {"reference": "zoro"}, 401)


def test_suspended_unverified_admin_denied_but_inactive_targets_allowed(app, admin):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET account_status='SUSPENDED' WHERE user_id='zoro'"))
    try:
        assert post(admin, "/admin/members/lookup", {"reference": "zoro"})["id"] == "zoro"
    finally:
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE user SET account_status='ACTIVE' WHERE user_id='zoro'"))
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET email_verified_at=NULL WHERE user_id='luffy'"))
    post(admin, "/admin/members/lookup", {"reference": "zoro"}, 403)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET email_verified_at=NOW(), account_status='SUSPENDED' WHERE user_id='luffy'"))
    post(admin, "/admin/members/lookup", {"reference": "zoro"}, 401)


def test_room_rolling_window_lock_expiry_success_and_account_isolation(app, client, clock):
    eid, code = create_private_event(client)
    login(client, "zoro")
    base = clock[0]
    for _ in range(4): post(client, "/rooms/verify", {"code": "bad"}, 404)
    assert post(client, "/rooms/verify", {"code": code}) == {"eventId": eid}
    clock[0] = base + timedelta(seconds=60)
    post(client, "/rooms/verify", {"code": "bad"}, 404)  # four old failures leave the rolling window
    assert post(client, "/rooms/verify", {"code": code})["eventId"] == eid
    for _ in range(4): post(client, "/rooms/verify", {"code": "bad"}, 404)
    post(client, "/rooms/verify", {"code": code}, 429)
    assert client.get("/api/state").json()["user"]["id"] == "zoro"
    clock[0] += timedelta(seconds=299)
    post(client, "/rooms/verify", {"code": code}, 429)
    login(client, "nami")
    post(client, "/rooms/verify", {"code": code})
    login(client, "zoro")
    clock[0] += timedelta(seconds=1)
    post(client, "/rooms/verify", {"code": code})


def test_room_parallel_fifth_and_shared_event_poll_gate(app, client, clock):
    login(client)
    pid = create_poll(client, accessMode="PRIVATE_ROOM", roomCode="987654")
    login(client, "zoro")
    session = token(client)
    for _ in range(4): post(client, "/rooms/verify", {"code": "bad"}, 404)
    def attempt(_):
        try: Service(app.state.db, app.state.settings).verify_room(session, "bad")
        except Problem as error: return error.status
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [404, 429]
    post(client, "/rooms/verify", {"code": "987654"}, 429)
    clock[0] += timedelta(seconds=300)
    assert post(client, "/rooms/verify", {"code": "987654"}) == {"pollId": pid}
    client.cookies.clear()
    post(client, "/rooms/verify", {"code": "bad"}, 401)
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=digest("room:zoro")) == 5


def test_nonstring_room_guesses_count_but_unauthorized_and_bad_envelopes_do_not(app, client, clock):
    eid, code = create_private_event(client)
    for value in (123456, None, ["123456"]):
        post(client, f"/events/{eid}/room-code", {"code": value}, 422)
    login(client, "zoro")
    for value in (123456, None, ["123456"], {}, True):
        response = post(client, "/rooms/verify", {"code": value}, 404)
        assert response["message"] == "房間碼不正確或已失效"
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=digest("room:zoro")) == 5
    post(client, "/rooms/verify", {"code": code}, 429)
    post(client, "/rooms/verify", {"code": None}, 429)
    post(client, "/rooms/verify", {"code": None, "role": "ADMIN"}, 422)
    post(client, "/rooms/verify", {}, 422)
    client.cookies.clear()
    for value in (123456, None, ["123456"]):
        post(client, "/rooms/verify", {"code": value}, 401)
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=digest("room:zoro")) == 5
    clock[0] += timedelta(seconds=300)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": code})


def test_accented_mail_requests_do_not_resolve_or_invalidate_other_identity(app, client, clock):
    post(client, "/auth/password-email", {"email": "ZORO@example.com"})
    before = scalar(app, "SELECT COUNT(*) FROM api_mail_outbox WHERE recipient='zoro@example.com'")
    active = scalar(app, "SELECT COUNT(*) FROM password_reset WHERE user_id='zoro' AND invalidated_at IS NULL")
    for offset, address in [(120, "zóro@example.com"), (240, "zörö@example.com"), (360, "zòro@example.com")]:
        clock[0] += timedelta(seconds=offset)
        post(client, "/auth/password-email", {"email": address})
    assert scalar(app, "SELECT COUNT(*) FROM api_mail_outbox WHERE recipient='zoro@example.com'") == before
    assert scalar(app, "SELECT COUNT(*) FROM password_reset WHERE user_id='zoro' AND invalidated_at IS NULL") == active
    # Known and accented unknown identities have separate, consistently normalized gates.
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=digest("mail:RESET:zoro@example.com")) == 1
    post(client, "/auth/verification-email", {"email": " MISSING@EXAMPLE.COM "})
    post(client, "/auth/verification-email", {"email": "missing@example.com"})
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=digest("mail:VERIFY:missing@example.com")) == 1


def test_mail_spacing_hour_boundary_casefold_and_preserved_tokens(app, client, clock):
    values = registration()
    post(client, "/auth/register", values, 201)
    address, base = values["email"], clock[0]
    def mails(): return scalar(app, "SELECT COUNT(*) FROM api_mail_outbox WHERE recipient=:address", address=address)
    for seconds, expected in [(119, 1), (120, 2), (239, 2), (240, 3), (3599, 3), (3600, 4)]:
        clock[0] = base + timedelta(seconds=seconds)
        before = scalar(app, "SELECT COUNT(*) FROM email_verification WHERE target_email=:address AND expires_at > :at", address=address, at=clock[0])
        post(client, "/auth/verification-email", {"email": address.upper()})
        assert mails() == expected
        if seconds in (119, 239):
            assert scalar(app, "SELECT COUNT(*) FROM email_verification WHERE target_email=:address AND expires_at > :at", address=address, at=clock[0]) == before


def test_mail_unknown_quota_shared_ip_uniform_rejection_and_exact_expiry(app, client, clock):
    base = clock[0]
    for i in range(15):
        address = "zoro@example.com" if i == 0 else f"missing-{i}@example.com"
        assert client.post("/api/auth/password-email", json={"email": address}, headers={"X-Forwarded-For": f"10.1.1.{i}"}).status_code == 200
    for address in ("zoro@example.com", "unknown@example.com"):
        post(client, "/auth/verification-email", {"email": address}, 429)
    clock[0] = base + timedelta(seconds=59)
    post(client, "/auth/password-email", {"email": "unknown@example.com"}, 429)
    clock[0] = base + timedelta(seconds=60)
    post(client, "/auth/password-email", {"email": "unknown@example.com"})


@pytest.mark.parametrize("source", ["railway", "cloud-run"])
def test_edge_ip_quota_separates_visitors_and_ignores_spoofed_prefixes(app, client, monkeypatch, source):
    monkeypatch.setattr(app.state.settings, "client_ip_source", source)
    for i in range(16):
        forwarded = f"198.51.100.{i}" + (", 203.0.113.7" if source == "cloud-run" else "")
        response = client.post("/api/auth/password-email", json={"email": "no-railway-user@example.com"},
                               headers={"X-Real-IP": "203.0.113.7", "X-Forwarded-For": forwarded})
        assert response.status_code == (200 if i < 15 else 429)
    headers = {"X-Real-IP": "203.0.113.8"} if source == "railway" else {"X-Forwarded-For": "spoof, 203.0.113.8"}
    response = client.post("/api/auth/password-email", json={"email": "no-railway-user@example.com"},
                           headers=headers)
    assert response.status_code == 200
    post(client, "/auth/password-email", {"email": "no-railway-user@example.com"}, 503)


def test_unknown_email_quota_rolls_back_registration_and_purposes_are_separate(app, client, clock):
    values = registration()
    post(client, "/auth/verification-email", {"email": values["email"].upper()})
    post(client, "/auth/register", values, 429)
    assert scalar(app, "SELECT COUNT(*) FROM user WHERE email=:address", address=values["email"]) == 0
    assert scalar(app, "SELECT COUNT(*) FROM api_mail_outbox WHERE recipient=:address", address=values["email"]) == 0
    post(client, "/auth/password-email", {"email": values["email"]})
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=digest("mail:RESET:" + values["email"].casefold())) == 1
    clock[0] += timedelta(seconds=120)
    post(client, "/auth/register", values, 201)


def test_mail_parallel_spacing_and_ip_quota_across_service_instances(app, clock):
    address = "zoro@example.com"
    before = scalar(app, "SELECT COUNT(*) FROM api_mail_outbox WHERE recipient=:address", address=address)
    def request(i):
        service = Service(app.state.db, app.state.settings)
        try: service.request_mail(address, "RESET", "parallel-ip"); return 200
        except Problem as error: return error.status
    with ThreadPoolExecutor(8) as pool:
        result = list(pool.map(request, range(20)))
    assert result.count(200) == 15 and result.count(429) == 5
    assert scalar(app, "SELECT COUNT(*) FROM api_mail_outbox WHERE recipient=:address", address=address) == before + 1


def test_email_change_uses_common_ip_gate_without_revoking_pending_token(app, client, clock):
    login(client)
    for i in range(15): post(client, "/auth/password-email", {"email": f"missing{i}@example.com"})
    before = scalar(app, "SELECT COUNT(*) FROM email_verification WHERE user_id='luffy'")
    post(client, "/account/email-change", {"email": "new@example.com", "password": "JoinPal-demo-2026!"}, 429)
    assert scalar(app, "SELECT COUNT(*) FROM email_verification WHERE user_id='luffy'") == before
    values = registration()
    post(client, "/auth/register", values, 429)
    assert scalar(app, "SELECT COUNT(*) FROM user WHERE email=:address", address=values["email"]) == 0


def test_migration_preserves_rolling_state_and_existing_accounts(app, client):
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": "bad"}, 404)
    before = scalar(app, "SELECT COUNT(*) FROM user")
    app.state.db.migrate()
    app.state.db.migrate()
    assert scalar(app, "SELECT COUNT(*) FROM user") == before
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=digest("room:zoro")) == 1


def cleanup_fixture(app, key, at, attempt_at=None, blocked=None):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO api_rolling_gate (gate_key, cleanup_after, blocked_until) VALUES (:key,:at,:blocked)"),
                     {"key": key, "at": at, "blocked": blocked})
        if attempt_at:
            conn.execute(text("INSERT INTO api_rolling_attempt (gate_key, occurred_at) VALUES (:key,:at)"), {"key": key, "at": attempt_at})


def test_cleanup_is_bounded_and_preserves_live_hour_and_block_boundaries(app, clock):
    at = clock[0]
    for i in range(12):
        cleanup_fixture(app, digest(f"old:{i}"), at - timedelta(seconds=1), at - timedelta(hours=1))
    app.state.service.cleanup_gates(batch=4)
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate") == 8
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt") == 8
    app.state.service.cleanup_gates()
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate") == 0
    live, blocked = digest("live-hour"), digest("live-lock")
    cleanup_fixture(app, live, at, at - timedelta(seconds=3599))
    cleanup_fixture(app, blocked, at, blocked=at + timedelta(seconds=300))
    app.state.service.cleanup_gates()
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate") == 2
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=live) == 1
    clock[0] = at + timedelta(seconds=1)
    app.state.service.cleanup_gates()
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate WHERE gate_key=:key", key=live) == 0
    clock[0] = at + timedelta(seconds=299)
    app.state.service.cleanup_gates()
    assert scalar(app, "SELECT blocked_until FROM api_rolling_gate WHERE gate_key=:key", key=blocked) == at + timedelta(seconds=300)
    clock[0] = at + timedelta(seconds=300)
    app.state.service.cleanup_gates()
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate") == 0


def test_cleanup_skips_locked_gate_and_cannot_reset_concurrent_live_window(app, clock):
    key, at = digest("mail:VERIFY:concurrent@example.com"), clock[0]
    cleanup_fixture(app, key, at, at - timedelta(seconds=120))
    with app.state.db.engine.begin() as conn:
        conn.execute(text("SELECT gate_key FROM api_rolling_gate WHERE gate_key=:key FOR UPDATE"), {"key": key}).one()
        with ThreadPoolExecutor(1) as pool:
            pool.submit(app.state.service.cleanup_gates).result(timeout=5)
        assert conn.scalar(text("SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key"), {"key": key}) == 1
    def request():
        with app.state.db.engine.begin() as conn:
            return app.state.service.mail_address(conn, "CONCURRENT@example.com", "VERIFY")
    with ThreadPoolExecutor(2) as pool:
        cleanup = pool.submit(app.state.service.cleanup_gates)
        accepted = pool.submit(request)
        cleanup.result(timeout=5)
        assert accepted.result(timeout=5)
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=key) == 2
    assert scalar(app, "SELECT cleanup_after FROM api_rolling_gate WHERE gate_key=:key", key=key) > at


def test_cleanup_limits_attempt_deletion_per_gate(app, clock):
    key, at = digest("historic-batch"), clock[0]
    cleanup_fixture(app, key, at)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO api_rolling_attempt (gate_key, occurred_at) VALUES (:key,:at)"),
                     [{"key": key, "at": at - timedelta(hours=1)} for _ in range(40)])
    app.state.service.cleanup_gates()
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=key) == 8
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate WHERE gate_key=:key", key=key) == 1
    app.state.service.cleanup_gates()
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate WHERE gate_key=:key", key=key) == 0


def test_never_reused_unknown_mail_identity_is_reclaimed_by_later_request(app, clock):
    app.state.service.request_mail("never-reused@example.com", "VERIFY", "old-source")
    keys = [digest("mail:VERIFY:never-reused@example.com"), digest("mail-ip:old-source")]
    assert all(scalar(app, "SELECT COUNT(*) FROM api_rolling_gate WHERE gate_key=:key", key=key) == 1 for key in keys)
    clock[0] += timedelta(hours=1)
    app.state.service.request_mail("another-unknown@example.com", "VERIFY", "new-source")
    for key in keys:
        assert scalar(app, "SELECT COUNT(*) FROM api_rolling_gate WHERE gate_key=:key", key=key) == 0
        assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=key) == 0


def test_cleanup_migration_upgrades_legacy_runtime_table_without_losing_state(app, clock):
    key, at = digest("legacy-lock"), clock[0]
    cleanup_fixture(app, key, at, at, blocked=at + timedelta(seconds=300))
    # Simulate the previous table shape only in this disposable test database.
    assert app.state.db.engine.url.database.startswith("joinpal_test_")
    with app.state.db.engine.begin() as conn:
        conn.execute(text("ALTER TABLE api_rolling_gate DROP INDEX idx_rolling_gate_cleanup, DROP COLUMN cleanup_after"))
    app.state.db.migrate()
    app.state.db.migrate()
    assert scalar(app, "SELECT COUNT(*) FROM api_rolling_attempt WHERE gate_key=:key", key=key) == 1
    assert scalar(app, "SELECT blocked_until FROM api_rolling_gate WHERE gate_key=:key", key=key) == at + timedelta(seconds=300)
    assert scalar(app, "SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='api_rolling_gate' AND index_name='idx_rolling_gate_cleanup'") == 1


def test_focused_notifications_own_only_and_ended_registration_access(app, client):
    login(client, "zoro")
    with app.state.db.engine.begin() as conn:
        conn.execute(text("DELETE FROM notification WHERE user_id IN ('zoro', 'nami')"))
        app.state.service.notify(conn, "zoro", "lighthouse", "自己的邀請", "本人通知內容", "invitation:focus-invite")
        app.state.service.notify(conn, "nami", "lighthouse", "別人的邀請", "不可讀取的內容", "invitation:foreign-invite")
        own_id = conn.scalar(text("SELECT notification_id FROM notification WHERE user_id='zoro'"))
        app.state.service.notify(conn, "zoro", "lighthouse", "已讀訊息", "已處理內容", "focus-read")
        conn.execute(text("UPDATE notification SET read_at=:at WHERE source_event_key='focus-read'"), {"at": now()})
        read_id = conn.scalar(text("SELECT notification_id FROM notification WHERE source_event_key='focus-read'"))
    focused = client.get("/api/notifications").json()
    assert set(focused) == {"userId", "notifications"} and focused["userId"] == "zoro"
    notes = {n["id"]: n for n in focused["notifications"]}
    assert set(notes) == {own_id, read_id}
    assert {key: notes[own_id][key] for key in ("userId", "eventId", "title", "body", "invitationId", "readAt")} == {
        "userId": "zoro", "eventId": "lighthouse", "title": "自己的邀請", "body": "本人通知內容", "invitationId": "focus-invite", "readAt": None}
    assert notes[read_id]["title"] == "已讀訊息" and notes[read_id]["body"] == "已處理內容"
    assert notes[read_id]["invitationId"] is None and notes[read_id]["readAt"] is not None
    assert notes[own_id]["createdAt"] is not None
    post(client, f"/notifications/{own_id}/read")
    reloaded = {n["id"]: n for n in client.get("/api/notifications").json()["notifications"]}
    assert set(reloaded) == {own_id, read_id} and reloaded[own_id]["readAt"] is not None
    assert reloaded[own_id]["readAt"] == millis(scalar(app, "SELECT read_at FROM notification WHERE notification_id=:id", id=own_id))
    snapshot = client.get("/api/state").json()
    assert any(e["id"] == "lighthouse" and e["status"] == "ENDED" for e in snapshot["events"])
    assert any(r["eventId"] == "lighthouse" for r in snapshot["registrations"])
    client.cookies.clear()
    assert client.get("/api/notifications").status_code == 401
