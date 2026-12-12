"""PF-01: /api/state is encoded off the event loop, timed by stage, and still returns the same rows."""
from datetime import datetime
from decimal import Decimal
import json

from fastapi.encoders import jsonable_encoder
from sqlalchemy import and_, func, or_, select, text

from app.main import StateResponse
from app.repositories.snapshot import SnapshotRepository
from test_api import app, client, create_event, form, fresh_rate_limits, login, post
from test_registrations import add_cohost, cancel, full_event, registered


def test_state_response_encodes_like_fastapi():
    content = {"n": 1, "text": "活動", "none": None, "ok": True, "rows": [{"id": "a"}], "pair": ("a", "b"),
               "when": datetime(2026, 12, 12, 9, 30), "amount": Decimal("1.5")}
    assert json.loads(StateResponse(content).body) == jsonable_encoder(content)


def test_state_reports_each_stage_and_encodes_like_fastapi(app, client):
    login(client)
    response = client.get("/api/state")
    assert response.status_code == 200
    timings = dict(part.split(";dur=") for part in response.headers["server-timing"].split(", "))
    assert list(timings) == ["pool", "sweep", "sql", "build", "json"]
    assert all(float(ms) >= 0 for ms in timings.values())
    content = app.state.service.snapshot(client.cookies.get("joinpal_session"))
    assert json.loads(StateResponse(content).body) == jsonable_encoder(content)


class OriginalQueries(SnapshotRepository):
    """The lookups as they were before they stopped passing every visible event ID to MySQL."""

    def visible_events(self, conn, rooms, listed):
        """Plain event rows, with the approved counts and category links that used to be separate queries."""
        events, regs, cats = self.table("event"), self.table("registration"), self.table("event_category")
        rows = conn.execute(select(events).where(self.visible(rooms, listed))).mappings().all()
        ids = [row["event_id"] for row in rows]
        counts = dict(conn.execute(select(regs.c.event_id, func.count()).where(
            regs.c.event_id.in_(ids), regs.c.status == "APPROVED").group_by(regs.c.event_id)).all())
        links = conn.execute(select(cats).where(cats.c.event_id.in_(ids))).mappings().all()
        return [{**row, "approved_count": counts.get(row["event_id"], 0),
                 "category_ids": ",".join(c["category_id"] for c in links if c["event_id"] == row["event_id"]) or None}
                for row in rows]

    def visible_ids(self, conn, rooms, listed):
        return [e["event_id"] for e in self.visible_events(conn, rooms, listed)]

    def visible_registrations(self, conn, event_ids, user_id, managed):
        regs = self.table("registration")
        return conn.execute(select(regs).where(regs.c.event_id.in_(event_ids), or_(
            regs.c.user_id == user_id, regs.c.event_id.in_(managed)))).mappings().all()

    def visible_waitlist_offers(self, conn, event_ids, user_id, managed):
        offers = self.table("waitlist_offer")
        return conn.execute(select(offers).where(offers.c.event_id.in_(event_ids), or_(
            offers.c.invitee_id == user_id, offers.c.event_id.in_(managed)))).mappings().all()

    def favorite_event_ids(self, conn, user_id, favoritable):
        favorites = self.table("favorite")
        return set(conn.scalars(select(favorites.c.event_id).where(
            favorites.c.user_id == user_id, favorites.c.event_id.in_(favoritable))))

    def registrations_on_hidden_events(self, conn, user_id, visible_ids, revoked_ids):
        regs, events = self.table("registration"), self.table("event")
        taken_down = events.c.status == "TAKEN_DOWN"
        return conn.execute(select(regs.c.registration_id, regs.c.event_id, regs.c.user_id, regs.c.status, regs.c.registered_at,
                                   regs.c.closed_at, regs.c.closed_result, taken_down.label("taken_down"))
                            .join(events, events.c.event_id == regs.c.event_id).where(
            regs.c.user_id == user_id, regs.c.event_id.not_in(visible_ids), events.c.deleted_at.is_(None),
            or_(and_(taken_down, regs.c.status == "APPROVED"), and_(~taken_down, regs.c.event_id.in_(revoked_ids))),
        ).order_by(regs.c.registered_at, regs.c.registration_id)).mappings().all()

    def organizer_links(self, conn, rooms, listed):
        orgs = self.table("event_organizer")
        return conn.execute(select(orgs).where(orgs.c.event_id.in_(self.visible_ids(conn, rooms, listed)),
                                               orgs.c.removed_at.is_(None))).mappings().all()

    def waiting_registrations(self, conn, rooms, listed):
        regs = self.table("registration")
        return conn.execute(select(regs.c.registration_id, regs.c.event_id).where(
            regs.c.event_id.in_(self.visible_ids(conn, rooms, listed)), regs.c.status == "WAITLISTED")
            .order_by(regs.c.registered_at, regs.c.registration_id)).all()


def comparable(state):
    """The snapshot without its clock; rows sorted by ID, since these lists never had a defined order."""
    state = {key: value for key, value in state.items() if key != "serverTime"}
    for key in ("registrations", "offers"):
        state[key] = sorted(state[key], key=lambda row: row["id"])
    state["events"] = sorted(({**e, "cohostIds": sorted(e["cohostIds"])} for e in state["events"]), key=lambda e: e["id"])
    return state


def test_snapshot_matches_the_original_queries_for_every_member(app, client, monkeypatch):
    # luffy hosts a full event (zoro seated, nami and sanji waiting); zoro hosts one that luffy joins, with nami and,
    # since joining, luffy as co-hosts;
    # sanji keeps an approved registration on an event that was taken down; nami favorites zoro's event.
    hosted, seat, _, _ = full_event(client)
    login(client, "zoro")
    joined = post(client, "/events", {"values": {**form(), "categories": ["CAT-006", "CAT-002"]}, "publish": True}, 201)["id"]
    registered(client, joined, "luffy")
    add_cohost(app, joined, "nami")
    add_cohost(app, joined, "luffy")  # A co-host with their own registration on the event.
    taken_down = create_event(client)
    registered(client, taken_down, "sanji")
    login(client, "zoro")
    cancel(client, seat)  # Frees the seat: nami gets an offer.
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET status='TAKEN_DOWN' WHERE event_id=:id"), {"id": taken_down})
        conn.execute(text("INSERT INTO favorite (user_id, event_id, created_at) VALUES ('nami', :id, NOW())"), {"id": joined})
        assert conn.scalar(text("SELECT COUNT(*) FROM waitlist_offer WHERE event_id=:id"), {"id": hosted}) == 1
    service = app.state.service
    for who in ("luffy", "zoro", "nami", "sanji"):
        login(client, who)
        session = client.cookies.get("joinpal_session")
        current = service.snapshot(session)
        with monkeypatch.context() as patch:
            patch.setattr(service, "snapshots", OriginalQueries(service.t))
            original = service.snapshot(session)
        assert comparable(current) == comparable(original), who
    # The scenario reaches every changed lookup.
    assert any(row["eventId"] == taken_down for row in current["registrations"])  # sanji's hidden history
    login(client, "nami")
    state = client.get("/api/state").json()
    assert next(e for e in state["events"] if e["id"] == joined)["isFavorite"]
    assert sorted(next(e for e in state["events"] if e["id"] == joined)["cohostIds"]) == ["luffy", "nami"]
    # Categories keep the order the separate category query returned: by ID, the primary key.
    with app.state.db.engine.connect() as conn:
        listed = list(conn.scalars(text("SELECT category_id FROM event_category WHERE event_id=:id"), {"id": joined}))
    assert next(e for e in state["events"] if e["id"] == joined)["categories"] == listed == ["CAT-002", "CAT-006"]
    assert any(o["eventId"] == hosted for o in state["offers"])
    assert any(r["eventId"] == hosted and r["rank"] == 1 for r in state["registrations"] if r["userId"] == "nami")



def test_snapshot_reads_rows_stored_with_another_case_of_the_event_id(app, client):
    # MySQL matches IDs without regard to case, so these requests succeed and their rows keep the URL's spelling.
    full = create_event(client, capacity=1)  # luffy hosts all three events
    seat = registered(client, full.upper(), "zoro")
    assert client.put(f"/api/events/{full.upper()}/favorite").status_code == 200
    first = registered(client, full, "nami")
    second = registered(client, full.upper(), "sanji")
    cohosted = create_event(client)
    add_cohost(app, cohosted.upper(), "zoro")
    joined = registered(client, cohosted, "nami")
    taken_down = create_event(client)
    hidden = registered(client, taken_down.upper(), "sanji")
    with app.state.db.engine.begin() as conn:
        # Same-second registrations tie-break on ID; spread them so the queue order is explicit.
        for offset, rid in enumerate((seat, first, second)):
            conn.execute(text("UPDATE registration SET registered_at = registered_at - INTERVAL :s SECOND WHERE registration_id=:id"),
                         {"s": 10 - offset, "id": rid})
        stored = dict(conn.execute(text("SELECT registration_id, event_id FROM registration WHERE registration_id IN (:a, :b, :c)"),
                                   {"a": seat, "b": second, "c": hidden}).all())
        assert stored == {seat: full.upper(), second: full.upper(), hidden: taken_down.upper()}
        conn.execute(text("UPDATE event SET status='TAKEN_DOWN' WHERE event_id=:id"), {"id": taken_down})

    def state_of(who):
        login(client, who)
        return client.get("/api/state").json()

    zoro = state_of("zoro")
    assert [r["eventId"] for r in zoro["registrations"] if r["id"] == seat] == [full]
    assert next(e for e in zoro["events"] if e["id"] == full)["isFavorite"]
    managed = next(e for e in zoro["events"] if e["id"] == cohosted)  # Co-host through the other spelling.
    assert managed["cohostIds"] == ["zoro"] and managed["version"] is not None
    assert [r["id"] for r in zoro["registrations"] if r["eventId"] == cohosted] == [joined]
    sanji = state_of("sanji")
    assert [(r["eventId"], r["rank"]) for r in sanji["registrations"] if r["id"] == second] == [(full, 2)]
    assert [r["eventId"] for r in sanji["registrations"] if r["id"] == hidden] == [taken_down]
    login(client, "zoro")
    cancel(client, seat)  # Frees the seat: nami, first in line, gets an offer.
    assert [o["eventId"] for o in state_of("nami")["offers"] if o["registrationId"] == first] == [full]
