"""Inject real MySQL and SMTP outages on the disposable Person A stack."""

import asyncio
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
import secrets
import subprocess
import time

import httpx

from app.domain import now
from app.service import uid


@contextmanager
def paused(fixture, service, timeline):
    command = ["docker", "--host", os.environ["DOCKER_HOST"], "compose",
               "--project-name", f"joinpal-{fixture.run_id}", "-f", "tests/local-compose.yaml"]

    def apply(action):
        subprocess.run([*command, action, service], check=True, timeout=20)
        timeline.append(dict(service=service, action=action, utc=datetime.now(timezone.utc).isoformat()))

    try:
        apply("pause")
        yield
    finally:
        apply("unpause")


async def eventually(read, expected, *, timeout):
    deadline = time.monotonic() + timeout
    while True:
        value = read()
        if expected(value) or time.monotonic() >= deadline:
            return value
        await asyncio.sleep(0.4)


def unavailable(code, body):
    return code == 503 and body.get("message") == "資料庫暫時無法使用，請稍後重試"


def applied(code, body):
    return code == 201 and body.get("status") == "APPROVED" and bool(body.get("id"))


def mail_state(fixture, address):
    return fixture.rows("SELECT mail_id, attempts, sent_at, last_error, body='[delivered]' AS cleared "
                        "FROM api_mail_outbox WHERE recipient=:address ORDER BY created_at, mail_id", address=address)


def deliveries(url, addresses):
    with httpx.Client(trust_env=False, timeout=4) as client:
        response = client.get(f"{url}/api/v1/messages")
        response.raise_for_status()
        counts = Counter(to["Address"] for message in response.json()["messages"] for to in message["To"])
    return {address: counts[address] for address in addresses}


async def database_outage(fixture, client, timeline):
    owner, existing, candidate = fixture.users(3)
    event = fixture.event(owner, f"SYS-03 DB {fixture.run_id}", 2)
    path = f"/api/events/{event}/registrations"
    original, body = await fixture.request(client, "db/committed-before", "POST", path,
                                           user=existing, validate=applied)
    before = fixture.event_evidence(event)
    with paused(fixture, "mysql", timeline):
        disconnected = await asyncio.gather(
            fixture.request(client, "db/offline-read", "GET", "/api/state", validate=unavailable, timeout=15),
            fixture.request(client, "db/offline-write", "POST", path, user=candidate,
                            validate=unavailable, timeout=15),
        )
    recovered = fixture.event_evidence(event)
    state, snapshot = await fixture.request(client, "db/recovered-existing", "GET", "/api/state", user=existing)
    retest, retried = await fixture.request(client, "db/retry-failed-write", "POST", path,
                                           user=candidate, validate=applied)
    after = fixture.event_evidence(event)
    fixture.write("database-outage.json", dict(before=before, recovered=recovered, after=after))
    return dict(original=original["outcome"] == "ok" and len(before["registrations"]) == 1,
                offline=all(sample["outcome"] == "ok" for sample, _ in disconnected),
                no_partial_write=before == recovered,
                original_visible=state["outcome"] == "ok" and any(
                    row.get("id") == body.get("id") and row.get("status") == "APPROVED"
                    for row in snapshot.get("registrations", [])),
                recovered_write=retest["outcome"] == "ok" and len(after["registrations"]) == 2
                and {row["registration_id"] for row in after["registrations"]} == {body.get("id"), retried.get("id")}
                and len(after["notifications"]) == 4)


async def mail_outage(fixture, client, timeline):
    password = secrets.token_urlsafe(20) + "Aa1!"
    email = f"mail-{uid()}@example.com"
    exhausted = f"limit-{uid()}@example.com"
    values = dict(name="驗收會員", nickname="郵件驗收", email=email, password=password,
                  confirmPassword=password, birthday="2000-01-01", gender="OTHER")
    with paused(fixture, "mailpit", timeline):
        fixture.insert("api_mail_outbox", dict(mail_id=uid(), recipient=exhausted, attempts=19,
                                               subject="SYS-03 retry limit", body="Synthetic test",
                                               created_at=fixture.at - timedelta(minutes=1)))
        registered, _ = await fixture.request(client, "mail/account-commit", "POST", "/api/auth/register",
                                              payload=values, validate=lambda code, body: code == 201)
        limiting = await eventually(lambda: mail_state(fixture, exhausted),
                                    lambda rows: rows and rows[0]["attempts"] == 20, timeout=22)
        waiting = await eventually(lambda: mail_state(fixture, email),
                                   lambda rows: rows and rows[0]["attempts"] > 0, timeout=22)
        accounts = fixture.rows("SELECT user_id, email_verified_at FROM user WHERE email=:email", email=email)
    sent = await eventually(lambda: mail_state(fixture, email),
                            lambda rows: rows and rows[0]["sent_at"] is not None, timeout=25)
    capped = mail_state(fixture, exhausted)
    counts = deliveries(os.environ["MAILPIT_URL"], [email, exhausted])
    fixture.write("mail-outage.json", dict(account=accounts, waiting=waiting, limiting=limiting,
                                         delivered=sent, exhausted=capped, mailpit_counts=counts))
    return dict(
        transaction=registered["outcome"] == "ok" and len(accounts) == 1 and accounts[0]["email_verified_at"] is None,
        pending=len(waiting) == 1 and waiting[0]["attempts"] >= 1 and waiting[0]["sent_at"] is None
        and waiting[0]["last_error"] == "Mail delivery failed",
        retry=len(waiting) == len(sent) == 1 and waiting[0]["mail_id"] == sent[0]["mail_id"]
        and sent[0]["attempts"] > waiting[0]["attempts"] and sent[0]["sent_at"] is not None
        and sent[0]["cleared"] and sent[0]["last_error"] is None and counts[email] == 1,
        limit=len(capped) == 1 and limiting == capped and capped[0]["attempts"] == 20
        and capped[0]["sent_at"] is None and counts[exhausted] == 0,
    )


async def deadline_recovery(fixture):
    owner, member = fixture.users(2)
    event = fixture.event(owner, f"SYS-03 deadline {fixture.run_id}", 1)
    registration, request = uid(), uid()
    deadline = now().replace(microsecond=0) + timedelta(seconds=2)
    fixture.insert("registration", dict(registration_id=registration, event_id=event, user_id=member.id,
                                         status="APPROVED", registered_at=deadline - timedelta(days=1)))
    fixture.insert("cancellation_request", dict(request_id=request, registration_id=registration,
                                                status="PENDING", requested_at=deadline - timedelta(hours=1),
                                                deadline_at=deadline, request_reason="Synthetic expiry"))

    def cancellation():
        return fixture.rows("SELECT status, resolved_at, resolved_by FROM cancellation_request WHERE request_id=:id",
                            id=request)

    before = cancellation()
    after = await eventually(cancellation, lambda rows: rows[0]["status"] == "AUTO_APPROVED", timeout=16)
    await asyncio.sleep(5.4)
    stored = fixture.event_evidence(event)
    audits = fixture.rows("SELECT actor_id, action, outcome FROM audit_log WHERE target_id=:id", id=event)
    fixture.write("deadline.json", dict(before=before, after=after, state=stored, audit=audits))
    return dict(
        background=before[0]["status"] == "PENDING" and
        after == [dict(status="AUTO_APPROVED", resolved_at=deadline, resolved_by=None)],
        registration=len(stored["registrations"]) == 1
        and stored["registrations"][0]["closed_result"] == "CANCEL_AUTO_APPROVED",
        notifications=stored["notifications"] == [dict(user_id=member.id, source_event_key=f"cancel-result:{request}")],
        audit=audits == [dict(actor_id=None, action="CANCEL_REQUEST_AUTO_APPROVED", outcome="SUCCESS")],
    )


async def sys03(fixture):
    timeline = []
    try:
        async with fixture.client(3, 20) as client:
            db = await database_outage(fixture, client, timeline)
            mail = await mail_outage(fixture, client, timeline)
            deadline = await deadline_recovery(fixture)
        return {"database": dict(checks=db), "smtp": dict(checks=mail), "deadline": dict(checks=deadline)}
    finally:
        fixture.write("fault-timeline.json", timeline)
