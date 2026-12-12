"""AT-02: a registration cancelled by a revoked invitation stays in the member's own history (FR-038),
while the event itself stays out of reach (FR-029, FR-030)."""
from datetime import timedelta
import json
import uuid

from sqlalchemy import text

from test_api import (app, client, fresh_rate_limits, login, post, create_invite_event, invite_and_accept, private_form,
                      ROOM_CODES)
from test_registrations import clock, travel, start_of, cancel, request_of, registration_row, REASON

REVOKED_FIELDS = {"id", "eventId", "userId", "status", "appliedAt", "closedAt", "closedResult"}


def state(client):
    return client.get("/api/state").json()


def mine(client, event_id):
    data = state(client)
    return [r for r in data["registrations"] if r["eventId"] == event_id], data


def secret_event(client, **changes):
    """An invitation-only event whose location and description appear nowhere else, so a leak can be spotted."""
    tag = uuid.uuid4().hex[:8]
    secrets = {"location": f"受邀者限定集合處-{tag}", "description": f"只有受邀者能看的介紹-{tag}"}
    return create_invite_event(client, **secrets, **changes), secrets


def assert_registration_only(data, rows, event_id, secrets):
    """The event stays hidden and each history row carries only the registration's own fields."""
    assert event_id not in {e["id"] for e in data["events"]}
    dumped = json.dumps(data, ensure_ascii=False)
    assert all(secret not in dumped for secret in secrets.values())
    assert not [r for r in data["registrations"] if r["eventId"] == event_id and r["userId"] != "zoro"]
    for row in rows:
        assert {k for k, v in row.items() if v not in (None, "")} <= REVOKED_FIELDS


def register_then_revoke(client):
    event_id, secrets = secret_event(client)
    invitation = invite_and_accept(client, event_id)  # signed in as zoro afterwards
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    before = next(r for r in state(client)["registrations"] if r["id"] == registration_id)
    assert before["status"] == "APPROVED"
    login(client)
    post(client, f"/invitations/{invitation}/revoke")
    login(client, "zoro")
    return event_id, invitation, before, secrets


def test_revoked_registration_stays_in_the_members_history(client):
    event_id, _, before, secrets = register_then_revoke(client)
    rows, data = mine(client, event_id)
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == before["id"] and row["eventId"] == event_id and row["userId"] == "zoro"
    assert row["status"] == "CANCELLED" and row["closedResult"] == "INVITATION_REVOKED"
    assert row["appliedAt"] == before["appliedAt"] and row["closedAt"] >= row["appliedAt"]
    # Exactly the registration's own fields carry values; the event, its details and other members stay hidden.
    assert {k for k, v in row.items() if v not in (None, "")} == REVOKED_FIELDS
    assert_registration_only(data, rows, event_id, secrets)


def test_after_revoke_the_event_and_a_new_registration_are_refused(client):
    event_id, invitation, _, _ = register_then_revoke(client)
    post(client, f"/events/{event_id}/registrations", expected=404)
    post(client, f"/invitations/{invitation}/accept", expected=409)
    assert client.get(f"/api/events/{event_id}/announcements").status_code == 404
    # The refused attempts add nothing to the history.
    assert len(mine(client, event_id)[0]) == 1


def test_the_host_still_sees_the_full_registration(client):
    event_id, _, before, _ = register_then_revoke(client)
    login(client)
    row = next(r for r in state(client)["registrations"] if r["id"] == before["id"])
    assert (row["status"], row["closedResult"]) == ("CANCELLED", "INVITATION_REVOKED")


def test_declining_or_a_revoke_before_registering_adds_no_history(client):
    declined_event, _ = secret_event(client)
    declined = post(client, f"/events/{declined_event}/invitations", {"userId": "zoro"}, 201)["id"]
    accepted_event, _ = secret_event(client)
    accepted = invite_and_accept(client, accepted_event)
    post(client, f"/invitations/{declined}/decline")
    login(client)
    post(client, f"/invitations/{accepted}/revoke")
    login(client, "zoro")
    assert mine(client, declined_event)[0] == [] and mine(client, accepted_event)[0] == []


def test_a_new_invitation_lists_the_old_row_once(client):
    event_id, _, before, _ = register_then_revoke(client)
    invite_and_accept(client, event_id)
    rows, data = mine(client, event_id)
    assert event_id in {e["id"] for e in data["events"]}
    assert [r["id"] for r in rows] == [before["id"]] and rows[0]["closedResult"] == "INVITATION_REVOKED"


def test_history_ends_when_the_event_is_taken_down(app, client):
    event_id, _, _, _ = register_then_revoke(client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status='TAKEN_DOWN' WHERE event_id=:id"), {"id": event_id})
    assert mine(client, event_id)[0] == []


def test_an_older_rejection_does_not_reopen_a_revoked_event(client):
    event_id, secrets = secret_event(client, approvalMode="MANUAL")
    invite_and_accept(client, event_id)
    rejected = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    login(client)
    post(client, f"/registrations/{rejected}/review", {"decision": "REJECTED", "reason": "這次名單已安排"})
    # FR-029: after a rejection, a new valid invitation lets the member apply again.
    invitation = invite_and_accept(client, event_id)
    current = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    login(client)
    post(client, f"/invitations/{invitation}/revoke")
    login(client, "zoro")
    rows, data = mine(client, event_id)
    assert_registration_only(data, rows, event_id, secrets)
    # Both records stay in the member's own history (FR-038), without reopening the event.
    assert {r["id"]: (r["status"], r["closedResult"]) for r in rows} == {
        rejected: ("REJECTED", None), current: ("CANCELLED", "INVITATION_REVOKED")}
    # Declining a later invitation does not reopen it either.
    login(client)
    again = post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)["id"]
    login(client, "zoro")
    post(client, f"/invitations/{again}/decline")
    assert_registration_only(*reversed(mine(client, event_id)), event_id, secrets)


def test_a_pending_cancellation_request_cannot_overwrite_the_revoke(app, client, clock):
    event_id, secrets = secret_event(client)
    invitation = invite_and_accept(client, event_id)
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    travel(client, clock, start_of(app, event_id) - timedelta(hours=40))
    assert cancel(client, registration_id, REASON)["result"] == "REQUESTED"
    request = request_of(client, registration_id)
    login(client)
    post(client, f"/invitations/{invitation}/revoke")
    # The open request ends with the registration, so approving it later changes nothing.
    post(client, f"/cancellation-requests/{request['id']}/review", {"decision": "APPROVED"}, 409)
    assert tuple(registration_row(app, registration_id)) == ("CANCELLED", "INVITATION_REVOKED")
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT status FROM cancellation_request WHERE request_id=:id"), {"id": request["id"]}) == "CLOSED"
    # Nor does the request's deadline passing.
    travel(client, clock, start_of(app, event_id) - timedelta(hours=26))
    assert tuple(registration_row(app, registration_id)) == ("CANCELLED", "INVITATION_REVOKED")
    rows, data = mine(client, event_id)
    assert_registration_only(data, rows, event_id, secrets)
    assert [(r["id"], r["closedResult"]) for r in rows] == [(registration_id, "INVITATION_REVOKED")]


def test_a_draft_invitation_does_not_hide_a_private_room_after_a_code_change(client):
    """FR-075: a member registered in a Private Room keeps the event after the code changes, even if the event
    was an Invitation-only draft that invited them (those draft invitations are revoked on publishing)."""
    login(client)
    event_id = create_invite_event(client, publish=False)
    post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)
    values = private_form()
    assert client.put(f"/api/events/{event_id}", json={"values": values, "publish": True}).status_code == 200
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": values["roomCode"]})
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    login(client)
    post(client, f"/events/{event_id}/room-code", {"code": next(ROOM_CODES)})
    login(client, "zoro")
    rows, data = mine(client, event_id)
    assert event_id in {e["id"] for e in data["events"]}
    assert [(r["id"], r["status"]) for r in rows] == [(registration_id, "APPROVED")]


def test_a_revoke_first_settles_a_request_whose_deadline_passed(app, client, clock, monkeypatch):
    """FR-070: a request past its deadline is approved automatically, even when the background sweep has not
    reached it before the invitation is revoked."""
    event_id, secrets = secret_event(client)
    invitation = invite_and_accept(client, event_id)
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    travel(client, clock, start_of(app, event_id) - timedelta(hours=40))
    assert cancel(client, registration_id, REASON)["result"] == "REQUESTED"
    request = request_of(client, registration_id)
    # The sweep has not run yet when the deadline passes and the host revokes.
    monkeypatch.setattr(app.state.service, "sweep", lambda conn=None: 0)
    travel(client, clock, start_of(app, event_id) - timedelta(hours=26), who="luffy")
    post(client, f"/invitations/{invitation}/revoke")
    assert registration_row(app, registration_id)[1] == "CANCEL_AUTO_APPROVED"
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT status FROM cancellation_request WHERE request_id=:id"), {"id": request["id"]}) == "AUTO_APPROVED"
    login(client, "zoro")
    rows, data = mine(client, event_id)
    assert_registration_only(data, rows, event_id, secrets)
    assert [(r["id"], r["closedResult"]) for r in rows] == [(registration_id, "CANCEL_AUTO_APPROVED")]


def test_an_invitation_on_a_draft_without_a_start_time_can_be_revoked(app, client):
    """Drafts may leave the start time empty and still manage invitations; a revoke there has nothing to settle."""
    login(client)
    event_id = create_invite_event(client, publish=False, startAt="", endAt="")
    invitation = post(client, f"/events/{event_id}/invitations", {"userId": "zoro"}, 201)["id"]
    post(client, f"/invitations/{invitation}/revoke")
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT status FROM invitation WHERE invitation_id=:id"), {"id": invitation}) == "REVOKED"
