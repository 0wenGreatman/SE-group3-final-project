"""Exercise Person A's registration and check-in races over real HTTP."""

import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
import sys
import time

from sqlalchemy import text

from person_b import Fixture, timed_metrics
from sys03 import sys03
from app.domain import millis
from app.service import uid


from person_a_ports import MYSQL_PORT


async def race(fixture, event, label, requests):
    async with fixture.client(len(requests), 20) as client:
        # Hold the target row until the burst has had time to reach the server.
        with fixture.db.engine.begin() as connection:
            connection.execute(text("SELECT event_id FROM event WHERE event_id=:id FOR UPDATE"), {"id": event})
            start = time.monotonic() + 0.2
            pending = asyncio.gather(*(
                fixture.request(client, label, "POST", path, user=user, scheduled=start,
                                validate=validate, timeout=20)
                for path, user, validate in requests
            ))
            await asyncio.sleep(0.7)
        responses = await pending
    samples = [sample for sample, _ in responses]
    first_reply = min((sample["finished"] for sample in samples if sample["http"] is not None), default=0)
    return samples, dict(
        metrics=timed_metrics(samples),
        overlapping=sum(sample["sent"] is not None and sample["sent"] < first_reply for sample in samples),
    )


def register_result(code, body):
    return (code == 201 and body.get("status") in {"APPROVED", "WAITLISTED"} and bool(body.get("id")))


def duplicate_registration(code, body):
    return code == 409 and body.get("message") == "你已經報名此活動"


async def registration_race(fixture, owner, members, expected, label):
    event = fixture.event(owner, f"ST-02 {label} {fixture.run_id}", capacity=1)
    same_member = len({member.id for member in members}) == 1
    if same_member:
        fixture.insert("registration", dict(registration_id=uid(), event_id=event, user_id=members[0].id,
                                             status="CANCELLED", registered_at=fixture.at - timedelta(hours=1),
                                             closed_at=fixture.at - timedelta(minutes=5), closed_result="SELF_CANCELLED"))
    before = fixture.event_evidence(event)
    path = f"/api/events/{event}/registrations"
    def validate(code, body):
        return register_result(code, body) or (same_member and duplicate_registration(code, body))

    samples, timing = await race(fixture, event, label, [(path, member, validate) for member in members])
    after = fixture.event_evidence(event)
    rows = [row for row in after["registrations"] if row["closed_at"] is None]
    history = [row for row in after["registrations"] if row["closed_at"] is not None]
    stored = {(row["user_id"], row["registration_id"], row["status"]) for row in rows}
    accepted = {(sample["account"], sample["response"].get("id"), sample["response"].get("status"))
                for sample in samples if sample["http"] == 201}
    expected_notes = {(row["registration_id"], recipient)
                      for row in rows for recipient in (row["user_id"], owner.id)}
    notes = [(row["source_event_key"], row["user_id"]) for row in after["notifications"]]
    checks = dict(
        history=history == before["registrations"] and len(history) == int(same_member),
        overlap=timing["overlapping"] == len(members),
        http=timing["metrics"]["successful"] == len(members)
        and Counter(sample["http"] for sample in samples) == expected,
        unique=len(rows) == len({row["user_id"] for row in rows}) == len(accepted),
        responses_match_db=accepted == stored,
        seats=Counter(row["status"] for row in rows) ==
        ({"APPROVED": 1} if same_member else {"APPROVED": 1, "WAITLISTED": 1}),
        notifications=Counter(notes) == Counter(expected_notes),
    )
    fixture.write(f"{label}-db.json", dict(before=before, after=after))
    return dict(checks=checks, **timing)


async def st02(fixture):
    owner, first, second = fixture.users(3)
    return {
        "same-member": await registration_race(fixture, owner, [first] * 20,
                                               {201: 1, 409: 19}, "same-member"),
        "last-seat": await registration_race(fixture, owner, [first, second], {201: 2}, "last-seat"),
    }


def check_in_evidence(fixture, event):
    return fixture.rows(
        "SELECT c.checkin_id, c.registration_id, c.checked_at, c.operator_id, c.method, r.user_id "
        "FROM check_in c JOIN registration r ON r.registration_id=c.registration_id "
        "WHERE r.event_id=:id", id=event,
    )


def check_in_fixture(fixture, owner, member, label, *, ended=False, status="APPROVED"):
    age = timedelta(hours=3) if ended else timedelta(minutes=3)
    event = fixture.event(owner, f"ST-03 {label} {fixture.run_id}", capacity=2, start=fixture.at - age)
    registration = uid()
    fixture.insert("registration", dict(registration_id=registration, event_id=event, user_id=member.id,
                                         status=status, registered_at=fixture.at - timedelta(days=1)))
    return event, registration


def self_result(code, body):
    return code == 200 and body.get("status") in {"CHECKED_IN", "ALREADY"} and isinstance(body.get("checkedAt"), int)


async def check_in_race(fixture, owner, member, *, mixed):
    label = "mixed" if mixed else "self-ten"
    event, registration = check_in_fixture(fixture, owner, member, label)
    self_path = f"/api/events/{event}/check-in"
    manual_path = f"/api/registrations/{registration}/check-in"
    before = check_in_evidence(fixture, event)

    def duplicate_manual(code, body):
        return code == 409 and body.get("message") == "這位參與者已完成簽到"

    def manual_result(code, body):
        return (code == 200 and isinstance(body.get("checkedAt"), int)) or duplicate_manual(code, body)

    requests = [(self_path, member, self_result)] * (1 if mixed else 10)
    if mixed:
        requests.append((manual_path, owner, manual_result))
    samples, timing = await race(fixture, event, label, requests)
    after = check_in_evidence(fixture, event)
    async with fixture.client(1, 20) as client:
        _, retry = await fixture.request(client, "retry-self", "POST", self_path, user=member,
                                         validate=self_result)
        repeated_manual, _ = await fixture.request(client, "retry-manual", "POST", manual_path,
                                                   user=owner, validate=duplicate_manual)
    final = check_in_evidence(fixture, event)
    audits = fixture.rows(
        "SELECT actor_id, action, outcome, occurred_at FROM audit_log WHERE target_type='REGISTRATION' "
        "AND target_id=:id AND action='MANUAL_CHECK_IN'", id=registration,
    )
    checks = dict(empty=not before, overlap=timing["overlapping"] == len(requests),
                  http=timing["metrics"]["successful"] == len(requests),
                  one_record=len(after) == 1, unchanged=after == final,
                  repeat_manual=repeated_manual["outcome"] == "ok")
    if len(after) == 1:
        row = after[0]
        original = millis(row["checked_at"])
        expected_audits = []
        if row["method"] == "MANUAL":
            expected_audits = [dict(actor_id=owner.id, action="MANUAL_CHECK_IN", outcome="SUCCESS",
                                    occurred_at=row["checked_at"])]
        statuses = Counter(sample["response"].get("status") for sample in samples if sample["path"] == self_path)
        if mixed:
            expected_statuses = {"ALREADY": 1} if row["method"] == "MANUAL" else {"CHECKED_IN": 1}
            checks["winner"] = samples[1]["http"] == (200 if row["method"] == "MANUAL" else 409)
        else:
            expected_statuses = {"CHECKED_IN": 1, "ALREADY": 9}
        checks.update(
            statuses=statuses == expected_statuses,
            owner=row["user_id"] == member.id and row["registration_id"] == registration
            and row["operator_id"] == (owner.id if row["method"] == "MANUAL" else member.id),
            times=all(sample["response"].get("checkedAt") == original for sample in samples if sample["http"] == 200),
            repeat_self=retry == {"status": "ALREADY", "checkedAt": original},
            audit=audits == expected_audits,
        )
    fixture.write(f"{label}-db.json", dict(before=before, after=after, final=final, audits=audits))
    return dict(checks=checks, **timing)


async def denied_check_in(fixture, owner, member, *, ended):
    label = "expired" if ended else "unapproved"
    event, _ = check_in_fixture(fixture, owner, member, label, ended=ended,
                                status="APPROVED" if ended else "WAITLISTED")
    message = "活動已結束，簽到已關閉" if ended else "你沒有這場活動的已核准報名，無法簽到"
    async with fixture.client(1, 20) as client:
        sample, _ = await fixture.request(
            client, label, "POST", f"/api/events/{event}/check-in", user=member,
            validate=lambda code, body: code == (400 if ended else 403) and body.get("message") == message,
        )
    rows = check_in_evidence(fixture, event)
    fixture.write(f"{label}-db.json", dict(event=event, check_ins=rows))
    return dict(checks=dict(refused=sample["outcome"] == "ok", empty=not rows))


async def st03(fixture):
    owner, member = fixture.users(2)
    return {
        "self-ten": await check_in_race(fixture, owner, member, mixed=False),
        "mixed": await check_in_race(fixture, owner, member, mixed=True),
        "unapproved": await denied_check_in(fixture, owner, member, ended=False),
        "expired": await denied_check_in(fixture, owner, member, ended=True),
    }


def main(case):
    fixture = Fixture(mysql_port=MYSQL_PORT)
    try:
        clock = dict(monotonic=time.monotonic(), utc=datetime.now(timezone.utc).isoformat())
        results = asyncio.run({"ST-02": st02, "ST-03": st03, "SYS-03": sys03}[case](fixture))
        passed = all(all(result["checks"].values()) for result in results.values())
        fixture.write("result.json", dict(run_id=fixture.run_id, case=case, clock=clock,
                                          passed=passed, scenarios=results))
        for label, result in results.items():
            print(f"{label}: {result['checks']}", flush=True)
        return int(not passed)
    finally:
        fixture.close()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
