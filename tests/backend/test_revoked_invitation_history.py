"""AT-02: a registration cancelled by a revoked invitation stays in the member's own history (FR-038),
while the event itself stays out of reach (FR-029, FR-030)."""
import json

from sqlalchemy import text

from test_api import app, client, fresh_rate_limits, login, post, create_invite_event, invite_and_accept, invite_form

REVOKED_FIELDS = {"id", "eventId", "userId", "status", "appliedAt", "closedAt", "closedResult"}


def state(client):
    return client.get("/api/state").json()


def mine(client, event_id):
    data = state(client)
    return [r for r in data["registrations"] if r["eventId"] == event_id], data


def register_then_revoke(client):
    event_id = create_invite_event(client)
    invitation = invite_and_accept(client, event_id)  # signed in as zoro afterwards
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    before = next(r for r in state(client)["registrations"] if r["id"] == registration_id)
    assert before["status"] == "APPROVED"
    login(client)
    post(client, f"/invitations/{invitation}/revoke")
    login(client, "zoro")
    return event_id, invitation, before


def test_revoked_registration_stays_in_the_members_history(client):
    event_id, _, before = register_then_revoke(client)
    rows, data = mine(client, event_id)
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == before["id"] and row["eventId"] == event_id and row["userId"] == "zoro"
    assert row["status"] == "CANCELLED" and row["closedResult"] == "INVITATION_REVOKED"
    assert row["appliedAt"] == before["appliedAt"] and row["closedAt"] >= row["appliedAt"]
    # Only the registration's own fields carry values.
    assert {k for k, v in row.items() if v not in (None, "")} == REVOKED_FIELDS
    # The event itself stays hidden: no details, location, description or list of other members.
    assert event_id not in {e["id"] for e in data["events"]}
    form = invite_form()
    dumped = json.dumps(data, ensure_ascii=False)
    assert form["location"] not in dumped and form["description"] not in dumped
    assert {u["id"] for u in data["users"]} <= {"zoro"} | {e["ownerId"] for e in data["events"]}
    assert not [r for r in data["registrations"] if r["eventId"] == event_id and r["userId"] != "zoro"]


def test_after_revoke_the_event_and_a_new_registration_are_refused(client):
    event_id, invitation, _ = register_then_revoke(client)
    post(client, f"/events/{event_id}/registrations", expected=404)
    post(client, f"/invitations/{invitation}/accept", expected=409)
    assert client.get(f"/api/events/{event_id}/announcements").status_code == 404
    # The refused attempts add nothing to the history.
    assert len(mine(client, event_id)[0]) == 1


def test_the_host_still_sees_the_full_registration(client):
    event_id, _, before = register_then_revoke(client)
    login(client)
    row = next(r for r in state(client)["registrations"] if r["id"] == before["id"])
    assert (row["status"], row["closedResult"]) == ("CANCELLED", "INVITATION_REVOKED")


def test_declining_or_a_revoke_before_registering_adds_no_history(client):
    declined_event = create_invite_event(client)
    declined = post(client, f"/events/{declined_event}/invitations", {"userId": "zoro"}, 201)["id"]
    accepted_event = create_invite_event(client)
    accepted = invite_and_accept(client, accepted_event)
    post(client, f"/invitations/{declined}/decline")
    login(client)
    post(client, f"/invitations/{accepted}/revoke")
    login(client, "zoro")
    assert mine(client, declined_event)[0] == [] and mine(client, accepted_event)[0] == []


def test_a_new_invitation_lists_the_old_row_once(client):
    event_id, _, before = register_then_revoke(client)
    invite_and_accept(client, event_id)
    rows, data = mine(client, event_id)
    assert event_id in {e["id"] for e in data["events"]}
    assert [r["id"] for r in rows] == [before["id"]] and rows[0]["closedResult"] == "INVITATION_REVOKED"


def test_history_ends_when_the_event_is_taken_down(app, client):
    event_id, _, _ = register_then_revoke(client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status='TAKEN_DOWN' WHERE event_id=:id"), {"id": event_id})
    assert mine(client, event_id)[0] == []
