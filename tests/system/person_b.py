"""Real HTTP workloads and independent MySQL reconciliation for JoinPal."""

import argparse
import asyncio
from collections import Counter
from contextlib import asynccontextmanager, nullcontext
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import secrets
import sys
import time

import httpx
from sqlalchemy import text
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code/backend"))
from app.config import Settings
from app.db import Database
from app.domain import now
from app.service import Service, hasher, uid


@dataclass
class User:
    id: str
    email: str
    token: str


class Fixture:
    def __init__(self, *, mysql_port=13307):
        self.origin = os.environ["FRONTEND_URL"]
        self.run_id = os.environ["JOINPAL_B_RUN"]
        self.output = Path(os.environ["JOINPAL_B_ARTIFACTS"])
        settings = Settings()
        url = make_url(settings.database_url)
        if (settings.environment != "development" or settings.dev_tools
                or self.origin != f"http://127.0.0.1:{self.origin.rsplit(':', 1)[-1]}"
                or (url.drivername, url.host, url.port, url.database, url.username)
                != ("mysql+pymysql", "127.0.0.1", mysql_port, "joinpal", "root")
                or url.query or not url.password or url.password != os.environ.get("MYSQL_ROOT_PASSWORD")):
            raise ValueError("This runner requires its disposable loopback stack")
        settings.validate()
        self.db = Database(settings.database_url)
        self.db.reflect()
        self.service = Service(self.db, settings)
        self.at = now().replace(microsecond=0)
        self.password_hash = hasher.hash(secrets.token_urlsafe(24) + "Aa1!")
        self.samples = (self.output / "http.jsonl").open("a", encoding="utf-8")

    def close(self):
        self.samples.close()
        self.db.engine.dispose()

    def write(self, name, data):
        (self.output / name).write_text(json.dumps(data, ensure_ascii=False, default=str, indent=2) + "\n",
                                       encoding="utf-8")

    def rows(self, query, **values):
        with self.db.engine.connect() as conn:
            return [dict(row) for row in conn.execute(text(query), values).mappings()]

    def users(self, amount, email_domain="joinpal.test"):
        table = self.db.table("user")
        ids = [uid() for _ in range(amount)]
        with self.db.engine.begin() as conn:
            conn.execute(table.insert(), [
                dict(user_id=id_, email=f"{id_}@{email_domain}", real_name="QA Member",
                     display_name=f"QA {id_[:8]}", gender="OTHER", birth_date=date(2000, 1, 1),
                     email_verified_at=self.at, password_hash=self.password_hash) for id_ in ids
            ])
            return [User(id_, f"{id_}@{email_domain}", self.service.session(conn, id_)) for id_ in ids]

    def event_row(self, owner, title, capacity, mode="AUTO", start=None):
        start = (start or self.at + timedelta(days=3)).replace(second=0)
        return dict(event_id=uid(), title=title, owner_id=owner.id, created_by=owner.id,
                    description="JoinPal synthetic acceptance fixture", region="臺北市", location="QA",
                    event_type="SOCIAL", visibility="PUBLIC", approval_mode=mode, status="OPEN",
                    capacity=capacity, published_at=self.at - timedelta(days=1),
                    start_at=start, end_at=start + timedelta(hours=2),
                    registration_start_at=self.at.replace(second=0) - timedelta(days=1),
                    registration_end_at=start - timedelta(minutes=90))

    def event(self, owner, title, capacity, mode="AUTO", start=None):
        row = self.event_row(owner, title, capacity, mode, start)
        events, categories = self.db.table("event"), self.db.table("event_category")
        with self.db.engine.begin() as conn:
            conn.execute(events.insert(), row)
            conn.execute(categories.insert(), dict(event_id=row["event_id"], category_id="CAT-006"))
        return row["event_id"]

    def insert(self, table, rows):
        with self.db.engine.begin() as conn:
            conn.execute(self.db.table(table).insert(), rows)

    def client(self, connections, timeout):
        return httpx.AsyncClient(base_url=self.origin, trust_env=False, follow_redirects=False, timeout=timeout,
                                 limits=httpx.Limits(max_connections=connections, max_keepalive_connections=connections),
                                 headers={"X-JoinPal-Request": "1", "Origin": self.origin})

    @asynccontextmanager
    async def registration_clients(self, size, timeout):
        async with self.client(size + 1, timeout) as client:
            yield [client] * size, client

    async def request(self, client, label, method, path, *, user=None, payload=None, scheduled=None,
                      timeout=60, validate=lambda code, body: 200 <= code < 300):
        if scheduled is not None:
            await asyncio.sleep(max(0, scheduled - time.monotonic()))
        queued = time.monotonic()
        scheduled = queued if scheduled is None else scheduled
        sent = code = failure = None
        body = {}

        async def trace(name, info):
            nonlocal sent
            if name.endswith("send_request_headers.complete"):
                sent = time.monotonic()

        try:
            async with asyncio.timeout(timeout):
                headers = {"Cookie": f"joinpal_session={user.token}"} if user else {}
                response = await client.request(method, path, headers=headers, json=payload,
                                                extensions={"trace": trace})
                code = response.status_code
                body = response.json()
                if not isinstance(body, dict) or not validate(code, body):
                    failure = "business_result"
        except (httpx.HTTPError, TimeoutError, ValueError) as error:
            failure = type(error).__name__
        end = time.monotonic()
        response_fields = ("id", "status", "result", "checkedAt", "version")
        safe = {key: body[key] for key in response_fields if isinstance(body, dict) and key in body}
        sample = dict(operation=label, method=method, path=path, account=user.id if user else None,
                      scheduled=scheduled, queued=queued, sent=sent, finished=end,
                      latency=(end - sent if sent is not None else None), http=code,
                      outcome=failure or "ok", response=safe)
        self.samples.write(json.dumps(sample, ensure_ascii=False) + "\n")
        return sample, body

    def event_evidence(self, event):
        return dict(
            event=self.rows("SELECT event_id, owner_id, capacity, version FROM event WHERE event_id=:id", id=event),
            registrations=self.rows("SELECT registration_id, user_id, status, registered_at, closed_at, closed_result "
                                    "FROM registration WHERE event_id=:id "
                                    "ORDER BY registered_at, registration_id", id=event),
            offers=self.rows("SELECT offer_id, invitee_id, registration_id, status, expires_at, resolved_at "
                             "FROM waitlist_offer WHERE event_id=:id ORDER BY issued_at, offer_id", id=event),
            notifications=self.rows("SELECT user_id, source_event_key FROM notification WHERE event_id=:id "
                                    "ORDER BY source_event_key, user_id", id=event))


def timed_metrics(samples):
    count = len(samples)
    good = [row for row in samples if row["outcome"] == "ok" and row["sent"] is not None]
    sent = [row for row in samples if row["sent"] is not None]
    p95_index = math.ceil(0.95 * count)
    delays = sorted(row["latency"] for row in good)
    return dict(planned=count, sent=len(sent), responses=sum(row["http"] is not None for row in samples),
                successful=len(good), missing=count - len(sent),
                errors=dict(Counter(row["outcome"] for row in samples if row["outcome"] != "ok")),
                within_10s=sum(delay <= 10 for delay in delays),
                p95_seconds=round(delays[p95_index - 1], 5) if p95_index and p95_index <= len(delays) else None,
                http=dict(Counter(str(row["http"]) for row in samples)),
                max_send_lag=round(max((row["sent"] - row["scheduled"] for row in sent), default=0), 5))


async def st01(fixture, pilot, *, lock_start=False):
    size, capacity = (20, 5) if pilot else (1000, 100)
    owner, *users = fixture.users(size + 1)
    event = fixture.event(owner, "ST-01 " + fixture.run_id, capacity=capacity)
    before = fixture.event_evidence(event)
    clock = dict(monotonic=time.monotonic(), utc=datetime.now(timezone.utc).isoformat())
    timeout = 60
    async with fixture.registration_clients(size, timeout) as (clients, owner_client):
        gate = fixture.db.engine.begin() if lock_start else nullcontext()
        with gate as connection:
            if connection is not None:
                connection.execute(text("SELECT event_id FROM event WHERE event_id=:id FOR UPDATE"), {"id": event})
            start = time.monotonic() + 1
            pending = asyncio.gather(*(
                fixture.request(client, "apply", "POST", f"/api/events/{event}/registrations", user=user,
                                scheduled=start, validate=lambda code, body: code == 201 and
                                body.get("status") in {"APPROVED", "WAITLISTED"} and bool(body.get("id")))
                for client, user in zip(clients, users, strict=True)
            ))
            if connection is not None:
                await asyncio.sleep(2 if pilot else 6)
        samples = await pending
        _, snapshot = await fixture.request(owner_client, "host_ranks", "GET", "/api/state", user=owner)
    after = fixture.event_evidence(event)
    results = [sample for sample, _ in samples]
    db_rows = after["registrations"]
    by_status = Counter(row["status"] for row in db_rows)
    reported = {(row["account"], row["response"].get("id"), row["response"].get("status")) for row in results}
    stored = {(row["user_id"], row["registration_id"], row["status"]) for row in db_rows}
    waiting = [row for row in db_rows if row["status"] == "WAITLISTED"]
    ranks = {row["id"]: row["rank"] for row in snapshot.get("registrations", [])
             if row["eventId"] == event and row["status"] == "WAITLISTED"}
    ranked = [ranks.get(row["registration_id"]) for row in waiting]
    # The plan leaves ties unspecified. Each same-time group must occupy its contiguous ranks.
    by_time = {}
    for row in waiting:
        by_time.setdefault(row["registered_at"], []).append(ranks.get(row["registration_id"]))
    next_rank, fifo = 1, True
    for group in by_time.values():
        fifo &= set(group) == set(range(next_rank, next_rank + len(group)))
        next_rank += len(group)
    notifications = {(row["source_event_key"], row["user_id"]) for row in after["notifications"]}
    expected_notes = {(row["registration_id"], user) for row in db_rows for user in (row["user_id"], owner.id)}
    metrics = timed_metrics(results)
    first_reply = min((row["finished"] for row in results if row["http"] is not None), default=0)
    overlapping = sum(row["sent"] is not None and row["sent"] < first_reply for row in results)
    fixture.write("reconciliation.json", dict(before=before, after=after, ranks=ranks))
    checks = dict(empty=not before["registrations"] and not before["offers"],
                  simultaneous=overlapping == size,
                  results=metrics["successful"] == size and reported == stored,
                  totals=by_status == {"APPROVED": capacity, "WAITLISTED": size - capacity},
                  unique=len({row["user_id"] for row in db_rows}) == size,
                  ranks=set(ranked) == set(range(1, size - capacity + 1)) and fifo,
                  notifications=notifications == expected_notes and len(after["notifications"]) == len(expected_notes))
    return dict(case="ST-01", pilot=pilot, checks=checks, counts=by_status, capacity=capacity, lock_start=lock_start,
                observation_timeout_seconds=timeout, clock=clock,
                scheduled_start_monotonic=start, overlapping_before_first_response=overlapping, metrics=metrics)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["ST-01", "ST-04", "PF-01"])
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    fixture = Fixture()
    try:
        if args.case == "PF-01":
            from pf01 import pf01
            result = asyncio.run(pf01(fixture, args.pilot))
        elif args.case == "ST-04":
            from st04 import st04
            result = asyncio.run(st04(fixture, args.pilot))
        else:
            result = asyncio.run(st01(fixture, args.pilot))
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
        fixture.write("result.json", result)
        print(json.dumps(result, ensure_ascii=False, default=str))
        if result.get("verdict") == "FAIL":
            # PF-01 reserves code 3 for a completed measurement that missed a threshold.
            return 3
        return int(not result["pass"])
    finally:
        fixture.close()


if __name__ == "__main__":
    raise SystemExit(main())
