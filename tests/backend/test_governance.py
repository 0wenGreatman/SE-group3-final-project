"""Governance integration against the existing disposable local MySQL fixture."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import pytest
from sqlalchemy import text, select
from sqlalchemy.exc import OperationalError
import uuid
import re
import threading
from pymysql.err import OperationalError as MySQLError
from app.domain import now, Problem
from app.governance import GovernanceInput
from test_api import app, client, fresh_rate_limits, post, login, create_event, form

VALUES = {"reason": "治理測試原因", "confirmed": True}


def scalar(app, sql, **values):
    with app.state.db.engine.connect() as conn:
        return conn.scalar(text(sql), values)


def admin(app, client):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET platform_role='ADMIN' WHERE user_id='nami'"))
    login(client, "nami")


def nominate(client, event_id, candidate="zoro", basis="OWNER_SUSPENDED", expected=201):
    return post(client, f"/admin/events/{event_id}/nominations",
                {**VALUES, "successorId": candidate, "basis": basis}, expected)


def transfer(client, event_id, nomination_id, expected=200):
    return post(client, f"/admin/events/{event_id}/transfer",
                {"nominationId": nomination_id, "confirmed": True}, expected)


def accepted_transfer(app, client, event_id, candidate="zoro", basis="OWNER_SUSPENDED"):
    nomination_id = nominate(client, event_id, candidate, basis)["id"]
    login(client, candidate)
    post(client, f"/ownership-nominations/{nomination_id}/respond", {"accept": True})
    admin(app, client)
    return transfer(client, event_id, nomination_id)


def reopen(client, event_id, expected=200, resolution="REASON_RESOLVED", *, version=None):
    if version is None:
        version = post(client, "/admin/events/lookup", {"reference": event_id})["version"]
    return post(client, f"/admin/events/{event_id}/reopen",
                {**VALUES, "resolution": resolution, "version": version}, expected)


def test_takedown_authorization_reason_privacy_and_history(app, client):
    eid = create_event(client, capacity=1)
    login(client, "zoro")
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    before = next(row for row in client.get("/api/state").json()["registrations"] if row["id"] == rid)
    post(client, f"/admin/events/{eid}/takedown", VALUES, 403)
    login(client, "sanji")
    assert post(client, f"/events/{eid}/registrations", expected=201)["status"] == "WAITLISTED"
    admin(app, client)
    for values in ({**VALUES, "confirmed": False}, {**VALUES, "reason": " "},
                   {**VALUES, "reason": "😀" * 1001}, {**VALUES, "reasonCode": "OWNER_SUSPENDED"}):
        post(client, f"/admin/events/{eid}/takedown", values, 422)
    post(client, f"/admin/events/{eid}/takedown", {**VALUES, "reason": "😀" * 1000})
    assert scalar(app, "SELECT takedown_reason FROM event WHERE event_id=:id", id=eid) == "OTHER_VIOLATION"
    assert scalar(app, "SELECT status FROM registration WHERE registration_id=:id", id=rid) == "APPROVED"
    assert scalar(app, "SELECT COUNT(*) FROM notification WHERE event_id=:id AND title='活動已下架'", id=eid) == 3
    body = scalar(app, "SELECT body FROM notification WHERE event_id=:id AND user_id='zoro' AND title='活動已下架'", id=eid)
    assert "停權" not in body and "😀" not in body
    audit = json.loads(scalar(app, "SELECT after_state FROM audit_log WHERE target_id=:id AND action='TAKE_DOWN_EVENT'", id=eid))
    assert len(audit["reason"]) == 1000
    post(client, f"/admin/events/{eid}/takedown", VALUES, 409)
    assert eid not in {e["id"] for e in client.get("/api/state").json()["events"]}

    login(client, "zoro")
    state = client.get("/api/state").json()
    assert eid not in {e["id"] for e in state["events"]}
    rows = [row for row in state["registrations"] if row["eventId"] == eid]
    fields = ("id", "eventId", "userId", "status", "appliedAt")
    assert [{key: value for key, value in row.items() if value not in (None, "")} for row in rows] == [
        {**{key: before[key] for key in fields}, "eventUnavailableReason": "TAKEN_DOWN"},
    ]
    login(client, "sanji")
    assert all(row["eventId"] != eid for row in client.get("/api/state").json()["registrations"])


def test_suspension_ignores_cancel_cutoff_and_restoration_is_not_undo(app, client):
    eid = create_event(client)
    login(client, "zoro")
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET start_at=:start,end_at=:end,registration_end_at=:deadline WHERE event_id=:id"),
                     {"start": now() + timedelta(minutes=10), "end": now() + timedelta(hours=1), "deadline": now() - timedelta(minutes=90), "id": eid})
    post(client, f"/events/{eid}/check-in")
    admin(app, client)
    post(client, "/admin/members/zoro/suspend", VALUES)
    assert scalar(app, "SELECT closed_result FROM registration WHERE registration_id=:id", id=rid) == "ACCOUNT_SUSPENDED"
    assert scalar(app, "SELECT COUNT(*) FROM check_in WHERE registration_id=:id", id=rid) == 1
    post(client, "/auth/login", {"email": "zoro@example.com", "password": "JoinPal-demo-2026!"}, 403)
    post(client, "/admin/members/zoro/suspend", VALUES, 409)
    post(client, "/admin/members/zoro/restore", VALUES)
    assert scalar(app, "SELECT status FROM registration WHERE registration_id=:id", id=rid) == "CANCELLED"
    post(client, "/admin/members/zoro/restore", VALUES, 409)


def test_owner_requires_preparation_and_no_automatic_reopening(app, client):
    eid = create_event(client)
    admin(app, client)
    post(client, "/admin/members/luffy/suspend", VALUES, 409)
    assert scalar(app, "SELECT account_status FROM user WHERE user_id='luffy'") == "ACTIVE"
    preview = client.get("/api/admin/members/luffy/governance").json()
    assert eid in {e["id"] for e in preview["requiredEvents"]}
    post(client, "/admin/members/luffy/prepare-suspension", VALUES)
    post(client, "/admin/members/luffy/suspend", VALUES)
    post(client, "/admin/members/luffy/restore", VALUES)
    assert scalar(app, "SELECT status FROM event WHERE event_id=:id", id=eid) == "TAKEN_DOWN"
    assert scalar(app, "SELECT takedown_reason FROM event WHERE event_id=:id", id=eid) == "OWNER_SUSPENDED"


def test_takedown_race_and_notification_failure_rolls_back(app, client, monkeypatch):
    eid = create_event(client)
    admin(app, client)
    service = app.state.service
    token = client.cookies.get("joinpal_session")
    original = service.notify
    def fail(*args, **kwargs):
        raise RuntimeError("injected notification failure")
    monkeypatch.setattr(service, "notify", fail)
    with pytest.raises(RuntimeError):
        service.take_down_event(token, eid, GovernanceInput(**VALUES))
    assert scalar(app, "SELECT status FROM event WHERE event_id=:id", id=eid) != "TAKEN_DOWN"
    assert scalar(app, "SELECT COUNT(*) FROM audit_log WHERE target_id=:id AND action='TAKE_DOWN_EVENT'", id=eid) == 0
    monkeypatch.setattr(service, "notify", original)
    def attempt(_):
        try:
            service.take_down_event(token, eid, GovernanceInput(**VALUES))
            return 200
        except Problem as error:
            return error.status
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(attempt, range(2))) == [200, 409]


@pytest.mark.parametrize("missing", [("request_reason", "review_note"), ("review_note",), ("request_reason",)])
def test_additive_request_migration_preserves_rows(app, client, missing):
    # Test fixture owns this UUID database; never run this against an application DB.
    assert app.state.db.engine.url.database.startswith("joinpal_test_")
    eid = create_event(client)
    login(client, "zoro")
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO cancellation_request (request_id,registration_id,status,requested_at,deadline_at) VALUES (:id,:rid,'PENDING',NOW(),DATE_ADD(NOW(), INTERVAL 1 HOUR))"), {"id": rid, "rid": rid})
        for column in missing:
            conn.execute(text(f"ALTER TABLE cancellation_request DROP COLUMN {column}"))
    app.state.db.migrate()
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE cancellation_request SET request_reason='保留原因',review_note='保留說明' WHERE request_id=:id"), {"id": rid})
    app.state.db.migrate()
    assert scalar(app, "SELECT request_reason FROM cancellation_request WHERE request_id=:id", id=rid) == "保留原因"
    assert scalar(app, "SELECT review_note FROM cancellation_request WHERE request_id=:id", id=rid) == "保留說明"


@pytest.mark.parametrize("minutes", [-180, -10, 10])
def test_administrative_takedown_at_all_late_stages_preserves_history(app, client, minutes):
    eid = create_event(client)
    login(client, "zoro")
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    start = now() + timedelta(minutes=minutes)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET start_at=:start,end_at=:end,registration_start_at=:opening,registration_end_at=:deadline WHERE event_id=:id"),
                     {"id": eid, "start": start, "end": start + timedelta(hours=1), "opening": start - timedelta(days=2), "deadline": start - timedelta(hours=2)})
        conn.execute(text("INSERT INTO check_in (checkin_id,registration_id,operator_id,method,checked_at) VALUES (:id,:rid,'zoro','SELF',:at)"), {"id": rid, "rid": rid, "at": start})
        if minutes == -180:
            conn.execute(text("INSERT INTO review (review_id,event_id,author_id,checkin_id,rating,text,delete_source,created_at) VALUES (:rid,:eid,'zoro',:rid,5,'歷史評論','NONE',NOW())"), {"rid": rid, "eid": eid})
    admin(app, client)
    post(client, f"/admin/events/{eid}/takedown", VALUES)
    assert scalar(app, "SELECT COUNT(*) FROM check_in WHERE registration_id=:id", id=rid) == 1
    assert scalar(app, "SELECT status FROM registration WHERE registration_id=:id", id=rid) == "APPROVED"
    if minutes == -180:
        assert scalar(app, "SELECT COUNT(*) FROM review WHERE event_id=:id", id=eid) == 1
        assert rid not in {r["id"] for r in client.get("/api/board").json()["shares"]}


def test_takedown_keeps_offer_deadline_but_blocks_acceptance(app, client):
    eid = create_event(client, capacity=1)
    login(client, "zoro")
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    login(client, "sanji")
    waiting = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    login(client, "zoro")
    post(client, f"/registrations/{rid}/cancel", {"confirmed": True})
    offer = scalar(app, "SELECT offer_id FROM waitlist_offer WHERE registration_id=:id AND status='OFFERED'", id=waiting)
    deadline = scalar(app, "SELECT expires_at FROM waitlist_offer WHERE offer_id=:id", id=offer)
    admin(app, client)
    post(client, f"/admin/events/{eid}/takedown", VALUES)
    assert scalar(app, "SELECT expires_at FROM waitlist_offer WHERE offer_id=:id", id=offer) == deadline
    login(client, "sanji")
    post(client, f"/offers/{offer}/accept", expected=409)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE waitlist_offer SET expires_at=DATE_SUB(NOW(), INTERVAL 1 SECOND) WHERE offer_id=:id"), {"id": offer})
    app.state.service.sweep()
    assert scalar(app, "SELECT status FROM waitlist_offer WHERE offer_id=:id", id=offer) == "EXPIRED"
    assert scalar(app, "SELECT closed_result FROM registration WHERE registration_id=:id", id=waiting) == "OFFER_EXPIRED"



def test_suspension_serializes_with_application(app, client):
    eid = create_event(client)
    login(client, "zoro")
    participant_token = client.cookies.get("joinpal_session")
    admin(app, client)
    admin_token = client.cookies.get("joinpal_session")
    service = app.state.service
    def apply():
        try:
            service.apply(participant_token, eid)
            return "APPLIED"
        except Problem as error:
            assert error.status == 401
            return "BLOCKED"
    with ThreadPoolExecutor(max_workers=2) as executor:
        applying = executor.submit(apply)
        suspending = executor.submit(service.set_account_status, admin_token, "zoro", GovernanceInput(**VALUES), True)
        applying.result()
        suspending.result()
    assert scalar(app, "SELECT COUNT(*) FROM registration WHERE event_id=:id AND user_id='zoro' AND status IN ('APPROVED','WAITLISTED','PENDING') AND closed_result IS NULL", id=eid) == 0
    with pytest.raises(Problem) as error:
        service.apply(participant_token, eid)
    assert error.value.status == 401
    post(client, "/admin/members/zoro/restore", VALUES)


def test_takedown_checkin_deadline_closes_unfinished_registration(app, client):
    eid = create_event(client, mode="MANUAL")
    login(client, "zoro")
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    admin(app, client)
    post(client, f"/admin/events/{eid}/takedown", VALUES)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET start_at=DATE_ADD(NOW(), INTERVAL 10 MINUTE),end_at=DATE_ADD(NOW(), INTERVAL 2 HOUR),registration_end_at=DATE_SUB(NOW(), INTERVAL 2 HOUR) WHERE event_id=:id"), {"id": eid})
    app.state.service.sweep()
    assert scalar(app, "SELECT closed_result FROM registration WHERE registration_id=:id", id=rid) == "CHECKIN_CLOSED"
    assert scalar(app, "SELECT status FROM event WHERE event_id=:id", id=eid) == "TAKEN_DOWN"


def test_suspension_closes_requests_and_offers_and_releases_only_legally(app, client):
    eid = create_event(client, capacity=1)
    login(client, "zoro")
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    login(client, "sanji")
    wait_id = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO cancellation_request (request_id,registration_id,status,requested_at,deadline_at) VALUES (:id,:id,'PENDING',NOW(),DATE_ADD(NOW(), INTERVAL 1 HOUR))"), {"id": rid})
    admin(app, client)
    post(client, "/admin/members/zoro/suspend", VALUES)
    assert scalar(app, "SELECT status FROM cancellation_request WHERE request_id=:id", id=rid) == "CLOSED"
    offer = scalar(app, "SELECT offer_id FROM waitlist_offer WHERE registration_id=:id AND status='OFFERED'", id=wait_id)
    assert offer
    post(client, "/admin/members/sanji/prepare-suspension", VALUES)
    post(client, "/admin/members/sanji/suspend", VALUES)
    assert scalar(app, "SELECT status FROM waitlist_offer WHERE offer_id=:id", id=offer) == "CLOSED"
    assert scalar(app, "SELECT closed_result FROM registration WHERE registration_id=:id", id=wait_id) == "ACCOUNT_SUSPENDED"
    post(client, "/admin/members/zoro/restore", VALUES)
    post(client, "/admin/members/sanji/restore", VALUES)



def member(app, **changes):
    users = app.state.db.table("user")
    identifier = "gov-" + uuid.uuid4().hex[:20]
    with app.state.db.engine.begin() as conn:
        row = dict(conn.execute(select(users).where(users.c.user_id == "luffy")).mappings().one())
        row.update(user_id=identifier, email=identifier + "@example.com", platform_role="USER", account_status="ACTIVE", **changes)
        conn.execute(users.insert().values(**row))
    return identifier


def session_for(app, client, identifier):
    with app.state.db.engine.begin() as conn:
        token = app.state.service.session(conn, identifier)
    client.cookies.clear()
    client.cookies.set("joinpal_session", token, domain="testserver.local", path="/api")
    return token


def test_prepared_draft_cannot_be_edited_or_republished_after_restoration(app, client):
    owner = member(app)
    session_for(app, client, owner)
    eid = post(client, "/events", {"values": form(), "publish": False}, 201)["id"]
    admin(app, client)
    post(client, f"/admin/members/{owner}/prepare-suspension", VALUES)
    assert post(client, "/admin/events/lookup", {"reference": eid})["status"] == "TAKEN_DOWN"
    session_for(app, client, owner)
    for publish in (False, True):
        response = client.put(f"/api/events/{eid}", json={"values": form(), "publish": publish})
        assert response.status_code == 409
    admin(app, client)
    post(client, f"/admin/members/{owner}/suspend", VALUES)
    post(client, f"/admin/members/{owner}/restore", VALUES)
    session_for(app, client, owner)
    assert client.put(f"/api/events/{eid}", json={"values": form(), "publish": True}).status_code == 409
    assert scalar(app, "SELECT published_at FROM event WHERE event_id=:id", id=eid) is None


def test_multiple_owner_events_preparation_rolls_back_together(app, client, monkeypatch):
    owner = member(app)
    session_for(app, client, owner)
    ids = [post(client, "/events", {"values": form(), "publish": False}, 201)["id"] for _ in range(2)]
    admin(app, client)
    service, count = app.state.service, [0]
    original = service.take_down_row
    def second_fails(*args):
        original(*args)
        count[0] += 1
        if count[0] == 2:
            raise RuntimeError("second event failed")
    monkeypatch.setattr(service, "take_down_row", second_fails)
    with pytest.raises(RuntimeError):
        service.prepare_owner_suspension(client.cookies.get("joinpal_session"), owner, GovernanceInput(**VALUES))
    for eid in ids:
        assert scalar(app, "SELECT status FROM event WHERE event_id=:id", id=eid) == "DRAFT"
        assert scalar(app, "SELECT COUNT(*) FROM audit_log WHERE target_id=:id", id=eid) == 0
        assert scalar(app, "SELECT COUNT(*) FROM notification WHERE event_id=:id", id=eid) == 0


@pytest.mark.parametrize("actor_kind,expected", [("guest",401), ("member",403), ("unverified",403), ("suspended",401)])
def test_governance_direct_api_auth_matrix(app, client, actor_kind, expected):
    actor = member(app)
    session_for(app, client, actor)
    with app.state.db.engine.begin() as conn:
        if actor_kind == "unverified":
            conn.execute(text("UPDATE user SET platform_role='ADMIN',email_verified_at=NULL WHERE user_id=:id"), {"id": actor})
        elif actor_kind == "suspended":
            conn.execute(text("UPDATE user SET platform_role='ADMIN',account_status='SUSPENDED' WHERE user_id=:id"), {"id": actor})
    if actor_kind == "guest":
        client.cookies.clear()
    for path, body in [("/admin/events/lookup", {"reference":"sea"}), ("/admin/members/lookup", {"reference":"zoro"}),
                       ("/admin/events/sea/takedown", VALUES), *[(f"/admin/members/zoro/{action}", VALUES) for action in ("prepare-suspension","suspend","restore")]]:
        post(client, path, body, expected)
    assert client.get("/api/admin/members/zoro/governance").status_code == expected


def test_takedown_exact_recipients_and_role_overlap(app, client):
    eid = create_event(client)
    identities = [member(app) for _ in range(8)]
    cohost, pending, waiting, approved, rejected, cancelled, closed, unregistered = identities
    with app.state.db.engine.begin() as conn:
        conn.execute(app.state.db.table("event_organizer").insert().values(organizer_id=str(uuid.uuid4()), event_id=eid,
                     user_id=cohost, assigned_by="luffy", assigned_at=now()))
        for who, status, result in [(cohost,"APPROVED",None), (pending,"PENDING",None), (waiting,"WAITLISTED",None),
                                    (approved,"APPROVED",None), (rejected,"REJECTED",None), (cancelled,"CANCELLED","SELF_CANCELLED"), (closed,"WAITLISTED","CHECKIN_CLOSED")]:
            conn.execute(app.state.db.table("registration").insert().values(registration_id=str(uuid.uuid4()), event_id=eid,
                         user_id=who, status=status, registered_at=now(), closed_result=result, closed_at=now() if result else None))
        conn.execute(app.state.db.table("invitation").insert().values(invitation_id=str(uuid.uuid4()), event_id=eid,
                     invitee_id=unregistered, issued_by="luffy", token_hash=uuid.uuid4().hex, status="ISSUED", issued_at=now()))
    admin(app, client)
    post(client, f"/admin/events/{eid}/takedown", VALUES)
    with app.state.db.engine.connect() as conn:
        rows = conn.execute(text("SELECT user_id,body FROM notification WHERE event_id=:id AND title='活動已下架'"), {"id":eid}).all()
    assert len(rows) == 5
    assert {r[0] for r in rows} == {"luffy", cohost, pending, waiting, approved}
    assert all("停權" not in r[1] and VALUES["reason"] not in r[1] for r in rows)


@pytest.mark.parametrize("failure", ["notify", "governance_audit"])
def test_suspension_failure_rolls_back_account_session_and_relationships(app, client, monkeypatch, failure):
    eid = create_event(client)
    target = member(app)
    session_for(app, client, target)
    rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO cancellation_request (request_id,registration_id,status,requested_at,deadline_at) VALUES (:id,:id,'PENDING',NOW(),DATE_ADD(NOW(), INTERVAL 1 HOUR))"), {"id":rid})
    admin(app, client)
    service = app.state.service
    sessions = scalar(app, "SELECT COUNT(*) FROM api_session WHERE user_id=:id", id=target)
    def fail(*args, **kwargs):
        raise RuntimeError("injected failure")
    monkeypatch.setattr(service, failure, fail)
    with pytest.raises(RuntimeError):
        service.set_account_status(client.cookies.get("joinpal_session"), target, GovernanceInput(**VALUES), True)
    assert scalar(app, "SELECT account_status FROM user WHERE user_id=:id", id=target) == "ACTIVE"
    assert scalar(app, "SELECT COUNT(*) FROM api_session WHERE user_id=:id", id=target) == sessions
    assert scalar(app, "SELECT status FROM registration WHERE registration_id=:id", id=rid) == "APPROVED"
    assert scalar(app, "SELECT status FROM cancellation_request WHERE request_id=:id", id=rid) == "PENDING"
    assert scalar(app, "SELECT COUNT(*) FROM audit_log WHERE target_id=:id", id=target) == 0
    assert scalar(app, "SELECT COUNT(*) FROM notification WHERE user_id=:id AND title='帳號已停權'", id=target) == 0


def test_suspended_password_reset_is_single_use_without_restoration(app, client):
    target = member(app)
    admin(app, client)
    post(client, f"/admin/members/{target}/suspend", VALUES)
    service = app.state.service
    with app.state.db.engine.begin() as conn:
        user = conn.execute(select(service.t("user")).where(service.t("user").c.user_id == target)).mappings().one()
        service.issue(conn, user, "RESET")
    body = scalar(app, "SELECT body FROM api_mail_outbox WHERE recipient=:address ORDER BY created_at DESC LIMIT 1", address=target+"@example.com")
    credential = re.search(r"/#/reset/([\w-]+)", body)[1]
    values = {"token":credential,"password":"New-governance-password-2026!","confirmPassword":"New-governance-password-2026!"}
    post(client, "/auth/reset-password", values)
    post(client, "/auth/reset-password", values, 400)
    assert scalar(app, "SELECT account_status FROM user WHERE user_id=:id", id=target) == "SUSPENDED"
    post(client, "/auth/login", {"email":target+"@example.com","password":values["password"]}, 403)


def test_suspension_preserves_ongoing_and_ended_registration(app, client):
    target = member(app)
    rows = []
    for minutes in (120, -10, -180):
        eid = create_event(client)
        session_for(app, client, target)
        rid = post(client, f"/events/{eid}/registrations", expected=201)["id"]
        start = now() + timedelta(minutes=minutes)
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE event SET start_at=:start,end_at=:end,registration_start_at=:opening,registration_end_at=:deadline WHERE event_id=:id"),
                         {"id":eid,"start":start,"end":start+timedelta(hours=1),"opening":start-timedelta(days=2),"deadline":start-timedelta(hours=2)})
        rows.append(rid)
    admin(app, client)
    post(client, f"/admin/members/{target}/suspend", VALUES)
    assert [scalar(app,"SELECT status FROM registration WHERE registration_id=:id",id=rid) for rid in rows] == ["CANCELLED","APPROVED","APPROVED"]


def test_cross_admin_deadlock_retries_and_revalidates_actor(app, client, monkeypatch):
    service = app.state.service
    first, second = member(app), member(app)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET platform_role='ADMIN' WHERE user_id IN (:first,:second)"), {"first":first,"second":second})
    tokens = [session_for(app, client, who) for who in (first, second)]
    barrier, seen, guard = threading.Barrier(2), set(), threading.Lock()
    original = service.admin
    def synchronized_admin(conn, token):
        actor = original(conn, token)
        with guard:
            first_call = token not in seen
            seen.add(token)
        if first_call:
            barrier.wait(timeout=10)
        return actor
    monkeypatch.setattr(service, "admin", synchronized_admin)
    def suspend(token, target):
        try:
            service.set_account_status(token, target, GovernanceInput(**VALUES), True)
            return 200
        except Problem as error:
            return error.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(suspend, tokens[0], second)
        b = pool.submit(suspend, tokens[1], first)
        assert sorted([a.result(timeout=20), b.result(timeout=20)]) == [200,401]


def test_only_deadlock_errors_retry_and_retry_is_bounded(app, client, monkeypatch):
    service = app.state.service
    count = [0]
    def fail(conn, token):
        count[0] += 1
        raise OperationalError("test", {}, MySQLError(1213, "deadlock"))
    monkeypatch.setattr(service, "admin", fail)
    with pytest.raises(OperationalError):
        service.set_account_status("unused", "zoro", GovernanceInput(**VALUES), True)
    assert count[0] == 3
    count[0] = 0
    def other(conn, token):
        count[0] += 1
        raise OperationalError("test", {}, MySQLError(1205, "lock timeout"))
    monkeypatch.setattr(service, "admin", other)
    with pytest.raises(OperationalError):
        service.set_account_status("unused", "zoro", GovernanceInput(**VALUES), True)
    assert count[0] == 1



def test_invitation_preview_and_suspension_lock_interleaving(app, client, monkeypatch):
    eid = create_event(client)
    owner_token = client.cookies.get("joinpal_session")
    target = member(app)
    session_for(app, client, target)
    post(client, f"/events/{eid}/registrations", expected=201)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET visibility='INVITATION_ONLY',capacity=NULL WHERE event_id=:id"), {"id":eid})
    admin(app, client)
    admin_token, service = client.cookies.get("joinpal_session"), app.state.service
    barrier, seen, guard = threading.Barrier(2), set(), threading.Lock()
    def meet(key):
        with guard:
            first = key not in seen
            seen.add(key)
        if first:
            barrier.wait(timeout=10)
    pending, find = service.owner_pending, service.find_invitee
    def held_target(conn, who):
        if who == target:
            meet("target")
        return pending(conn, who)
    def held_event(*args, **kwargs):
        meet("event")
        return find(*args, **kwargs)
    monkeypatch.setattr(service, "owner_pending", held_target)
    monkeypatch.setattr(service, "find_invitee", held_event)
    def preview():
        try:
            service.preview_invitee(owner_token, eid, target)
            return 200
        except Problem as error:
            return error.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(preview)
        b = pool.submit(service.set_account_status, admin_token, target, GovernanceInput(**VALUES), True)
        assert a.result(timeout=20) in (200,404)
        assert b.result(timeout=20)["status"] == "SUSPENDED"
