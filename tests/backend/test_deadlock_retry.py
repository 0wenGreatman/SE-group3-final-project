"""ST-04: a MySQL deadlock between event operations is retried instead of reaching the member as HTTP 503."""
from concurrent.futures import ThreadPoolExecutor
import threading
from types import SimpleNamespace

from fastapi.testclient import TestClient
from pymysql.err import OperationalError as MySQLError
import pytest
from sqlalchemy import event as sql_event, text
from sqlalchemy.exc import OperationalError

from app.domain import Problem
from test_api import HEADERS, app, client, create_event, form, fresh_rate_limits, login

OPERATIONS = {
    "save_event": ("token", None, False, "event", 1),
    "apply": ("token", "event"),
    "review": ("token", "registration", "APPROVED", ""),
    "cancel_registration": ("token", "registration", SimpleNamespace(confirmed=True, reason="")),
    "resolve_cancel_request": ("token", "request", SimpleNamespace(decision="APPROVED", note="")),
    "respond_offer": ("token", "offer", True),
    "cancel_event": ("token", "event", SimpleNamespace(confirmed=True, reason="測試原因")),
    "revoke_invitation": ("token", "invitation"),
}


def deadlock():
    return OperationalError("test", {}, MySQLError(1213, "deadlock"))


@pytest.mark.parametrize(("operation", "args"), OPERATIONS.items(), ids=OPERATIONS)
def test_event_operations_retry_a_deadlock(app, monkeypatch, operation, args):
    service, attempts = app.state.service, []

    def deadlock_once(*_, **__):
        attempts.append(1)
        if len(attempts) == 1:
            raise deadlock()
        raise Problem("second attempt reached")

    monkeypatch.setattr(service, "sweep", lambda: 0)
    monkeypatch.setattr(service, "current", deadlock_once)
    with pytest.raises(Problem, match="second attempt reached"):
        getattr(service, operation)(*args)
    assert len(attempts) == 2


def test_sweep_retries_a_deadlock(app, monkeypatch):
    service, attempts = app.state.service, []

    def deadlock_once(conn):
        attempts.append(1)
        if len(attempts) == 1:
            raise deadlock()
        return set()

    monkeypatch.setattr(service, "due_event_ids", deadlock_once)
    assert service.sweep() == 0
    assert len(attempts) == 2


@pytest.fixture
def race(app, client, monkeypatch):
    """Runs a member's request against a host edit that starts while the member's request holds the event.

    The member's request stops just before it notifies the owner, until the edit asks for the event
    (so it already holds the owner's account) or, when it cannot get that far, for `patience` seconds."""
    service, engine = app.state.service, app.state.db.engine
    holding, editing, armed = threading.Event(), threading.Event(), threading.Event()
    deadlocks, edit_threads = [], set()
    create, save = service.notices.create, service.save_event
    patience = 1

    def pause_before_owner_notification(conn, notification_id, user_id, *args):
        if user_id == "luffy" and armed.is_set() and not holding.is_set():
            holding.set()
            editing.wait(patience)
        return create(conn, notification_id, user_id, *args)

    def tracked_save(*args, **kwargs):
        edit_threads.add(threading.get_ident())  # The route runs in a server thread; note which one.
        return save(*args, **kwargs)

    def on_statement(conn, cursor, statement, parameters, context, many):
        if threading.get_ident() in edit_threads and "FROM event " in " ".join(statement.split()) and "FOR UPDATE" in statement:
            editing.set()

    def on_error(context):
        if getattr(context.original_exception, "args", None) and context.original_exception.args[0] == 1213:
            deadlocks.append(1)

    def run(event_id, member, path, body):
        values = {**form(capacity=3), "description": "同時更新的活動介紹。"}
        armed.set()
        with ThreadPoolExecutor(max_workers=2) as pool:
            request = pool.submit(member.post, "/api" + path, json=body)
            assert holding.wait(10)
            edit = pool.submit(client.put, f"/api/events/{event_id}", json={"values": values, "publish": False})
            return request.result(timeout=30), edit.result(timeout=30), len(deadlocks)

    monkeypatch.setattr(service.notices, "create", pause_before_owner_notification)
    monkeypatch.setattr(service, "save_event", tracked_save)
    sql_event.listen(engine, "before_cursor_execute", on_statement)
    sql_event.listen(engine, "handle_error", on_error)
    try:
        yield run
    finally:
        sql_event.remove(engine, "before_cursor_execute", on_statement)
        sql_event.remove(engine, "handle_error", on_error)


def outcome(app, event_id):
    with app.state.db.engine.connect() as conn:
        registrations = conn.execute(text("SELECT user_id, status FROM registration WHERE event_id=:id"), {"id": event_id}).all()
        sources = conn.scalars(text("SELECT source_event_key FROM notification WHERE event_id=:id AND user_id='luffy'"), {"id": event_id}).all()
        saved = conn.execute(text("SELECT capacity, description, version FROM event WHERE event_id=:id"), {"id": event_id}).one()
    assert tuple(saved) == (3, "同時更新的活動介紹。", 2)
    assert len(sources) == len(set(sources)), "the owner must not be notified twice"
    return [tuple(r) for r in registrations], len(sources)


def test_application_and_host_edit_do_not_deadlock(app, client, race):
    event_id = create_event(client)
    with TestClient(app, headers=HEADERS) as member:
        login(member, "zoro")
        applied, edited, deadlocks = race(event_id, member, f"/events/{event_id}/registrations", {})
    assert (applied.status_code, edited.status_code) == (201, 200), (applied.text, edited.text)
    # Retries alone are not enough: with several applicants in line, each one deadlocks with the edit again.
    assert deadlocks == 0
    assert outcome(app, event_id) == ([("zoro", "APPROVED")], 1)


def test_cancellation_and_host_edit_recover_from_a_real_deadlock(app, client, race):
    event_id = create_event(client)
    with TestClient(app, headers=HEADERS) as member:
        login(member, "zoro")
        registered = member.post(f"/api/events/{event_id}/registrations", json={}).json()["id"]
        cancelled, edited, deadlocks = race(event_id, member, f"/registrations/{registered}/cancel", {"confirmed": True})
    assert deadlocks, "the two requests must really deadlock"
    assert (cancelled.status_code, edited.status_code) == (200, 200), (cancelled.text, edited.text)
    assert outcome(app, event_id) == ([("zoro", "CANCELLED")], 2)
