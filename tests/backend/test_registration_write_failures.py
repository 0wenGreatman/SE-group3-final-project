"""IT-05, IT-08, and IT-14 transaction failures through FastAPI and disposable MySQL."""

from contextlib import contextmanager
from datetime import timedelta

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from app.domain import TZ
from test_api import app, client, create_event, fresh_rate_limits, login, post, registered_event
from test_registrations import clock, full_event, start_of, travel


UNAVAILABLE = {"message": "資料庫暫時無法使用，請稍後重試"}
MYSQL_SIGNAL_ERROR = 1644


def inject_write_failure(patch, repository, method, matches, *, after=0):
    write = getattr(repository, method)
    errors = []
    successful_writes = 0

    def write_or_fail(conn, *args, **kwargs):
        nonlocal successful_writes
        if not matches(*args, **kwargs):
            return write(conn, *args, **kwargs)
        if successful_writes < after:
            result = write(conn, *args, **kwargs)
            successful_writes += 1
            return result

        # Execute on the request transaction so MySQL produces the failure itself.
        try:
            conn.exec_driver_sql("SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'IT-05 injected write failure'")
        except DBAPIError as error:
            errors.append(error.orig.args[0])
            raise

    patch.setattr(repository, method, write_or_fail)
    return errors


def committed_state(observer, event_id):
    registrations = observer.execute(text("""
        SELECT registration_id, user_id, status, registered_at, reviewed_by, reviewed_at, reason, closed_at, closed_result
        FROM registration WHERE event_id = :event_id ORDER BY registration_id
    """), {"event_id": event_id}).mappings().all()
    notifications = observer.execute(text("""
        SELECT notification_id, user_id, title, source_event_key
        FROM notification WHERE event_id = :event_id ORDER BY notification_id
    """), {"event_id": event_id}).mappings().all()
    return registrations, notifications


@pytest.mark.parametrize(("mode", "fault"), [
    pytest.param("AUTO", "registration", id="IT-05.01-auto-registration-write"),
    pytest.param("AUTO", "notification", id="IT-05.02-auto-notification-write"),
    pytest.param("MANUAL", "registration", id="IT-05.03-manual-registration-write"),
    pytest.param("MANUAL", "notification", id="IT-05.04-manual-notification-write"),
])
def test_application_write_failure_rolls_back_registration_and_notifications(app, client, monkeypatch, mode, fault):
    event_id = create_event(client, mode, capacity=1)
    login(client, "zoro")
    path = f"/events/{event_id}/registrations"
    service = app.state.service
    expected = {"AUTO": ("APPROVED", "報名已核准"), "MANUAL": ("PENDING", "已送出報名")}
    expected_status, applicant_notice = expected[mode]

    # Keep the observer checked out so it cannot be reused by the request.
    with app.state.db.engine.connect() as observer:
        assert committed_state(observer, event_id) == ([], [])
        with monkeypatch.context() as patch:
            if fault == "registration":
                errors = inject_write_failure(patch, service.participation, "create_registration",
                                              lambda _id, event, user, *_: event == event_id and user == "zoro")
            else:
                # The first notification reaches MySQL before the second one fails.
                errors = inject_write_failure(patch, service.notices, "create",
                                              lambda _id, _user, event, *_: event == event_id, after=1)
            assert post(client, path, expected=503) == UNAVAILABLE

        assert errors == [MYSQL_SIGNAL_ERROR]
        assert committed_state(observer, event_id) == ([], [])

        result = post(client, path, expected=201)
        assert result["status"] == expected_status
        registrations, notifications = committed_state(observer, event_id)
        assert [(row["registration_id"], row["user_id"], row["status"]) for row in registrations] == [
            (result["id"], "zoro", expected_status),
        ]
        assert sorted((note["user_id"], note["title"], note["source_event_key"]) for note in notifications) == [
            ("luffy", "收到新的報名", result["id"]),
            ("zoro", applicant_notice, result["id"]),
        ]


@pytest.mark.parametrize("fault", [
    pytest.param("review", id="IT-05.05-manual-review-write"),
    pytest.param("notification", id="IT-05.06-manual-review-notification-write"),
])
def test_review_write_failure_preserves_pending_registration_and_notifications(app, client, monkeypatch, fault):
    event_id = create_event(client, "MANUAL", capacity=1)
    login(client, "zoro")
    application = post(client, f"/events/{event_id}/registrations", expected=201)
    assert application["status"] == "PENDING"
    registration_id = application["id"]
    login(client)
    path = f"/registrations/{registration_id}/review"
    decision = {"decision": "APPROVED"}
    service = app.state.service

    with app.state.db.engine.connect() as observer:
        before, original_notifications = committed_state(observer, event_id)
        pending, = before
        assert (pending["registration_id"], pending["status"], pending["reviewed_by"], pending["reviewed_at"]) == (
            registration_id, "PENDING", None, None,
        )
        assert sorted((note["user_id"], note["title"]) for note in original_notifications) == [
            ("luffy", "收到新的報名"), ("zoro", "已送出報名"),
        ]

        with monkeypatch.context() as patch:
            if fault == "review":
                errors = inject_write_failure(patch, service.participation, "record_review",
                                              lambda target, *_: target == registration_id)
            else:
                errors = inject_write_failure(patch, service.notices, "create",
                                              lambda _id, user, event, *_: event == event_id and user == "zoro")
            assert post(client, path, decision, expected=503) == UNAVAILABLE

        assert errors == [MYSQL_SIGNAL_ERROR]
        assert committed_state(observer, event_id) == (before, original_notifications)

        assert post(client, path, decision) == {"status": "APPROVED"}
        registrations, notifications = committed_state(observer, event_id)
        approved, = registrations
        assert (approved["registration_id"], approved["user_id"], approved["status"], approved["reviewed_by"]) == (
            registration_id, "zoro", "APPROVED", "luffy",
        )
        assert approved["registered_at"] == pending["registered_at"]
        assert approved["reviewed_at"] is not None
        for note in original_notifications:
            assert note in notifications
        review_notifications = [note for note in notifications if note not in original_notifications]
        assert [(note["user_id"], note["title"], note["source_event_key"]) for note in review_notifications] == [
            ("zoro", "報名已核准", f"review:{registration_id}"),
        ]


def committed_release_state(observer, event_id):
    registrations, notifications = committed_state(observer, event_id)
    offers = observer.execute(text("""
        SELECT offer_id, registration_id, invitee_id, issued_by, offer_type, status, expires_at, resolved_at
        FROM waitlist_offer WHERE event_id = :event_id ORDER BY offer_id
    """), {"event_id": event_id}).mappings().all()
    audits = observer.execute(text("""
        SELECT log_id, action, actor_id, outcome FROM audit_log
        WHERE target_type = 'EVENT' AND target_id = :event_id ORDER BY log_id
    """), {"event_id": event_id}).mappings().all()
    return registrations, notifications, offers, audits


@contextmanager
def mysql_fault_trigger(engine, name, ddl, **parameters):
    errors = []

    def record_error(context):
        args = context.original_exception.args
        if len(args) == 2 and args[1] == parameters["message"]:
            errors.append(args[0])

    with engine.begin() as connection:
        connection.execute(text(ddl), parameters)
    try:
        event.listen(engine, "handle_error", record_error)
        try:
            yield errors
        finally:
            event.remove(engine, "handle_error", record_error)
    finally:
        # The test releases its observer before the trigger DDL needs a metadata lock.
        with engine.begin() as connection:
            trigger = engine.dialect.identifier_preparer.quote(name)
            connection.exec_driver_sql(f"DROP TRIGGER {trigger}")


@pytest.mark.parametrize("fault_message", [
    pytest.param("IT-14 reservation failed after seat release", id="IT-14.01-seat-release-and-reservation"),
])
def test_reservation_insert_failure_rolls_back_seat_release(app, client, clock, fault_message):
    event_id, seat, first, second = full_event(client)
    travel(client, clock, start_of(app, event_id) - timedelta(days=3))
    path = f"/registrations/{seat}/cancel"
    request = {"confirmed": True}
    engine = app.state.db.engine

    # Fail the real INSERT only after the cancelling request has closed the approved row.
    reservation_failure = """
        CREATE TRIGGER it14_fail_reservation BEFORE INSERT ON waitlist_offer FOR EACH ROW
        BEGIN
            IF NEW.event_id = :event_id AND EXISTS (
                SELECT 1 FROM registration WHERE registration_id = :seat
                AND status = 'CANCELLED' AND closed_result = 'SELF_CANCELLED'
            ) THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = :message;
            END IF;
        END
    """
    with mysql_fault_trigger(engine, "it14_fail_reservation", reservation_failure,
                             event_id=event_id, seat=seat, message=fault_message) as errors:
        with engine.connect() as observer:
            before = committed_release_state(observer, event_id)
            original_registrations, original_notifications, original_offers, original_audits = before
            assert {row["registration_id"]: row["status"] for row in original_registrations} == {
                seat: "APPROVED", first: "WAITLISTED", second: "WAITLISTED",
            }
            assert original_offers == []

            assert post(client, path, request, expected=503) == UNAVAILABLE
            assert errors == [MYSQL_SIGNAL_ERROR]
            assert committed_release_state(observer, event_id) == before

    with engine.connect() as observer:
        assert post(client, path, request) == {"result": "CANCELLED"}
        after = committed_release_state(observer, event_id)
        registrations, notifications, offers, audits = after
        assert {row["registration_id"]: (row["status"], row["closed_result"]) for row in registrations} == {
            seat: ("CANCELLED", "SELF_CANCELLED"), first: ("WAITLISTED", None), second: ("WAITLISTED", None),
        }
        offer, = offers
        assert (offer["registration_id"], offer["invitee_id"], offer["offer_type"], offer["status"]) == (
            first, "nami", "WAITLIST", "OFFERED",
        )
        assert offer["issued_by"] is None and offer["resolved_at"] is None and offer["expires_at"] > clock[0]

        for note in original_notifications:
            assert note in notifications
        assert sorted((row["user_id"], row["title"], row["source_event_key"])
                      for row in notifications if row not in original_notifications) == [
            ("luffy", "參與者已取消報名", f"self-cancel:{seat}"),
            ("nami", "遞補邀請", f"offer:{offer['offer_id']}"),
            ("zoro", "已取消報名", f"self-cancel:{seat}"),
        ]
        for audit in original_audits:
            assert audit in audits
        assert sorted((row["action"], row["actor_id"], row["outcome"])
                      for row in audits if row not in original_audits) == [
            ("AUTO_OFFER", None, "SUCCESS"), ("SELF_CANCEL_REGISTRATION", "zoro", "SUCCESS"),
        ]
        post(client, path, request, expected=409)
        assert committed_release_state(observer, event_id) == after


def committed_check_in(observer, registration_id):
    check_ins = observer.execute(text("""
        SELECT checkin_id, operator_id, method, checked_at
        FROM check_in WHERE registration_id = :registration_id
    """), {"registration_id": registration_id}).mappings().all()
    audits = observer.execute(text("""
        SELECT log_id, actor_id, action, outcome, occurred_at FROM audit_log
        WHERE target_type = 'REGISTRATION' AND target_id = :registration_id ORDER BY log_id
    """), {"registration_id": registration_id}).mappings().all()
    return check_ins, audits


@pytest.mark.parametrize("fault_message", [
    pytest.param("manual check-in audit failed after check-in insert", id="IT-08.01-IT-14.02-manual-check-in-audit"),
])
def test_manual_check_in_audit_failure_rolls_back_check_in(app, client, fault_message):
    event_id, registration_id = registered_event(app, client)
    login(client)
    path = f"/registrations/{registration_id}/check-in"
    engine = app.state.db.engine

    # Observe the manual check-in inside the request transaction before rejecting its audit insert.
    audit_failure = """
        CREATE TRIGGER it14_fail_manual_check_in_audit BEFORE INSERT ON audit_log FOR EACH ROW
        BEGIN
            IF NEW.target_type = 'REGISTRATION' AND NEW.target_id = :registration_id
                AND NEW.action = 'MANUAL_CHECK_IN' AND EXISTS (
                    SELECT 1 FROM check_in WHERE registration_id = :registration_id
                    AND operator_id = NEW.actor_id AND method = 'MANUAL'
                ) THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = :message;
            END IF;
        END
    """
    with mysql_fault_trigger(engine, "it14_fail_manual_check_in_audit", audit_failure,
                             registration_id=registration_id, message=fault_message) as errors:
        with engine.connect() as observer:
            original_state = committed_state(observer, event_id)
            registration, = original_state[0]
            assert (registration["registration_id"], registration["status"]) == (registration_id, "APPROVED")
            assert committed_check_in(observer, registration_id) == ([], [])

            assert post(client, path, expected=503) == UNAVAILABLE
            assert errors == [MYSQL_SIGNAL_ERROR]
            assert committed_check_in(observer, registration_id) == ([], [])
            assert committed_state(observer, event_id) == original_state

    with engine.connect() as observer:
        result = post(client, path)
        committed = committed_check_in(observer, registration_id)
        check_ins, audits = committed
        check_in, = check_ins
        audit, = audits
        assert (check_in["operator_id"], check_in["method"]) == ("luffy", "MANUAL")
        assert (audit["actor_id"], audit["action"], audit["outcome"], audit["occurred_at"]) == (
            "luffy", "MANUAL_CHECK_IN", "SUCCESS", check_in["checked_at"],
        )
        checked_at = int(check_in["checked_at"].replace(tzinfo=TZ).timestamp() * 1000)
        assert result == {"checkedAt": checked_at}

        post(client, path, expected=409)
        login(client, "zoro")
        assert post(client, f"/events/{event_id}/check-in") == {"status": "ALREADY", "checkedAt": checked_at}
        assert committed_check_in(observer, registration_id) == committed
        assert committed_state(observer, event_id) == original_state
