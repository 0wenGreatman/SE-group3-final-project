from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy import event as sql_event, select, text

from app.domain import now
from test_api import (app, client, fresh_rate_limits, login, post, create_event, form, create_invite_event,
                      create_private_event, invite_and_accept, ROOM_CODES, registration)
from test_cohost_audit import appoint, remove, rows


def favorites(client):
    return {row["id"] for row in client.get("/api/state").json()["events"] if row["isFavorite"]}


def test_favorite_personal_idempotent_and_visible_only(client, app):
    eid = create_event(client)
    path = f"/api/events/{eid}/favorite"
    draft = post(client, "/events", {"values": form(), "publish": False}, 201)["id"]
    assert client.put(f"/api/events/{draft}/favorite").status_code == 404
    login(client, "zoro")
    assert client.put(path, json={"userId": "nami"}).status_code == 422
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: client.put(path).status_code, range(2))) == [200, 200]
    assert eid in favorites(client)
    login(client, "nami")
    assert eid not in favorites(client)
    login(client, "zoro")
    assert eid in favorites(client)
    for _ in range(2):
        assert client.delete(path).status_code == 200
    assert eid not in favorites(client)
    assert client.put(path).status_code == 200
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status='TAKEN_DOWN' WHERE event_id=:id"), {"id": eid})
    assert eid not in favorites(client)
    assert client.put(path).status_code == 404
    client.cookies.clear()
    assert client.put(path).status_code == 401


@pytest.mark.parametrize("access", ["invitation", "room"])
def test_favorite_after_restricted_access_revocation(client, app, access):
    if access == "invitation":
        eid = create_invite_event(client)
        invitation = invite_and_accept(client, eid)
    else:
        eid, code = create_private_event(client)
        login(client, "zoro")
        post(client, "/rooms/verify", {"code": code})
    path = f"/api/events/{eid}/favorite"
    assert client.put(path).status_code == 200
    assert eid in favorites(client)
    login(client)
    if access == "invitation":
        post(client, f"/invitations/{invitation}/revoke")
    else:
        post(client, f"/events/{eid}/room-code", {"code": next(ROOM_CODES)})
    login(client, "zoro")
    assert eid not in {e["id"] for e in client.get("/api/state").json()["events"]}
    assert client.delete(path).status_code == 404
    assert rows(app, "SELECT event_id FROM favorite WHERE event_id=:id AND user_id='zoro'", id=eid)


def test_registration_history_keeps_event_visible_without_restoring_favorite(client, app):
    eid, code = create_private_event(client)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": code})
    path = f"/api/events/{eid}/favorite"
    assert client.put(path).status_code == 200
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    login(client)
    post(client, f"/events/{eid}/room-code", {"code": next(ROOM_CODES)})
    login(client, "zoro")
    assert eid in favorites(client)
    post(client, f"/registrations/{rid}/cancel", {"confirmed": True})
    row = next(r for r in client.get("/api/state").json()["events"] if r["id"] == eid)
    assert not row["canFavorite"] and not row["isFavorite"]
    assert client.put(path).status_code == 404


content = {"title": " 場地提醒 ", "body": " 河岸集合。\n請帶水。 "}


@pytest.mark.parametrize("ended", [False, True])
def test_announcement_audience_delivery_read_and_host_revocation(client, app, ended):
    eid = create_invite_event(client)
    base = f"/events/{eid}/announcements"
    appoint(client, eid, "sanji")
    post(client, f"/events/{eid}/invitations", {"userId": "nami"}, 201)
    other = create_event(client)
    with app.state.db.engine.begin() as conn:
        db = app.state.db
        users, regs = db.table("user"), db.table("registration")
        if ended:
            conn.execute(text("UPDATE event SET status='ENDED', registration_start_at=NOW()-INTERVAL 5 DAY,"
                              "registration_end_at=NOW()-INTERVAL 4 DAY, start_at=NOW()-INTERVAL 3 DAY,"
                              "end_at=NOW()-INTERVAL 2 DAY WHERE event_id=:id"), {"id": eid})
        for member in ("wait", "pending", "rejected", "cancelled", "outsider"):
            if conn.scalar(select(users.c.user_id).where(users.c.user_id == member)):
                continue
            conn.execute(users.insert().values(user_id=member, email=f"{member}@test.example", password_hash="unused",
                         real_name=member, display_name=member, gender="OTHER", birth_date="2000-01-01"))
        for member, status in [("zoro", "APPROVED"), ("wait", "WAITLISTED"), ("pending", "PENDING"),
                               ("rejected", "REJECTED"), ("cancelled", "CANCELLED"), ("outsider", "APPROVED")]:
            conn.execute(regs.insert().values(registration_id=str(uuid4()), event_id=other if member == "outsider" else eid,
                                              user_id=member, status=status, registered_at=now()))
    login(client, "sanji")
    preview = post(client, base + "/preview", content)
    assert preview["recipientCount"] == 3
    first_request = {**content, "confirmationId": preview["confirmationId"], "confirmed": True}
    # All three qualifying states receive once, exclusion cases and unrelated registrations receive none.
    first = post(client, base, first_request, 201)
    assert {r["user_id"] for r in rows(app, "SELECT user_id FROM notification WHERE announcement_id=:id", id=first["id"])} == {"zoro", "wait", "pending"}
    post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": False}, 400)
    post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": True, "recipientIds": ["nami"]}, 422)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE registration SET status='CANCELLED' WHERE event_id=:id AND user_id='wait'"), {"id": eid})
    assert post(client, base, first_request, 201) == first
    post(client, base, {**first_request, "body": "Different"}, 409)
    login(client)
    post(client, base, first_request, 409)
    post(client, f"/events/{other}/announcements", first_request, 409)
    login(client, "sanji")
    result = post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": True}, 201)
    assert result["recipientCount"] == 2
    notes = rows(app, "SELECT * FROM notification WHERE announcement_id=:id", id=result["id"])
    assert {r["user_id"] for r in notes} == {"zoro", "pending"}
    assert all(r["source_event_key"] == "announcement:" + result["id"] and r["created_at"] for r in notes)
    login(client, "zoro")
    notification_id = next(r["notification_id"] for r in notes if r["user_id"] == "zoro")
    note = next(r for r in client.get("/api/notifications").json()["notifications"] if r["id"] == notification_id)
    snapshot_note = next(r for r in client.get("/api/state").json()["notifications"] if r["id"] == notification_id)
    for projection in [note, snapshot_note]:
        assert projection["announcementId"] == result["id"]
        assert projection["title"] == content["title"].strip()
        assert projection["body"] == content["body"].strip()
    post(client, f"/notifications/{note['id']}/read")
    post(client, base + "/preview", content, 403)
    login(client)
    record = next(r for r in client.get("/api" + base).json()["records"] if r["id"] == result["id"])
    assert record["delivered"] == 2 and record["read"] == 1 and record["body"] == content["body"].strip()
    if ended:
        owner_preview = post(client, base + "/preview", content)
        assert post(client, base, {**content, "confirmationId": owner_preview["confirmationId"], "confirmed": True}, 201)["recipientCount"] == 2
    remove(client, eid, "sanji")
    login(client, "sanji")
    post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": True}, 404)
    assert client.get("/api" + base).status_code == 404


def test_announcement_atomic_failure_and_locked_audience(client, app):
    eid = create_event(client)
    login(client, "zoro")
    post(client, f"/events/{eid}/registrations", expected=201)
    login(client)
    base = f"/events/{eid}/announcements"
    engine = app.state.db.engine
    def fail(conn, cursor, statement, parameters, context, many):
        if statement.startswith("INSERT INTO notification"):
            raise RuntimeError("simulate delivery failure")
    sql_event.listen(engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError, match="simulate delivery failure"):
            post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": True}, 201)
    finally:
        sql_event.remove(engine, "before_cursor_execute", fail)
    assert not rows(app, "SELECT * FROM announcement WHERE event_id=:id", id=eid)
    assert not rows(app, "SELECT * FROM notification WHERE event_id=:id AND announcement_id IS NOT NULL", id=eid)
    attempted = Event()
    def on_event_lock(conn, cursor, statement, parameters, context, many):
        if "FROM event " in " ".join(statement.split()) and "FOR UPDATE" in statement:
            attempted.set()
    def send():
        return post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": True}, 201)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with engine.begin() as conn:
            app.state.service.event_locked(conn, eid)
            conn.execute(text("UPDATE registration SET status='CANCELLED' WHERE event_id=:id"), {"id": eid})
            sql_event.listen(engine, "before_cursor_execute", on_event_lock)
            try:
                future = pool.submit(send)
                assert attempted.wait(5)
                assert not future.done()
            finally:
                sql_event.remove(engine, "before_cursor_execute", on_event_lock)
        assert future.result()["recipientCount"] == 0


def test_send_retries_recipient_lock_while_cancellation_wins(client, app):
    eid = create_event(client)
    login(client, "zoro")
    post(client, f"/events/{eid}/registrations", expected=201)
    login(client)
    engine = app.state.db.engine
    locked = Event()
    def on_account_probe(conn, cursor, statement, params, context, many):
        if "SKIP LOCKED" in statement:
            locked.set()
    payload = {**content, "confirmed": True, "confirmationId": str(uuid4())}
    sql_event.listen(engine, "after_cursor_execute", on_account_probe)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            with engine.begin() as conn:
                conn.execute(text("SELECT user_id FROM user WHERE user_id='zoro' FOR UPDATE"))
                send = pool.submit(post, client, f"/events/{eid}/announcements", payload, 201)
                assert locked.wait(5)
                app.state.service.event_locked(conn, eid)
                conn.execute(text("UPDATE registration SET status='CANCELLED' WHERE event_id=:id"), {"id": eid})
            assert send.result()["recipientCount"] == 0
    finally:
        sql_event.remove(engine, "after_cursor_execute", on_account_probe)


@pytest.mark.parametrize(("title", "body"), [(" ", "x"), ("a\nb", "x"), ("😀" * 101, "x"), ("x", "x" * 2001)])
def test_announcement_rejects_invalid_fields(client, title, body):
    eid = create_event(client)
    post(client, f"/events/{eid}/announcements/preview", dict(title=title, body=body), 422)
    post(client, f"/events/{eid}/announcements/preview", dict(title="😀" * 100, body="好" * 2000))


def test_invalid_member_and_taken_down_event_cannot_send(client, app):
    eid = create_event(client)
    base = f"/events/{eid}/announcements"
    preview = post(client, base + "/preview", content)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status='TAKEN_DOWN' WHERE event_id=:id"), {"id": eid})
    post(client, base + "/preview", content, 409)
    post(client, base, {**content, "confirmationId": preview["confirmationId"], "confirmed": True}, 409)
    assert client.get("/api" + base).json()["records"] == []
    assert not rows(app, "SELECT * FROM notification WHERE announcement_id=:id", id=preview["confirmationId"])
    post(client, "/auth/register", registration(), 201)
    assert client.put(f"/api/events/{eid}/favorite").status_code == 403
    post(client, base + "/preview", content, 403)
    client.cookies.clear()
    post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": True}, 401)


@pytest.mark.parametrize("published", [False, True])
def test_draft_rejects_announcement_even_with_publication_timestamp(app, client, published):
    eid = create_event(client)
    appoint(client, eid, "sanji")
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status='DRAFT', published_at=:at WHERE event_id=:id"),
                     {"id": eid, "at": now() if published else None})
    base = f"/events/{eid}/announcements"
    for who in ("luffy", "sanji"):
        login(client, who)
        row = next(e for e in client.get("/api/state").json()["events"] if e["id"] == eid)
        assert row["canAnnounce"] is False
        post(client, base + "/preview", content, 409)
        post(client, base, {**content, "confirmationId": str(uuid4()), "confirmed": True}, 409)
        assert client.get("/api" + base).json()["records"] == []


def test_real_cancellation_after_preview_preserves_exactly_the_system_notices(app, client):
    eid = create_event(client)
    appoint(client, eid, "sanji")
    login(client, "zoro")
    post(client, f"/events/{eid}/registrations", expected=201)
    base = f"/events/{eid}/announcements"
    login(client, "sanji")
    first_content = {"title": "行前集合", "body": "上午九點集合。\n請攜帶飲水。"}
    first_preview = post(client, base + "/preview", first_content)
    first = post(client, base, {**first_content, "confirmationId": first_preview["confirmationId"], "confirmed": True}, 201)
    assert first["recipientCount"] == 1
    preview = post(client, base + "/preview", content)
    login(client)
    post(client, f"/events/{eid}/cancel", {"reason": "天候不佳", "confirmed": True})
    for who in ("luffy", "sanji"):
        login(client, who)
        post(client, base + "/preview", content, 409)
        post(client, base, {**content, "confirmationId": preview["confirmationId"], "confirmed": True}, 409)
        records = client.get("/api" + base).json()["records"]
        assert len(records) == 1
        record = records[0]
        assert (record["id"], record["title"], record["body"], record["delivered"]) == (
            first["id"], first_content["title"], first_content["body"], 1)
    notes = rows(app, "SELECT user_id,announcement_id,source_event_key FROM notification WHERE event_id=:id", id=eid)
    assert [(n["user_id"], n["announcement_id"]) for n in notes if n["announcement_id"]] == [("zoro", first["id"])]
    assert not rows(app, "SELECT announcement_id FROM announcement WHERE announcement_id=:id", id=preview["confirmationId"])
    assert sorted(n["user_id"] for n in notes if n["source_event_key"] == f"event-cancelled:{eid}") == ["sanji", "zoro"]
