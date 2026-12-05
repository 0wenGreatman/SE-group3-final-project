"""Participant cancellation (FR-039, FR-070) with a frozen Taiwan clock."""
from datetime import timedelta
import uuid
import pytest
from sqlalchemy import text
from app.domain import now, TZ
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
    travel(client, clock, start - timedelta(minutes=31), "nami")
    assert cancel(client, pending)["result"] == "CANCELLED"
    travel(client, clock, start - timedelta(minutes=30))
    cancel(client, approved, REASON, expected=400)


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


# ---------- Waitlist promotion (FR-035～037, FR-040, FR-071) ----------

def offers_of(client, event_id):
    return [o for o in state(client)["offers"] if o["eventId"] == event_id]


def open_offer(client, event_id):
    return next((o for o in offers_of(client, event_id) if o["status"] == "OFFERED"), None)


def full_event(client, mode="AUTO"):
    """Capacity 1: zoro holds the seat, nami and sanji wait in that order."""
    event_id = create_event(client, mode, capacity=1)
    seat = registered(client, event_id)
    nami = registered(client, event_id, "nami")
    sanji = registered(client, event_id, "sanji")
    # Same-second registrations tie-break on ID; spread them so the queue order is explicit.
    with client.app.state.db.engine.begin() as conn:
        for offset, rid in enumerate((seat, nami, sanji)):
            conn.execute(text("UPDATE registration SET registered_at = registered_at - INTERVAL :s SECOND WHERE registration_id=:id"),
                         {"s": 10 - offset, "id": rid})
    return event_id, seat, nami, sanji


def test_freed_seat_is_offered_to_the_first_waitlisted_and_reserved(app, client, clock):
    event_id, seat, nami, sanji = full_event(client)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(days=3))
    cancel(client, seat)
    login(client, "nami")
    offer = open_offer(client, event_id)
    assert offer["registrationId"] == nami and not offer["manual"]
    assert offer["expiresAt"] - offer["issuedAt"] == 12 * 3600 * 1000
    assert any(n["offerId"] == offer["id"] for n in state(client)["notifications"])
    login(client, "sanji")
    assert open_offer(client, event_id) is None
    # The offer reserves the seat: approved + reserved never exceeds capacity.
    assert scalar(app, "SELECT COUNT(*) FROM waitlist_offer WHERE event_id=:id AND resolved_at IS NULL", id=event_id) == 1
    post(client, f"/offers/{offer['id']}/accept", expected=404)
    login(client, "nami")
    assert post(client, f"/offers/{offer['id']}/accept")["status"] == "ACCEPTED"
    post(client, f"/offers/{offer['id']}/decline", expected=409)
    assert tuple(registration_row(app, nami)) == ("APPROVED", None)
    assert tuple(registration_row(app, sanji)) == ("WAITLISTED", None)
    assert scalar(app, "SELECT COUNT(*) FROM registration WHERE event_id=:id AND status='APPROVED'", id=event_id) == 1


def test_declining_leaves_the_waitlist_and_offers_the_next(app, client, clock):
    event_id, seat, nami, sanji = full_event(client)
    travel(client, clock, start_of(app, event_id) - timedelta(days=3))
    cancel(client, seat)
    login(client, "nami")
    assert post(client, f"/offers/{open_offer(client, event_id)['id']}/decline")["status"] == "DECLINED"
    assert tuple(registration_row(app, nami)) == ("CANCELLED", "OFFER_DECLINED")
    login(client, "sanji")
    assert open_offer(client, event_id)["registrationId"] == sanji
    # Re-applying puts nami at the end of the queue with a new registration time.
    login(client, "nami")
    assert post(client, f"/events/{event_id}/registrations", expected=201)["status"] == "WAITLISTED"


def test_expired_offer_leaves_the_waitlist_and_offers_the_next(app, client, clock):
    event_id, seat, nami, sanji = full_event(client)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(days=3))
    cancel(client, seat)
    login(client, "nami")
    offer = open_offer(client, event_id)
    travel(client, clock, start - timedelta(days=3) + timedelta(hours=12), "nami")
    post(client, f"/offers/{offer['id']}/accept", expected=409)
    assert tuple(registration_row(app, nami)) == ("CANCELLED", "OFFER_EXPIRED")
    assert any(n["title"] == "遞補邀請已過期" for n in state(client)["notifications"])
    login(client, "sanji")
    assert open_offer(client, event_id)["registrationId"] == sanji



def test_newcomer_cannot_take_a_seat_whose_offer_just_expired(app, client, clock):
    # Before the background sweep notices B's expired offer, a new applicant must not jump ahead of C (BR-020～022).
    event_id, seat, nami, sanji = full_event(client)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(days=3))
    cancel(client, seat)
    clock[0] = start - timedelta(days=3) + timedelta(hours=12)
    login(client, "zoro")  # A cancelled, so zoro now applies as a newcomer; logging in does not sweep.
    newcomer = post(client, f"/events/{event_id}/registrations", expected=201)
    assert newcomer["status"] == "WAITLISTED"
    assert tuple(registration_row(app, nami)) == ("CANCELLED", "OFFER_EXPIRED")
    login(client, "sanji")
    assert open_offer(client, event_id)["registrationId"] == sanji


def test_review_cannot_take_a_seat_whose_offer_just_expired(app, client, clock):
    event_id = create_event(client, "MANUAL", capacity=1)
    seat, nami, sanji = (registered(client, event_id, who) for who in ("zoro", "nami", "sanji"))
    login(client)
    assert [post(client, f"/registrations/{r}/review", {"decision": "APPROVED"})["status"] for r in (seat, nami, sanji)] == [
        "APPROVED", "WAITLISTED", "WAITLISTED"]
    with client.app.state.db.engine.begin() as conn:
        for offset, rid in enumerate((seat, nami, sanji)):
            conn.execute(text("UPDATE registration SET registered_at = registered_at - INTERVAL :s SECOND WHERE registration_id=:id"),
                         {"s": 10 - offset, "id": rid})
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(days=3))
    cancel(client, seat)
    pending = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    clock[0] = start - timedelta(days=3) + timedelta(hours=12)
    login(client)
    assert post(client, f"/registrations/{pending}/review", {"decision": "APPROVED"})["status"] == "WAITLISTED"
    assert tuple(registration_row(app, nami)) == ("CANCELLED", "OFFER_EXPIRED")
    login(client, "sanji")
    assert open_offer(client, event_id)["registrationId"] == sanji

def test_pending_registrations_are_skipped(app, client, clock):
    event_id = create_event(client, "MANUAL", capacity=1)
    seat = registered(client, event_id)
    pending = registered(client, event_id, "nami")
    waiting = registered(client, event_id, "sanji")
    login(client)
    post(client, f"/registrations/{seat}/review", {"decision": "APPROVED"})
    assert post(client, f"/registrations/{waiting}/review", {"decision": "APPROVED"})["status"] == "WAITLISTED"
    travel(client, clock, start_of(app, event_id) - timedelta(days=3))
    cancel(client, seat)
    login(client, "sanji")
    assert open_offer(client, event_id)["registrationId"] == waiting
    assert tuple(registration_row(app, pending)) == ("PENDING", None)


def test_no_automatic_offer_within_24_hours_of_the_start(app, client, clock):
    event_id, seat, nami, _ = full_event(client)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(hours=25))
    cancel(client, seat, REASON)
    request_id = request_of(client, seat)["id"]
    travel(client, clock, start - timedelta(hours=24), "luffy")
    post(client, f"/cancellation-requests/{request_id}/review", {"decision": "APPROVED"})
    assert scalar(app, "SELECT COUNT(*) FROM waitlist_offer WHERE event_id=:id", id=event_id) == 0
    assert tuple(registration_row(app, nami)) == ("WAITLISTED", None)


def test_approved_request_before_cutoff_promotes(app, client, clock):
    event_id, seat, nami, _ = full_event(client)
    travel(client, clock, start_of(app, event_id) - timedelta(hours=30))
    cancel(client, seat, REASON)
    request_id = request_of(client, seat)["id"]
    login(client)
    post(client, f"/cancellation-requests/{request_id}/review", {"decision": "APPROVED"})
    login(client, "nami")
    assert open_offer(client, event_id)["registrationId"] == nami


def test_offer_expiry_is_capped_at_event_day_midnight(app, client, clock):
    event_id, seat, nami, _ = full_event(client)
    late = start_of(app, event_id).replace(hour=23)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET start_at=:s, end_at=:e WHERE event_id=:id"),
                     {"s": late, "e": late + timedelta(hours=1), "id": event_id})
    travel(client, clock, late - timedelta(days=3))
    cancel(client, seat)
    login(client, "nami")
    offer = open_offer(client, event_id)
    assert offer["expiresAt"] - offer["issuedAt"] == 12 * 3600 * 1000
    # An offer issued 25 hours before a 23:00 start would run past midnight of the event day.
    login(client, "nami")
    post(client, f"/offers/{offer['id']}/decline")
    login(client, "sanji")
    second = open_offer(client, event_id)
    assert second is not None
    with app.state.db.engine.begin() as conn:
        conn.execute(text("DELETE FROM waitlist_offer WHERE offer_id=:id"), {"id": second["id"]})
    travel(client, clock, late - timedelta(hours=24, minutes=30), "luffy")
    client.put(f"/api/events/{event_id}", json={"values": {**edit_values(app, event_id), "capacity": "2"}, "publish": False})
    login(client, "sanji")
    offer = open_offer(client, event_id)
    midnight = late.replace(hour=0)
    assert offer["expiresAt"] == int(midnight.replace(tzinfo=TZ).timestamp() * 1000)


def edit_values(app, event_id):
    from test_api import form
    with app.state.db.engine.connect() as conn:
        e = conn.execute(text("SELECT * FROM event WHERE event_id=:id"), {"id": event_id}).mappings().one()
    fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M")
    return {**form(), "capacity": str(e["capacity"]), "startAt": fmt(e["start_at"]), "endAt": fmt(e["end_at"]),
            "regStartAt": fmt(e["registration_start_at"]), "regEndAt": fmt(e["registration_end_at"])}


def test_raising_capacity_offers_new_seats(app, client, clock):
    event_id, _, nami, sanji = full_event(client)
    travel(client, clock, start_of(app, event_id) - timedelta(days=3), "luffy")
    response = client.put(f"/api/events/{event_id}", json={"values": {**edit_values(app, event_id), "capacity": "3"}, "publish": False})
    assert response.status_code == 200, response.text
    assert {o["registrationId"] for o in offers_of(client, event_id) if o["status"] == "OFFERED"} == {nami, sanji}


def test_cancelled_event_closes_open_offers(app, client, clock):
    event_id, seat, nami, _ = full_event(client)
    travel(client, clock, start_of(app, event_id) - timedelta(days=3))
    cancel(client, seat)
    login(client, "nami")
    offer = open_offer(client, event_id)
    login(client)
    post(client, f"/events/{event_id}/cancel", {"reason": "場地不能用", "confirmed": True})
    assert scalar(app, "SELECT status FROM waitlist_offer WHERE offer_id=:id", id=offer["id"]) == "CLOSED"
    login(client, "nami")
    post(client, f"/offers/{offer['id']}/accept", expected=409)


def test_concurrent_accept_and_decline_resolve_once(app, client, clock):
    from concurrent.futures import ThreadPoolExecutor
    from fastapi.testclient import TestClient
    from test_api import HEADERS
    event_id, seat, nami, _ = full_event(client)
    travel(client, clock, start_of(app, event_id) - timedelta(days=3))
    cancel(client, seat)
    login(client, "nami")
    offer_id = open_offer(client, event_id)["id"]
    cookie = client.cookies.get("joinpal_session")

    def act(action):
        with TestClient(app, headers=HEADERS) as other:
            other.cookies.set("joinpal_session", cookie, path="/api")
            return other.post(f"/api/offers/{offer_id}/{action}", json={}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(act, ["accept", "decline"])) == [200, 409]
    assert scalar(app, "SELECT COUNT(*) FROM waitlist_offer WHERE offer_id=:id AND resolved_at IS NOT NULL", id=offer_id) == 1


# ---------- Manual offers (FR-072) and closing at check-in (FR-076) ----------

def test_manual_offer_window_and_order_is_the_hosts_choice(app, client, clock):
    event_id, seat, nami, sanji = full_event(client)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(hours=25))
    cancel(client, seat, REASON)
    request_id = request_of(client, seat)["id"]
    # Before the automatic cutoff the system promotes; hosts cannot pick.
    travel(client, clock, start - timedelta(hours=24, seconds=1), "luffy")
    post(client, f"/events/{event_id}/offers", {"registrationId": sanji}, 400)
    travel(client, clock, start - timedelta(hours=20), "luffy")
    post(client, f"/cancellation-requests/{request_id}/review", {"decision": "APPROVED"})
    assert scalar(app, "SELECT COUNT(*) FROM waitlist_offer WHERE event_id=:id", id=event_id) == 0
    post(client, f"/events/{event_id}/offers", {}, 422)
    post(client, f"/events/{event_id}/offers", {"registrationId": sanji, "userId": "nami"}, 422)
    # Not FIFO: sanji is picked ahead of nami.
    offer_id = post(client, f"/events/{event_id}/offers", {"registrationId": sanji}, 201)["id"]
    post(client, f"/events/{event_id}/offers", {"registrationId": nami}, 409)
    login(client, "sanji")
    offer = next(o for o in state(client)["offers"] if o["id"] == offer_id)
    assert offer["manual"] and offer["expiresAt"] - offer["issuedAt"] == 12 * 3600 * 1000
    post(client, f"/offers/{offer_id}/accept")
    assert tuple(registration_row(app, sanji)) == ("APPROVED", None)
    assert tuple(registration_row(app, nami)) == ("WAITLISTED", None)
    assert scalar(app, "SELECT action FROM audit_log WHERE target_id=:id AND action='MANUAL_OFFER'", id=event_id) == "MANUAL_OFFER"


def test_manual_join_offer_to_a_member_and_expiry_capped_at_check_in(app, client, clock):
    event_id = create_event(client, capacity=2)
    add_cohost(app, event_id, "sanji")
    registered(client, event_id)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(hours=6), "sanji")
    assert post(client, f"/events/{event_id}/offers/preview", {"reference": "nami@example.com"}) == {"id": "nami", "nickname": "娜美"}
    post(client, f"/events/{event_id}/offers/preview", {"reference": "zoro"}, 409)
    post(client, f"/events/{event_id}/offers/preview", {"reference": "luffy"}, 404)
    offer_id = post(client, f"/events/{event_id}/offers", {"userId": "nami"}, 201)["id"]
    post(client, f"/events/{event_id}/offers", {"userId": "nami"}, 409)
    login(client, "nami")
    offer = next(o for o in state(client)["offers"] if o["id"] == offer_id)
    assert offer["type"] == "MANUAL_JOIN" and offer["registrationId"] is None
    assert offer["expiresAt"] - offer["issuedAt"] == (5 * 60 + 30) * 60 * 1000
    post(client, f"/offers/{offer_id}/accept")
    mine = [r for r in state(client)["registrations"] if r["eventId"] == event_id and r["userId"] == "nami"]
    assert [r["status"] for r in mine] == ["APPROVED"]
    # Both seats are taken now.
    login(client, "sanji")
    post(client, f"/events/{event_id}/offers/preview", {"reference": "luffy@example.com"}, 404)


def test_manual_offer_needs_a_free_seat(app, client, clock):
    event_id, _, nami, _ = full_event(client)
    travel(client, clock, start_of(app, event_id) - timedelta(hours=6), "luffy")
    post(client, f"/events/{event_id}/offers", {"registrationId": nami}, 409)


def test_check_in_closes_unfinished_registrations_and_offers(app, client, clock):
    event_id = create_event(client, "MANUAL", capacity=1)
    seat = registered(client, event_id)
    pending = registered(client, event_id, "nami")
    waiting = registered(client, event_id, "sanji")
    login(client)
    post(client, f"/registrations/{seat}/review", {"decision": "APPROVED"})
    post(client, f"/registrations/{waiting}/review", {"decision": "APPROVED"})
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(hours=40))
    cancel(client, seat, REASON)
    # The request auto-approved at its deadline (after the automatic cutoff, so nobody was promoted).
    travel(client, clock, start - timedelta(hours=6), "luffy")
    assert request_of(client, seat)["status"] == "AUTO_APPROVED"
    offer_id = post(client, f"/events/{event_id}/offers", {"registrationId": waiting}, 201)["id"]
    travel(client, clock, start - timedelta(minutes=30), "sanji")
    post(client, f"/offers/{offer_id}/accept", expected=409)
    # A manual offer runs out exactly when check-in opens; unfinished applications close.
    assert scalar(app, "SELECT status FROM waitlist_offer WHERE offer_id=:id", id=offer_id) == "EXPIRED"
    assert tuple(registration_row(app, waiting)) == ("CANCELLED", "OFFER_EXPIRED")
    assert tuple(registration_row(app, pending)) == ("PENDING", "CHECKIN_CLOSED")
    login(client, "nami")
    assert any(n["title"] == "報名已關閉" for n in state(client)["notifications"])
    login(client)
    post(client, f"/registrations/{pending}/review", {"decision": "APPROVED"}, 400)
    # Applied once: another pass changes nothing.
    assert app.state.service.sweep() == 0



# ---------- Audit (FR-068) and read-only history (FR-038) ----------

def audits(app, event_id):
    with app.state.db.engine.connect() as conn:
        return [tuple(r) for r in conn.execute(text("SELECT action, actor_id FROM audit_log WHERE target_id=:id ORDER BY occurred_at, action"),
                                               {"id": event_id}).all()]


def test_cancellation_handling_and_offers_are_audited(app, client, clock):
    event_id, seat, nami, _ = full_event(client)
    start = start_of(app, event_id)
    travel(client, clock, start - timedelta(hours=40))
    cancel(client, seat, REASON)
    request_id = request_of(client, seat)["id"]
    login(client)
    post(client, f"/cancellation-requests/{request_id}/review", {"decision": "APPROVED"})
    assert ("CANCEL_REQUEST_APPROVED", "luffy") in audits(app, event_id)
    # The freed seat went to nami automatically: a system action with no actor.
    assert ("AUTO_OFFER", None) in audits(app, event_id)

    other = create_event(client)
    zoro = registered(client, other)
    travel(client, clock, start_of(app, other) - timedelta(hours=40))
    cancel(client, zoro, REASON)
    rejected_id = request_of(client, zoro)["id"]
    login(client)
    post(client, f"/cancellation-requests/{rejected_id}/review", {"decision": "REJECTED", "note": "名單已送出"})
    assert ("CANCEL_REQUEST_REJECTED", "luffy") in audits(app, other)

    third = create_event(client)
    zoro = registered(client, third)
    travel(client, clock, start_of(app, third) - timedelta(hours=40))
    cancel(client, zoro, REASON)
    travel(client, clock, start_of(app, third) - timedelta(hours=28))
    state(client)
    assert ("CANCEL_REQUEST_AUTO_APPROVED", None) in audits(app, third)


def test_private_event_history_stays_visible_after_cancelling(app, client, clock):
    from test_api import create_private_event
    event_id, code = create_private_event(client)
    login(client, "zoro")
    post(client, "/rooms/verify", {"code": code})
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    # A room code change would otherwise hide the event from anyone without an active registration.
    login(client)
    from test_api import ROOM_CODES
    post(client, f"/events/{event_id}/room-code", {"code": next(ROOM_CODES)})
    login(client, "zoro")
    cancel(client, registration_id)
    data = state(client)
    assert event_id in {e["id"] for e in data["events"]}
    assert next(r for r in data["registrations"] if r["id"] == registration_id)["closedResult"] == "SELF_CANCELLED"
    # Read-only: without the new code, re-applying is still refused.
    post(client, f"/events/{event_id}/registrations", expected=404)
