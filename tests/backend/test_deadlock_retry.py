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


def test_application_and_host_edit_survive_a_real_deadlock(app, client, monkeypatch):
    """The application holds the event and needs the owner's account for its notification foreign key;
    the edit holds the owner's account and needs the event."""
    event_id = create_event(client, capacity=1)
    service, engine = app.state.service, app.state.db.engine
    applying, editing = threading.Event(), threading.Event()
    deadlocks, edit_thread = [], []
    create_notification = service.notices.create

    def pause_before_owner_notification(conn, notification_id, user_id, *args):
        if user_id == "luffy" and not applying.is_set():
            applying.set()
            # Go on only once the edit, which already locked the owner, asks for the event.
            assert editing.wait(10)
        return create_notification(conn, notification_id, user_id, *args)

    def on_statement(conn, cursor, statement, parameters, context, many):
        if threading.get_ident() in edit_thread and "FROM event " in " ".join(statement.split()) and "FOR UPDATE" in statement:
            editing.set()

    def on_error(context):
        if getattr(context.original_exception, "args", None) and context.original_exception.args[0] == 1213:
            deadlocks.append(1)

    save = service.save_event

    def tracked_save(*args, **kwargs):
        # The route runs in a server thread, so note which one it is.
        edit_thread.append(threading.get_ident())
        return save(*args, **kwargs)

    monkeypatch.setattr(service.notices, "create", pause_before_owner_notification)
    monkeypatch.setattr(service, "save_event", tracked_save)
    sql_event.listen(engine, "before_cursor_execute", on_statement)
    sql_event.listen(engine, "handle_error", on_error)
    try:
        with TestClient(app, headers=HEADERS) as member, ThreadPoolExecutor(max_workers=2) as pool:
            login(member, "zoro")
            apply = pool.submit(member.post, f"/api/events/{event_id}/registrations", json={})
            try:
                assert applying.wait(10)
                edit = pool.submit(client.put, f"/api/events/{event_id}",
                                   json={"values": {**form(capacity=2), "description": "同時更新的活動介紹。"}, "publish": False})
                edited = edit.result(timeout=30)
            finally:
                editing.set()
            applied = apply.result(timeout=30)
    finally:
        sql_event.remove(engine, "before_cursor_execute", on_statement)
        sql_event.remove(engine, "handle_error", on_error)

    assert deadlocks, "the two requests must really deadlock"
    assert (applied.status_code, edited.status_code) == (201, 200), (applied.text, edited.text)
    # Retrying leaves one registration, one notification per recipient and one edit.
    with engine.connect() as conn:
        registrations = conn.execute(text("SELECT user_id, status FROM registration WHERE event_id=:id"), {"id": event_id}).all()
        notified = conn.scalars(text("SELECT user_id FROM notification WHERE event_id=:id ORDER BY user_id"), {"id": event_id}).all()
        saved = conn.execute(text("SELECT capacity, description, version FROM event WHERE event_id=:id"), {"id": event_id}).one()
    assert [tuple(r) for r in registrations] == [("zoro", "APPROVED")]
    assert notified == ["luffy", "zoro"]
    assert tuple(saved) == (2, "同時更新的活動介紹。", 2)
