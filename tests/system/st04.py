"""ST-04 registration, waitlist and capacity races through real HTTP."""

import asyncio
from datetime import datetime, timedelta, timezone
import time

from sqlalchemy import text

from app.service import uid


class Race:
    def __init__(self, fixture, client, users, name, capacity=1, mode="AUTO", start=None):
        self.fixture, self.client, self.users = fixture, client, users
        self.name = name
        self.event = fixture.event(users[0], f"ST-04 {name}", capacity, mode, start)
        self.samples = []
        self.deadlocks = None

    def registration(self, user, status, order):
        rid = uid()
        self.fixture.insert("registration", dict(registration_id=rid, event_id=self.event, user_id=user.id,
                            status=status, registered_at=self.fixture.at - timedelta(hours=18) + timedelta(minutes=order)))
        return rid

    def offer(self, user, registration, deadline):
        with self.fixture.db.engine.begin() as conn:
            event = self.fixture.service.event_locked(conn, self.event)
            offer = self.fixture.service.issue_offer(conn, event, user.id, registration, None, "WAITLIST", deadline)
            table = self.fixture.db.table("waitlist_offer")
            conn.execute(table.update().where(table.c.offer_id == offer)
                         .values(issued_at=deadline - timedelta(hours=12)))
        return offer

    def deadline(self):
        if getattr(self.fixture, "live_clock", False):
            return self.fixture.rows("SELECT CURRENT_TIMESTAMP AS clock")[0]["clock"] + timedelta(seconds=8)
        return self.fixture.at + timedelta(minutes=10)

    async def clock(self, at):
        self.at = at
        if getattr(self.fixture, "live_clock", False):
            current = self.fixture.rows("SELECT CURRENT_TIMESTAMP(6) AS clock")[0]["clock"]
            await asyncio.sleep(max(0.0, (at - current).total_seconds() + 0.04))
            return
        clock = self.fixture.output / "st04-clock.txt"
        temp = clock.with_suffix(".tmp")
        temp.write_text(at.isoformat(), encoding="ascii")
        temp.replace(clock)

    def snapshot(self):
        data = self.fixture.event_evidence(self.event)
        data["cancellations"] = self.fixture.rows(
            "SELECT c.request_id, c.registration_id, c.status, c.deadline_at, c.resolved_at, c.resolved_by "
            "FROM cancellation_request c JOIN registration r USING (registration_id) WHERE r.event_id=:id",
            id=self.event)
        data["audit"] = self.fixture.rows(
            "SELECT actor_id, action, outcome, occurred_at FROM audit_log WHERE target_id=:id ORDER BY occurred_at, log_id",
            id=self.event)
        return data

    async def run(self, calls):
        metric = "SELECT COUNT, STATUS FROM information_schema.INNODB_METRICS WHERE NAME='lock_deadlocks'"
        before = self.fixture.rows(metric)
        # Holding this event row while clients send proves actual overlap instead
        # of just checking that tasks were scheduled at the same time.
        with self.fixture.db.engine.begin() as lock:
            lock.execute(text("SELECT event_id FROM event WHERE event_id=:id FOR UPDATE"), {"id": self.event})
            start = time.monotonic() + 0.1
            pending = asyncio.gather(*(
                self.fixture.request(self.client, f"{self.name}/{label}", method, path, user=user,
                                     payload=payload, scheduled=start, timeout=10,
                                     validate=lambda code, body: code in {200, 201, 400, 404, 409})
                for label, method, path, user, payload in calls
            ))
            await asyncio.sleep(0.3)
        self.samples = [sample for sample, _ in await pending]
        after = self.fixture.rows(metric)
        if before and after:
            self.deadlocks = {"before": before[0]["COUNT"], "after": after[0]["COUNT"], "status": after[0]["STATUS"]}
        return {sample["operation"].split("/")[-1]: sample for sample in self.samples}

    def finish(self, before, **checks):
        after = self.snapshot()
        capacity = after["event"][0]["capacity"]
        active = [r for r in after["registrations"] if r["closed_result"] is None
                  and r["status"] in {"APPROVED", "WAITLISTED", "PENDING"}]
        reserved = [o for o in after["offers"] if o["status"] == "OFFERED" and o["expires_at"] > self.at]
        notes = {(n["source_event_key"], n["user_id"]) for n in after["notifications"]}
        checks.update(capacity=sum(r["status"] == "APPROVED" for r in active) + len(reserved) <= capacity,
                      unique_registrations=len(active) == len({r["user_id"] for r in active}),
                      unique_reservations=len(reserved) == len({o["invitee_id"] for o in reserved}),
                      unique_notifications=len(notes) == len(after["notifications"]))
        if self.samples:
            contending = [sample for sample in self.samples if sample["http"] != 404]
            first = min((sample["finished"] for sample in contending if sample["http"] is not None), default=0)
            checks.update(http=all(sample["outcome"] == "ok" for sample in self.samples),
                          overlap=bool(contending) and all(sample["sent"] is not None and sample["sent"] < first
                                                          for sample in contending))
        return self.name, dict(clock=self.at, before=before, after=after, checks=checks,
                               innodb_deadlocks=self.deadlocks)


def status(sample):
    return sample["http"], sample["response"].get("status", sample["response"].get("result"))


def added_notes(before, after):
    original = {(n["source_event_key"], n["user_id"]) for n in before["notifications"]}
    actual = {(n["source_event_key"], n["user_id"]) for n in after["notifications"]}
    return actual - original


def offer_notes(offers):
    return {(f"offer:{offer['offer_id']}", offer["invitee_id"]) for offer in offers}


async def duplicate_cancel(fixture, client, users):
    owner, applicant, first, second, outsider = users
    race = Race(fixture, client, users, "duplicate-cancel")
    await race.clock(fixture.at)
    approved = race.registration(applicant, "APPROVED", 0)
    race.registration(first, "WAITLISTED", 1)
    race.registration(second, "WAITLISTED", 2)
    before = race.snapshot()
    path = f"/api/registrations/{approved}/cancel"
    samples = await race.run([(name, "POST", path, user, {"confirmed": True})
                              for name, user in (("cancel", applicant), ("duplicate", applicant), ("outsider", outsider))])
    after = race.snapshot()
    row = next(r for r in after["registrations"] if r["registration_id"] == approved)
    return race.finish(before,
        responses={status(samples["cancel"]), status(samples["duplicate"])} == {(200, "CANCELLED"), (409, None)}
                  and status(samples["outsider"]) == (404, None),
        cancel_once=(row["status"], row["closed_result"]) == ("CANCELLED", "SELF_CANCELLED")
                    and sum(a["action"] == "SELF_CANCEL_REGISTRATION" for a in after["audit"]) == 1,
        fifo=[(o["invitee_id"], o["status"]) for o in after["offers"]] == [(first.id, "OFFERED")],
        notifications=added_notes(before, after) == offer_notes(after["offers"]) | {
            (f"self-cancel:{approved}", applicant.id), (f"self-cancel:{approved}", owner.id)})


async def offer_boundary(fixture, client, users, offset, *, worker_only=False):
    owner, offered, first, second, outsider = users
    name = "worker-only" if worker_only else f"offer-{offset:+}"
    race = Race(fixture, client, users, name)
    deadline = race.deadline()
    await race.clock(fixture.at)
    old = race.registration(offered, "WAITLISTED", 0)
    race.registration(first, "WAITLISTED", 1)
    race.registration(second, "WAITLISTED", 2)
    offer = race.offer(offered, old, deadline)
    before = race.snapshot()
    await race.clock(deadline + timedelta(seconds=offset))
    if worker_only:
        until = time.monotonic() + 9
        while time.monotonic() < until:
            [row] = fixture.rows("SELECT status FROM waitlist_offer WHERE offer_id=:id", id=offer)
            if row["status"] == "EXPIRED":
                break
            await asyncio.sleep(0.15)
        samples = {}
    else:
        samples = await race.run(
            [("accept", "POST", f"/api/offers/{offer}/accept", offered, None),
             ("decline", "POST", f"/api/offers/{offer}/decline", offered, None),
             ("outsider", "POST", f"/api/offers/{offer}/accept", outsider, None)])
    after = race.snapshot()
    terminal = next(o for o in after["offers"] if o["offer_id"] == offer)
    old_registration = next(r for r in after["registrations"] if r["registration_id"] == old)
    promoted = [o for o in after["offers"] if o["offer_id"] != offer]
    outcome = terminal["status"]
    if offset < 0:
        expected = {(200, outcome), (409, None)}
        responses = outcome in {"ACCEPTED", "DECLINED"} and {
            status(samples["accept"]), status(samples["decline"])} == expected
        resolution = race.at
    else:
        responses = worker_only or {status(samples["accept"]), status(samples["decline"])} == {(409, None)}
        responses &= outcome == "EXPIRED"
        resolution = deadline
    if outcome == "ACCEPTED":
        expected_row = ("APPROVED", None)
        notes = {(f"offer-accepted:{offer}", user.id) for user in (offered, owner)}
    else:
        expected_row = ("CANCELLED", {"DECLINED": "OFFER_DECLINED", "EXPIRED": "OFFER_EXPIRED"}.get(outcome))
        notes = {(f"offer-expired:{offer}", offered.id)} if outcome == "EXPIRED" else set()
    return race.finish(before, responses=responses and (worker_only or status(samples["outsider"]) == (404, None)),
        single_resolution=terminal["resolved_at"] == resolution
                          and (old_registration["status"], old_registration["closed_result"]) == expected_row,
        fifo=[(o["invitee_id"], o["status"]) for o in promoted] == (
            [] if outcome == "ACCEPTED" else [(first.id, "OFFERED")]),
        notifications=added_notes(before, after) == notes | offer_notes(promoted))


async def cancel_boundary(fixture, client, users, offset):
    owner, approved, first, second, outsider = users
    race = Race(fixture, client, users, f"cancel-review-{offset:+}", start=fixture.at + timedelta(hours=36))
    deadline = race.deadline()
    await race.clock(fixture.at)
    rid = race.registration(approved, "APPROVED", 0)
    race.registration(first, "WAITLISTED", 1)
    race.registration(second, "WAITLISTED", 2)
    request = uid()
    fixture.insert("cancellation_request", dict(request_id=request, registration_id=rid, status="PENDING",
                   requested_at=deadline - timedelta(hours=12), deadline_at=deadline,
                   request_reason="QA cancellation"))
    before = race.snapshot()
    await race.clock(deadline + timedelta(seconds=offset))
    path = f"/api/cancellation-requests/{request}/review"
    samples = await race.run([(name, "POST", path, user, {"decision": decision, "note": "QA decision"})
                             for name, user, decision in (("approve", owner, "APPROVED"),
                             ("reject", owner, "REJECTED"), ("outsider", outsider, "APPROVED"))])
    after = race.snapshot()
    [row] = after["cancellations"]
    registration = next(r for r in after["registrations"] if r["registration_id"] == rid)
    outcome = row["status"]
    if offset < 0:
        responses = outcome in {"APPROVED", "REJECTED"} and {
            status(samples["approve"]), status(samples["reject"])} == {(200, outcome), (409, None)}
        resolution, actor = race.at, owner.id
    else:
        responses = outcome == "AUTO_APPROVED" and {
            status(samples["approve"]), status(samples["reject"])} == {(409, None)}
        resolution, actor = deadline, None
    expected_registration = {"APPROVED": ("CANCELLED", "CANCEL_APPROVED"),
                             "AUTO_APPROVED": ("CANCELLED", "CANCEL_AUTO_APPROVED"),
                             "REJECTED": ("APPROVED", None)}.get(outcome)
    return race.finish(before, responses=responses and status(samples["outsider"]) == (404, None),
        single_resolution=(row["resolved_at"], row["resolved_by"]) == (resolution, actor)
                          and (registration["status"], registration["closed_result"]) == expected_registration
                          and sum(a["action"].startswith("CANCEL_REQUEST_") for a in after["audit"]) == 1,
        fifo=[(o["invitee_id"], o["status"]) for o in after["offers"]] == (
             [] if outcome == "REJECTED" else [(first.id, "OFFERED")]),
        notifications=added_notes(before, after) == offer_notes(after["offers"]) | {
            (f"cancel-result:{request}", approved.id)})


async def capacity_race(fixture, client, users, operation, mode):
    owner, held, first, second, newcomer, approved = users
    name = f"capacity-{operation}-{mode.lower()}"
    race = Race(fixture, client, users, name, capacity=2, mode=mode)
    await race.clock(fixture.at)
    deadline = race.deadline()
    race.registration(approved, "APPROVED", 0)
    old = race.registration(held, "WAITLISTED", 1)
    race.registration(first, "WAITLISTED", 2)
    race.registration(second, "WAITLISTED", 3)
    old_offer = race.offer(held, old, deadline)
    if mode == "MANUAL":
        rid = race.registration(newcomer, "PENDING", 4)
        action = ("review", "POST", f"/api/registrations/{rid}/review", owner, {"decision": "APPROVED"})
    else:
        action = ("apply", "POST", f"/api/events/{race.event}/registrations", newcomer, None)
    [event] = fixture.rows("SELECT * FROM event WHERE event_id=:id", id=race.event)
    when = lambda key: event[key].strftime("%Y-%m-%dT%H:%M")
    target = 3 if operation == "increase" else 1
    values = dict(title=event["title"], description=event["description"], region=event["region"],
                  location=event["location"], type=event["event_type"], approvalMode=mode, categories=["CAT-006"],
                  capacity=target, visibility="PUBLIC", startAt=when("start_at"), endAt=when("end_at"),
                  regStartAt=when("registration_start_at"), regEndAt=when("registration_end_at"))
    before = race.snapshot()
    await race.clock(deadline)
    samples = await race.run([action, ("edit", "PUT", f"/api/events/{race.event}", owner,
                              {"values": values, "version": event["version"]})])
    after = race.snapshot()
    new_offers = [o for o in after["offers"] if o["offer_id"] != old_offer]
    own = [r for r in after["registrations"] if r["user_id"] == newcomer.id]
    expected_users = {first.id, second.id} if target == 3 else {first.id}
    approval_note = (f"review:{own[0]['registration_id']}", newcomer.id) if mode == "MANUAL" and own else None
    if mode == "AUTO" and own:
        write_notes = {(own[0]["registration_id"], user.id) for user in (newcomer, owner)}
    else:
        write_notes = {approval_note} if approval_note else set()
    return race.finish(before,
        newcomer=status(samples[action[0]]) == (200 if mode == "MANUAL" else 201, "WAITLISTED")
                 and len(own) == 1 and own[0]["status"] == "WAITLISTED",
        capacity_edit=samples["edit"]["http"] == (200 if target == 3 else 400)
                      and after["event"][0]["capacity"] == (3 if target == 3 else 2)
                      and after["event"][0]["version"] == event["version"] + (target == 3),
        expired=any(o["offer_id"] == old_offer and o["status"] == "EXPIRED" and o["resolved_at"] == deadline
                    for o in after["offers"]),
        fifo=len(new_offers) == len(expected_users)
             and {o["invitee_id"] for o in new_offers if o["status"] == "OFFERED"} == expected_users,
        notifications=added_notes(before, after) == offer_notes(new_offers) | write_notes | {
            (f"offer-expired:{old_offer}", held.id)})


async def st04(fixture, pilot):
    clock = dict(monotonic=time.monotonic(), utc=datetime.now(timezone.utc).isoformat(),
                 business_timezone="Asia/Taipei", datetime_precision_seconds=1)
    users = fixture.users(6)
    async with fixture.client(8, 10) as client:
        cases = [await duplicate_cancel(fixture, client, users[:5])]
        for offset in ((0,) if pilot else (-1, 0, 1)):
            cases.append(await offer_boundary(fixture, client, users[:5], offset))
            cases.append(await cancel_boundary(fixture, client, users[:5], offset))
        for operation in (("increase",) if pilot else ("increase", "decrease")):
            for mode in ("AUTO", "MANUAL"):
                cases.append(await capacity_race(fixture, client, users, operation, mode))
        if not pilot:
            cases.append(await offer_boundary(fixture, client, users[:5], 0, worker_only=True))
    fixture.write("reconciliation.json", dict(cases))
    return dict(case="ST-04", pilot=pilot, clock=clock, cases={name: entry["checks"] for name, entry in cases},
                checks={name: all(entry["checks"].values()) for name, entry in cases})
