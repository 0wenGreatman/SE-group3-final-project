"""Host event lifecycle: delete draft (FR-019), cancel event (FR-018), close registration early (FR-069)."""
from concurrent.futures import ThreadPoolExecutor
import uuid
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.cli import demo_time
from app.domain import now
from test_api import (app, client, fresh_rate_limits, post, login, form, create_event, create_private_event,
                      create_invite_event, invite_and_accept, HEADERS)
from test_governance import accepted_transfer, admin, reopen, VALUES as GOVERNANCE

REASON = "場地臨時無法使用，很抱歉"


def state(client):
    return client.get("/api/state").json()


def event_of(client, event_id):
    return next((e for e in state(client)["events"] if e["id"] == event_id), None)


def add_cohost(app, event_id, who):
    orgs = app.state.db.table("event_organizer")
    with app.state.db.engine.begin() as conn:
        conn.execute(orgs.insert().values(organizer_id=str(uuid.uuid4()), event_id=event_id, user_id=who, assigned_by="luffy", assigned_at=now()))


def scalar(app, sql, **values):
    with app.state.db.engine.connect() as conn:
        return conn.scalar(text(sql), values)


def apply(client, event_id, who):
    login(client, who)
    return post(client, f"/events/{event_id}/registrations", expected=201)["id"]


def cancel(client, event_id, expected=200, reason=REASON, confirmed=True):
    return post(client, f"/events/{event_id}/cancel", {"reason": reason, "confirmed": confirmed}, expected)


def notes(client, event_id, title):
    return [n for n in state(client)["notifications"] if n["eventId"] == event_id and n["title"] == title]


# ---------- FR-019 delete draft ----------

def test_creator_deletes_draft_and_it_disappears(app, client):
    login(client)
    draft = post(client, "/events", {"values": form(), "publish": False}, 201)["id"]
    add_cohost(app, draft, "zoro")
    post(client, f"/events/{draft}/delete-draft", {"confirmed": False}, 422)
    login(client, "zoro")
    post(client, f"/events/{draft}/delete-draft", {"confirmed": True}, 403)
    login(client, "nami")
    post(client, f"/events/{draft}/delete-draft", {"confirmed": True}, 404)
    login(client)
    post(client, f"/events/{draft}/delete-draft", {"confirmed": True})
    assert event_of(client, draft) is None
    # Soft delete: the row and an audit entry stay for traceability.
    assert scalar(app, "SELECT deleted_at IS NOT NULL FROM event WHERE event_id=:id", id=draft) == 1
    assert scalar(app, "SELECT action FROM audit_log WHERE target_id=:id", id=draft) == "DELETE_DRAFT"
    post(client, f"/events/{draft}/delete-draft", {"confirmed": True}, 404)
    assert client.put(f"/api/events/{draft}", json={"values": form(), "publish": False}).status_code == 404


def test_published_event_and_successor_cannot_delete_draft(app, client):
    published = create_event(client)
    post(client, f"/events/{published}/delete-draft", {"confirmed": True}, 400)
    draft = post(client, "/events", {"values": form(), "publish": False}, 201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id='nami' WHERE event_id=:id"), {"id": draft})
    login(client, "nami")
    post(client, f"/events/{draft}/delete-draft", {"confirmed": True}, 403)


def test_restored_creator_deletes_draft_handed_to_successor(app, client):
    # Admin suspends the creator, hands the draft to co-host zoro, then restores the creator.
    login(client)
    draft = post(client, "/events", {"values": form(), "publish": False}, 201)["id"]
    add_cohost(app, draft, "zoro")
    add_cohost(app, draft, "sanji")
    admin(app, client)
    post(client, "/admin/members/luffy/prepare-suspension", GOVERNANCE)
    post(client, "/admin/members/luffy/suspend", GOVERNANCE)
    accepted_transfer(app, client, draft)
    reopen(client, draft)
    for title in ("主辦權已移轉", "活動已重新開啟"):
        assert scalar(app, """
            SELECT COUNT(*) FROM notification WHERE event_id=:id AND user_id='sanji' AND title=:title
        """, id=draft, title=title) == 1
    post(client, "/admin/members/luffy/restore", GOVERNANCE)
    assert scalar(app, "SELECT owner_id FROM event WHERE event_id=:id", id=draft) == "zoro"
    # The creator still sees the draft, but gets none of the team's data such as the room code.
    login(client)
    listed = event_of(client, draft)
    assert listed["createdBy"] == "luffy" and listed["ownerId"] == "zoro" and listed["roomCode"] == ""
    assert client.put(f"/api/events/{draft}", json={"values": form(), "publish": False}).status_code == 403
    for who, expected in (("zoro", 403), ("sanji", 403), ("nami", 404)):
        login(client, who)
        post(client, f"/events/{draft}/delete-draft", {"confirmed": True}, expected)
    login(client, "nami")
    assert event_of(client, draft) is None
    login(client)
    post(client, f"/events/{draft}/delete-draft", {"confirmed": True})
    assert event_of(client, draft) is None
    assert scalar(app, "SELECT actor_id FROM audit_log WHERE target_id=:id AND action='DELETE_DRAFT'", id=draft) == "luffy"
    login(client, "zoro")
    assert event_of(client, draft) is None


# ---------- FR-018 cancel event ----------

def test_owner_cancels_event_closes_registrations_and_notifies(app, client):
    event_id = create_event(client, "MANUAL", capacity=1)
    add_cohost(app, event_id, "sanji")
    pending = apply(client, event_id, "zoro")
    login(client)
    post(client, f"/registrations/{pending}/review", {"decision": "APPROVED"})
    waiting = apply(client, event_id, "nami")
    login(client)
    post(client, f"/registrations/{waiting}/review", {"decision": "APPROVED"})
    assert scalar(app, "SELECT status FROM registration WHERE registration_id=:id", id=waiting) == "WAITLISTED"
    for reason in ("", " ", "字" * 501):
        cancel(client, event_id, 422, reason)
    cancel(client, event_id, 422, confirmed=False)
    login(client, "sanji")
    cancel(client, event_id, 403)
    login(client, "zoro")
    cancel(client, event_id, 404)
    login(client)
    cancel(client, event_id)
    event = event_of(client, event_id)
    assert event["status"] == "CANCELLED" and event["cancelReason"] == REASON and event["cancelledAt"]
    assert event["approvedCount"] == 0
    rows = [r for r in state(client)["registrations"] if r["eventId"] == event_id]
    assert {(r["status"], r["closedResult"]) for r in rows} == {("CANCELLED", "EVENT_CANCELLED")} and len(rows) == 2
    # Registrants and co-hosts are told why; the Owner who cancelled is not.
    for who in ("zoro", "nami", "sanji"):
        login(client, who)
        [note] = notes(client, event_id, "活動已取消")
        assert REASON in note["body"]
    login(client)
    assert notes(client, event_id, "活動已取消") == []
    assert scalar(app, "SELECT summary FROM audit_log WHERE target_id=:id AND action='CANCEL_EVENT'", id=event_id) == REASON


def test_cancelled_event_is_frozen_but_can_be_repeated(app, client):
    event_id = create_event(client)
    registration_id = apply(client, event_id, "zoro")
    login(client)
    cancel(client, event_id)
    cancel(client, event_id, 409)
    post(client, f"/events/{event_id}/close-registration", {"confirmed": True}, 400)
    assert client.put(f"/api/events/{event_id}", json={"values": form(), "publish": False}).status_code == 400
    assert post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    login(client, "nami")
    post(client, f"/events/{event_id}/registrations", expected=400)
    # The registrant keeps the cancelled event and the closed registration in view.
    login(client, "zoro")
    assert event_of(client, event_id)["status"] == "CANCELLED"
    assert next(r for r in state(client)["registrations"] if r["id"] == registration_id)["closedAt"]
    post(client, f"/events/{event_id}/registrations", expected=400)


def test_private_and_invitation_participants_still_see_cancelled_event(app, client):
    private_id, _ = create_private_event(client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO registration (registration_id, event_id, user_id, status, registered_at) "
                          "VALUES (:id, :event, 'zoro', 'APPROVED', NOW())"), {"id": str(uuid.uuid4()), "event": private_id})
    invite_id = create_invite_event(client)
    invite_and_accept(client, invite_id, "zoro")
    post(client, f"/events/{invite_id}/registrations", expected=201)
    login(client)
    pending_invite = post(client, f"/events/{invite_id}/invitations", {"userId": "nami"}, 201)["id"]
    cancel(client, private_id)
    cancel(client, invite_id)
    login(client, "zoro")
    assert {private_id, invite_id} <= {e["id"] for e in state(client)["events"]}
    login(client, "nami")
    assert event_of(client, invite_id)["status"] == "CANCELLED"
    assert notes(client, invite_id, "活動已取消")
    post(client, f"/invitations/{pending_invite}/accept", expected=400)
    login(client, "sanji")
    assert event_of(client, private_id) is None and event_of(client, invite_id) is None


def test_cancel_time_limits_and_successor_owner(app, client):
    login(client)
    draft = post(client, "/events", {"values": form(), "publish": False}, 201)["id"]
    cancel(client, draft, 400)
    for phase in ("checkin", "ended"):
        event_id = create_event(client)
        demo_time(app.state.db, app.state.settings, event_id, phase)
        cancel(client, event_id, 400)
    closed = create_event(client)
    post(client, f"/events/{closed}/close-registration", {"confirmed": True})
    cancel(client, closed)
    taken = create_event(client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status='TAKEN_DOWN' WHERE event_id=:id"), {"id": taken})
    cancel(client, taken, 400)
    successor = create_event(client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id='nami' WHERE event_id=:id"), {"id": successor})
    login(client)
    cancel(client, successor, 404)
    login(client, "nami")
    cancel(client, successor)


def test_concurrent_cancel_and_apply_leave_no_active_registration(app, client):
    for _ in range(3):
        event_id = create_event(client, capacity=5)
        owner_cookie = client.cookies.get("joinpal_session")

        def act(who):
            with TestClient(app, headers=HEADERS) as other:
                if who == "luffy":
                    other.cookies.set("joinpal_session", owner_cookie, path="/api")
                    return other.post(f"/api/events/{event_id}/cancel", json={"reason": REASON, "confirmed": True}).status_code
                login(other, who)
                return other.post(f"/api/events/{event_id}/registrations", json={}).status_code

        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(act, ["luffy", "zoro", "nami"]))
        assert results[0] == 200 and all(code in (201, 400) for code in results[1:])
        assert scalar(app, "SELECT COUNT(*) FROM registration WHERE event_id=:id AND status IN ('PENDING','WAITLISTED','APPROVED')", id=event_id) == 0


# ---------- FR-069 close registration early ----------

def test_owner_closes_registration_early_once(app, client):
    event_id = create_event(client)
    add_cohost(app, event_id, "sanji")
    registration_id = apply(client, event_id, "zoro")
    original_end = scalar(app, "SELECT registration_end_at FROM event WHERE event_id=:id", id=event_id)
    login(client, "sanji")
    post(client, f"/events/{event_id}/close-registration", {"confirmed": True}, 403)
    login(client)
    post(client, f"/events/{event_id}/close-registration", {"confirmed": False}, 422)
    post(client, f"/events/{event_id}/close-registration", {"confirmed": True})
    event = event_of(client, event_id)
    assert event["status"] == "CLOSED" and event["registrationClosedEarlyAt"]
    assert scalar(app, "SELECT registration_end_at FROM event WHERE event_id=:id", id=event_id) == original_end
    assert scalar(app, "SELECT actor_id FROM audit_log WHERE target_id=:id AND action='CLOSE_REGISTRATION_EARLY'", id=event_id) == "luffy"
    post(client, f"/events/{event_id}/close-registration", {"confirmed": True}, 400)
    # Existing registrations are untouched; new applications are refused.
    login(client, "nami")
    post(client, f"/events/{event_id}/registrations", expected=400)
    login(client, "zoro")
    assert next(r for r in state(client)["registrations"] if r["id"] == registration_id)["status"] == "APPROVED"


def test_close_early_needs_open_registration_and_original_owner(app, client):
    login(client)
    scheduled = post(client, "/events", {"values": {**form(), "regStartAt": form()["startAt"][:10] + "T00:00"}, "publish": True}, 201)["id"]
    assert event_of(client, scheduled)["status"] == "SCHEDULED"
    post(client, f"/events/{scheduled}/close-registration", {"confirmed": True}, 400)
    successor = create_event(client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id='nami' WHERE event_id=:id"), {"id": successor})
    login(client, "nami")
    post(client, f"/events/{successor}/close-registration", {"confirmed": True}, 403)


# ---------- FR-024 / FR-025 re-run ----------

def test_rerun_of_a_cancelled_invitation_event_invites_everyone_again(app, client):
    event_id = create_invite_event(client)
    invite_and_accept(client, event_id, "zoro")
    login(client)
    declined = post(client, f"/events/{event_id}/invitations", {"userId": "nami"}, 201)["id"]
    login(client, "nami")
    post(client, f"/invitations/{declined}/decline")
    login(client)
    cancel(client, event_id)
    new_id = post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    with app.state.db.engine.connect() as conn:
        rows = conn.execute(text("SELECT invitee_id, status FROM invitation WHERE event_id=:id ORDER BY invitee_id"), {"id": new_id}).all()
        assert [tuple(r) for r in rows] == [("nami", "ISSUED"), ("zoro", "ISSUED")]
        assert conn.scalar(text("SELECT source_event_id FROM event WHERE event_id=:id"), {"id": new_id}) == event_id
    # Invitees hear about the new event only once it is published, and must answer again.
    response = client.put(f"/api/events/{new_id}", json={"values": {**form(), "visibility": "INVITATION_ONLY", "capacity": ""}, "publish": True})
    assert response.status_code == 200, response.text
    for who in ("zoro", "nami"):
        login(client, who)
        assert any(n["title"] == "活動邀請" for n in state(client)["notifications"] if n["eventId"] == new_id)
        invitation = next(i for i in state(client)["invitations"] if i["eventId"] == new_id)
        assert invitation["status"] == "ISSUED" and not invitation["usable"]
        post(client, f"/events/{new_id}/registrations", expected=403)
        post(client, f"/invitations/{invitation['id']}/accept")
        post(client, f"/events/{new_id}/registrations", expected=201)


def test_rerun_works_for_ended_events_and_successor_owner_leads_the_team(app, client):
    event_id = create_event(client)
    add_cohost(app, event_id, "zoro")
    add_cohost(app, event_id, "nami")
    demo_time(app.state.db, app.state.settings, event_id, "ended")
    # nami takes over as Owner; the former Owner is not copied into the new team.
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET owner_id='nami' WHERE event_id=:id"), {"id": event_id})
        conn.execute(text("UPDATE event_organizer SET removed_at=NOW() WHERE event_id=:id AND user_id='nami'"), {"id": event_id})
    login(client, "zoro")
    post(client, f"/events/{event_id}/repeat", expected=403)
    login(client, "nami")
    new_id = post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT owner_id FROM event WHERE event_id=:id"), {"id": new_id}) == "nami"
        team = conn.scalars(text("SELECT user_id FROM event_organizer WHERE event_id=:id"), {"id": new_id}).all()
    assert team == ["zoro"]


def test_rerun_skips_suspended_or_unverified_accounts(app, client):
    event_id = create_invite_event(client)
    add_cohost(app, event_id, "sanji")
    for who in ("zoro", "nami"):
        login(client)
        post(client, f"/events/{event_id}/invitations", {"userId": who}, 201)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET account_status='SUSPENDED' WHERE user_id='zoro'"))
        conn.execute(text("UPDATE user SET email_verified_at=NULL WHERE user_id='sanji'"))
    try:
        login(client)
        new_id = post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    finally:
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE user SET account_status='ACTIVE', email_verified_at=NOW() WHERE user_id IN ('zoro','sanji')"))
    with app.state.db.engine.connect() as conn:
        assert conn.scalars(text("SELECT invitee_id FROM invitation WHERE event_id=:id"), {"id": new_id}).all() == ["nami"]
        assert conn.scalars(text("SELECT user_id FROM event_organizer WHERE event_id=:id"), {"id": new_id}).all() == []


def test_rerun_private_event_needs_a_new_code_and_old_code_keeps_the_original(app, client):
    from test_api import private_form, ROOM_CODES
    event_id, old = create_private_event(client)
    new_id = post(client, f"/events/{event_id}/repeat", expected=201)["id"]
    values = private_form("", title="再辦一次的私人活動")
    assert client.put(f"/api/events/{new_id}", json={"values": values, "publish": True}).status_code == 422
    assert client.put(f"/api/events/{new_id}", json={"values": {**values, "roomCode": old}, "publish": True}).status_code == 409
    new_code = next(ROOM_CODES)
    response = client.put(f"/api/events/{new_id}", json={"values": {**values, "roomCode": new_code}, "publish": True})
    assert response.status_code == 200, response.text
    login(client, "zoro")
    assert post(client, "/rooms/verify", {"code": old}) == {"eventId": event_id}
    assert post(client, "/rooms/verify", {"code": new_code}) == {"eventId": new_id}
