"""Participant cancellation (FR-039, FR-070) with a frozen Taiwan clock."""
from datetime import timedelta
import uuid
import pytest
from sqlalchemy import text
from app.domain import now
from test_api import app, client, fresh_rate_limits, post, login, create_event

MODULES = ("app.service", "app.gaps", "app.domain", "app.account", "app.polls", "app.hosting", "app.registrations")
REASON = "臨時要出差，無法參加"


@pytest.fixture
def clock(monkeypatch):
    current = [now()]
    for module in MODULES:
        monkeypatch.setattr(module + ".now", lambda: current[0])
    return current


def scalar(app, sql, **values):
    with app.state.db.engine.connect() as conn:
        return conn.scalar(text(sql), values)


def start_of(app, event_id):
    return scalar(app, "SELECT start_at FROM event WHERE event_id=:id", id=event_id)


def state(client):
    return client.get("/api/state").json()


def registered(client, event_id, who="zoro"):
    login(client, who)
    return post(client, f"/events/{event_id}/registrations", expected=201)["id"]


def cancel(client, registration_id, reason="", expected=200, confirmed=True):
    return post(client, f"/registrations/{registration_id}/cancel", {"confirmed": confirmed, "reason": reason}, expected)


def request_of(client, registration_id):
    return next((q for q in state(client)["cancellationRequests"] if q["registrationId"] == registration_id), None)


def travel(client, clock, when, who="zoro"):
    # Sessions last seven days, so moving the clock far ahead needs a fresh login.
    clock[0] = when
    login(client, who)


def registration_row(app, registration_id):
    with app.state.db.engine.connect() as conn:
        return conn.execute(text("SELECT status, closed_result FROM registration WHERE registration_id=:id"), {"id": registration_id}).one()


def add_cohost(app, event_id, who):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO event_organizer (organizer_id, event_id, user_id, assigned_by, assigned_at) "
                          "VALUES (:id, :event, :who, 'luffy', NOW())"), {"id": str(uuid.uuid4()), "event": event_id, "who": who})


def test_free_cancel_more_than_48_hours_before_and_reapply(app, client, clock):
    event_id = create_event(client)
    registration_id = registered(client, event_id)
    cancel(client, registration_id, confirmed=False, expected=422)
    login(client, "nami")
    cancel(client, registration_id, expected=404)
    login(client, "zoro")
    travel(client, clock, start_of(app, event_id) - timedelta(hours=48, seconds=1))
    assert cancel(client, registration_id) == {"result": "CANCELLED"}
    assert tuple(registration_row(app, registration_id)) == ("CANCELLED", "SELF_CANCELLED")
    cancel(client, registration_id, expected=409)
    # A cancelled registration may apply again with a new registration time while registration is open.
    again = post(client, f"/events/{event_id}/registrations", expected=201)
    assert again["id"] != registration_id and again["status"] == "APPROVED"
    login(client)
    assert any(n["title"] == "參與者已取消報名" for n in state(client)["notifications"] if n["eventId"] == event_id)


def test_within_48_hours_needs_a_request_that_hosts_review(app, client, clock):
    event_id = create_event(client)
    add_cohost(app, event_id, "sanji")
    registration_id = registered(client, event_id)
    travel(client, clock, start_of(app, event_id) - timedelta(hours=48))
    response = cancel(client, registration_id, expected=422)
    assert "reason" in client.post(f"/api/registrations/{registration_id}/cancel", json={"confirmed": True, "reason": " "}).json()["fields"]
    cancel(client, registration_id, "字" * 501, expected=422)
    assert cancel(client, registration_id, REASON)["result"] == "REQUESTED"
    request = request_of(client, registration_id)
    assert request["status"] == "PENDING" and request["reason"] == REASON
    assert request["deadlineAt"] - request["requestedAt"] == 12 * 3600 * 1000
    assert tuple(registration_row(app, registration_id)) == ("APPROVED", None)
    cancel(client, registration_id, REASON, expected=409)
    login(client, "nami")
    post(client, f"/cancellation-requests/{request['id']}/review", {"decision": "APPROVED"}, 404)
    login(client, "sanji")
    post(client, f"/cancellation-requests/{request['id']}/review", {"decision": "MAYBE"}, 422)
    assert post(client, f"/cancellation-requests/{request['id']}/review", {"decision": "APPROVED"})["status"] == "APPROVED"
    post(client, f"/cancellation-requests/{request['id']}/review", {"decision": "REJECTED", "note": "太晚了"}, 409)
    assert tuple(registration_row(app, registration_id)) == ("CANCELLED", "CANCEL_APPROVED")
    login(client, "zoro")
    assert request_of(client, registration_id)["status"] == "APPROVED"
    assert any(n["title"] == "取消申請已核准" for n in state(client)["notifications"])


def test_rejected_request_keeps_registration_and_cannot_be_repeated(app, client, clock):
    event_id = create_event(client)
    registration_id = registered(client, event_id)
    travel(client, clock, start_of(app, event_id) - timedelta(hours=30))
    cancel(client, registration_id, REASON)
    request_id = request_of(client, registration_id)["id"]
    login(client)
    post(client, f"/cancellation-requests/{request_id}/review", {"decision": "REJECTED", "note": ""}, 422)
    post(client, f"/cancellation-requests/{request_id}/review", {"decision": "REJECTED", "note": "名單已送出給場地"})
    assert tuple(registration_row(app, registration_id)) == ("APPROVED", None)
    login(client, "zoro")
    assert request_of(client, registration_id)["note"] == "名單已送出給場地"
    cancel(client, registration_id, REASON, expected=409)


def test_pending_request_is_approved_automatically_at_its_deadline(app, client, clock):
    event_id = create_event(client)
    registration_id = registered(client, event_id)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(hours=47))
    cancel(client, registration_id, REASON)
    travel(client, clock, start - timedelta(hours=35, seconds=1))
    assert request_of(client, registration_id)["status"] == "PENDING"
    travel(client, clock, start - timedelta(hours=35))
    request = request_of(client, registration_id)
    assert request["status"] == "AUTO_APPROVED"
    assert tuple(registration_row(app, registration_id)) == ("CANCELLED", "CANCEL_AUTO_APPROVED")
    login(client)
    post(client, f"/cancellation-requests/{request['id']}/review", {"decision": "APPROVED"}, 409)


def test_request_deadline_is_capped_at_event_day_midnight(app, client, clock):
    event_id = create_event(client)
    registration_id = registered(client, event_id)
    start = start_of(app, event_id)
    midnight = start.replace(hour=0, minute=0, second=0)
    travel(client, clock, midnight - timedelta(hours=4))
    cancel(client, registration_id, REASON)
    request = request_of(client, registration_id)
    assert request["deadlineAt"] - request["requestedAt"] == 4 * 3600 * 1000


def test_no_new_cancellation_on_event_day_or_after_check_in(app, client, clock):
    event_id = create_event(client, "MANUAL")
    approved = registered(client, event_id)
    login(client)
    post(client, f"/registrations/{approved}/review", {"decision": "APPROVED"})
    pending = registered(client, event_id, "nami")
    start = start_of(app, event_id)
    travel(client, clock, start.replace(hour=0, minute=0, second=0))
    login(client, "zoro")
    cancel(client, approved, REASON, expected=400)
    # PENDING and WAITLISTED do not hold a seat and may withdraw until check-in.
    travel(client, clock, start - timedelta(minutes=30), "nami")
    cancel(client, pending, expected=400)
    travel(client, clock, start - timedelta(minutes=31), "nami")
    assert cancel(client, pending)["result"] == "CANCELLED"


def test_waitlisted_registration_withdraws_freely_within_48_hours(app, client, clock):
    event_id = create_event(client, capacity=1)
    registered(client, event_id)
    waiting = registered(client, event_id, "nami")
    assert tuple(registration_row(app, waiting)) == ("WAITLISTED", None)
    travel(client, clock, start_of(app, event_id) - timedelta(hours=10), "nami")
    assert cancel(client, waiting)["result"] == "CANCELLED"


def test_cancelled_event_closes_pending_requests(app, client, clock):
    event_id = create_event(client)
    registration_id = registered(client, event_id)
    travel(client, clock, start_of(app, event_id) - timedelta(hours=40))
    cancel(client, registration_id, REASON)
    login(client)
    post(client, f"/events/{event_id}/cancel", {"reason": "場地不能用", "confirmed": True})
    assert scalar(app, "SELECT status FROM cancellation_request WHERE registration_id=:id", id=registration_id) == "CLOSED"
    login(client, "zoro")
    cancel(client, registration_id, REASON, expected=400)
