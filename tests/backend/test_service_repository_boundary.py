"""Exercise registration rules and the repository write boundary without MySQL."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import ANY, MagicMock, call

import pytest
from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, create_engine, select

from app.domain import Problem, now
from app.repositories.snapshot import SnapshotRepository
from app.service import Service
from app.services.participation import ParticipationWorkflows
from app.services.snapshot import SnapshotWorkflows


@pytest.fixture
def registration_service(monkeypatch):
    engine = create_engine("sqlite://")
    metadata = MetaData()
    registrations = Table(
        "registration", metadata,
        Column("registration_id", String, primary_key=True), Column("event_id", String),
        Column("user_id", String), Column("invitation_id", String),
        Column("status", String), Column("registered_at", DateTime), Column("closed_result", String),
    )
    Table(
        "invitation", metadata,
        Column("invitation_id", String, primary_key=True), Column("event_id", String),
        Column("invitee_id", String), Column("status", String), Column("responded_at", DateTime),
    )
    Table(
        "waitlist_offer", metadata,
        Column("event_id", String), Column("resolved_at", DateTime),
        Column("expires_at", DateTime),
    )
    notifications = Table(
        "notification", metadata,
        Column("notification_id", String, primary_key=True), Column("user_id", String),
        Column("event_id", String), Column("title", String), Column("body", String),
        Column("source_event_key", String), Column("created_at", DateTime), Column("read_at", DateTime),
    )
    metadata.create_all(engine)
    service = Service(SimpleNamespace(engine=engine, table=metadata.tables.__getitem__), None)
    at = now()
    event = dict(
        event_id="event", owner_id="host", title="Group activity", status="SCHEDULED",
        visibility="PUBLIC", approval_mode="AUTO", capacity=1,
        published_at=at - timedelta(days=1), start_at=at + timedelta(days=1),
        end_at=at + timedelta(days=2), registration_closed_early_at=None,
        registration_start_at=at - timedelta(days=1), registration_end_at=at + timedelta(hours=1),
    )
    monkeypatch.setattr(service, "current", lambda conn, token, **_: dict(user_id=token, display_name=token))
    monkeypatch.setattr(service, "event_locked", lambda conn, event_id: event)
    monkeypatch.setattr(service, "hold_owner_account", lambda conn, event_id: None)
    # Integration tests cover deadline settlement using the full MySQL schema.
    monkeypatch.setattr(service, "settle_event", lambda conn, event: None)
    monkeypatch.setattr(service, "host_ids", lambda conn, event: [event["owner_id"]])
    try:
        yield service, event, registrations, notifications
    finally:
        engine.dispose()


def test_manual_registration_stores_pending_and_notifies_both_parties(registration_service):
    service, event, registrations, notifications = registration_service
    event["approval_mode"] = "MANUAL"
    result = service.apply("member", event["event_id"])

    assert result["status"] == "PENDING"
    with service.db.engine.connect() as conn:
        assert conn.execute(select(registrations.c.registration_id, registrations.c.status)).one() == (
            result["id"], "PENDING",
        )
        deliveries = conn.execute(select(notifications.c.user_id, notifications.c.source_event_key))
        assert set(deliveries.all()) == {("member", result["id"]), ("host", result["id"])}


def test_duplicate_and_full_event_follow_registration_rules(registration_service):
    service, event, _, _ = registration_service
    event_id = event["event_id"]
    assert service.apply("member", event_id)["status"] == "APPROVED"
    with pytest.raises(Problem) as failure:
        service.apply("member", event_id)
    assert failure.value.status == 409
    assert service.apply("second-member", event_id)["status"] == "WAITLISTED"


def test_second_notification_failure_rolls_back_both_writes(registration_service, monkeypatch):
    service, event, registrations, notifications = registration_service
    original_notify = service.notify

    def fail_for_host(conn, user_id, *args):
        if user_id == event["owner_id"]:
            raise RuntimeError("notification write failed")
        original_notify(conn, user_id, *args)

    monkeypatch.setattr(service, "notify", fail_for_host)
    with pytest.raises(RuntimeError, match="notification write failed"):
        service.apply("member", event["event_id"])

    with service.db.engine.connect() as conn:
        assert conn.execute(select(registrations)).first() is None
        assert conn.execute(select(notifications)).first() is None


def test_only_the_invited_account_can_use_an_accepted_invitation(registration_service):
    service, event, registrations, _ = registration_service
    event["visibility"] = "INVITATION_ONLY"
    event["capacity"] = None
    invitations = registrations.metadata.tables["invitation"]
    with service.db.engine.begin() as conn:
        conn.execute(invitations.insert().values(
            invitation_id="invite", event_id=event["event_id"], invitee_id="member", status="ACCEPTED",
        ))
    with pytest.raises(Problem) as failure:
        service.apply("other-member", event["event_id"])
    assert failure.value.status == 404

    result = service.apply("member", event["event_id"])
    assert result["status"] == "APPROVED"
    with service.db.engine.connect() as conn:
        assert conn.scalar(select(registrations.c.invitation_id)) == "invite"


def test_invalid_room_attempt_commits_before_returning_error(monkeypatch):
    engine = create_engine("sqlite://")
    metadata = MetaData()
    for table in ("event", "room_code", "room_access"):
        Table(table, metadata, Column("unused", String))
    attempts = Table(
        "api_rolling_attempt", metadata,
        Column("attempt_id", Integer, primary_key=True), Column("gate_key", String),
        Column("occurred_at", DateTime),
    )
    gate = Table(
        "api_rolling_gate", metadata,
        Column("gate_key", String, primary_key=True), Column("blocked_until", DateTime),
    )
    metadata.create_all(engine)
    service = Service(SimpleNamespace(engine=engine, table=metadata.tables.__getitem__), None)
    at = now()
    monkeypatch.setattr("app.service.now", lambda: at)
    monkeypatch.setattr(service, "current", lambda conn, token, **_: dict(user_id="member"))
    monkeypatch.setattr(service, "cleanup_gates", lambda: None)

    def read_gate(conn, key):
        return key, conn.scalar(select(gate.c.blocked_until).where(gate.c.gate_key == key))

    monkeypatch.setattr(service, "gate", read_gate)
    try:
        with engine.begin() as conn:
            conn.execute(gate.insert().values(gate_key="room:member"))
        for expected in (404, 404, 404, 404, 404, 429):
            with pytest.raises(Problem) as failure:
                service.verify_room("session", "")
            assert failure.value.status == expected
        with engine.connect() as conn:
            assert conn.scalars(select(attempts.c.occurred_at)).all() == [at] * 5
            assert conn.scalar(select(gate.c.blocked_until)) == at + timedelta(seconds=300)
    finally:
        engine.dispose()


def test_snapshot_query_keeps_drafts_and_restricted_events_scoped():
    engine = create_engine("sqlite://")
    metadata = MetaData()
    events = Table(
        "event", metadata,
        Column("event_id", String, primary_key=True), Column("visibility", String),
        Column("status", String), Column("published_at", DateTime), Column("deleted_at", DateTime),
    )
    registrations = Table("registration", metadata, Column("registration_id", String, primary_key=True),
                          Column("event_id", String), Column("status", String))
    categories = Table("event_category", metadata, Column("event_id", String, primary_key=True),
                       Column("category_id", String, primary_key=True))
    metadata.create_all(engine)
    at = now()
    repo = SnapshotRepository(metadata.tables.__getitem__)
    try:
        with engine.begin() as conn:
            conn.execute(events.insert(), [
                dict(event_id="public", visibility="PUBLIC", status="SCHEDULED", published_at=at, deleted_at=None),
                dict(event_id="private", visibility="PRIVATE_ROOM", status="SCHEDULED", published_at=at, deleted_at=None),
                dict(event_id="draft", visibility="PUBLIC", status="DRAFT", published_at=None, deleted_at=None),
                dict(event_id="taken-down", visibility="PUBLIC", status="TAKEN_DOWN", published_at=at, deleted_at=None),
                dict(event_id="deleted", visibility="PUBLIC", status="DRAFT", published_at=None, deleted_at=at),
            ])
            conn.execute(registrations.insert(), [
                dict(registration_id="a", event_id="public", status="APPROVED"),
                dict(registration_id="b", event_id="public", status="APPROVED"),
                dict(registration_id="c", event_id="public", status="WAITLISTED"),
                dict(registration_id="d", event_id="private", status="APPROVED"),
            ])
            conn.execute(categories.insert(), [dict(event_id="public", category_id="CAT-002"),
                                               dict(event_id="public", category_id="CAT-001")])
            public_rows = repo.visible_events(conn, set(), set())
            member_rows = repo.visible_events(conn, {"private"}, {"draft", "deleted"})
        assert {row["event_id"] for row in public_rows} == {"public"}
        assert {row["event_id"] for row in member_rows} == {"public", "private", "draft"}
        totals = {row["event_id"]: (row["approved_count"], row["category_ids"]) for row in member_rows}
        assert totals["private"] == (1, None) and totals["draft"] == (0, None)
        assert totals["public"][0] == 2 and sorted(totals["public"][1].split(",")) == ["CAT-001", "CAT-002"]
    finally:
        engine.dispose()


def test_marking_a_notice_read_leaves_other_notices_unread(registration_service):
    service, event, registrations, notifications = registration_service
    event["visibility"] = "INVITATION_ONLY"
    invitations = registrations.metadata.tables["invitation"]
    with service.db.engine.begin() as conn:
        conn.execute(invitations.insert().values(
            invitation_id="first", event_id="event", invitee_id="member", status="ISSUED",
        ))
        service.notify(conn, "member", "event", "Invitation", "", "invitation:first")
        service.notify(conn, "member", "event", "Invitation", "", "invitation:second")
        service.notify(conn, "member", "event", "Other notice", "", "other")

    service.respond_invitation("member", "first", "ACCEPTED")
    unread = select(notifications.c.notification_id, notifications.c.source_event_key).where(
        notifications.c.read_at.is_(None),
    )
    with service.db.engine.connect() as conn:
        unread_ids = {source: notice_id for notice_id, source in conn.execute(unread)}
        assert set(unread_ids) == {"invitation:second", "other"}
    service.mark_read("member", unread_ids["invitation:second"])
    with service.db.engine.connect() as conn:
        assert conn.execute(unread).one() == (unread_ids["other"], "other")


def test_reserved_seats_count_toward_the_waitlist_threshold(monkeypatch):
    workflow = ParticipationWorkflows()
    monkeypatch.setattr(workflow, "approved_count", lambda conn, event_id: 2)
    monkeypatch.setattr(workflow, "reserved_count", lambda conn, event_id: 1)

    assert workflow.seat_status(None, {"event_id": "event", "capacity": 3}) == "WAITLISTED"
    assert workflow.seat_status(None, {"event_id": "event", "capacity": 4}) == "APPROVED"


def test_snapshot_sweeps_before_opening_one_repeatable_read_transaction():
    operations = MagicMock()
    connection = operations.engine.connect.return_value.__enter__.return_value
    workflow = SnapshotWorkflows()
    workflow.db = SimpleNamespace(engine=operations.engine)
    workflow.sweep = operations.sweep
    workflow._snapshot = operations.read_snapshot

    assert workflow.snapshot("session") is operations.read_snapshot.return_value
    assert operations.mock_calls == [
        call.engine.connect(),
        call.engine.connect().__enter__(),
        call.sweep(connection),
        call.engine.connect().__enter__().execution_options(isolation_level="REPEATABLE READ"),
        call.engine.connect().__enter__().begin(),
        call.engine.connect().__enter__().begin().__enter__(),
        call.read_snapshot(connection, "session", ANY),
        call.engine.connect().__enter__().begin().__exit__(None, None, None),
        call.engine.connect().__exit__(None, None, None),
    ]
