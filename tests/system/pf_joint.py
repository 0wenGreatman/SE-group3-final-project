"""Coordinated PF-01 HTTP load and PF-02 browser probe on disposable QA data."""

import argparse
import asyncio
from collections import Counter
from datetime import timedelta
import json
import math
import os
from pathlib import Path
import sys
import time

from person_b import Fixture
from pf_arrival import measure_arrival
from person_a_ports import MYSQL_PORT
from st_cloud import CloudFixture
from sys04_cloud import utc
from run_local import Run
from app.service import uid


def seed(fixture):
    if any(fixture.rows(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"] for table in ("event", "user")):
        raise ValueError("The performance dataset must start with a fresh acceptance schema.")
    users = fixture.users(1000)
    rows = []
    categories = []
    pending = []
    probe = []
    for index in range(200):
        owner = users[index]
        title = f"PF fixture {fixture.run_id} event {index:03}"
        event = fixture.event_row(owner, title, 10, "MANUAL", fixture.at + timedelta(hours=4))
        rows.append(event)
        categories.append({"event_id": event["event_id"], "category_id": "CAT-006"})
        if index < 60:
            user = users[200 + index]
            action = "approval" if index % 2 == 0 else "offer"
            registration = uid()
            pending.append(dict(registration_id=registration, event_id=event["event_id"], user_id=user.id,
                                status="PENDING" if action == "approval" else "WAITLISTED",
                                registered_at=fixture.at - timedelta(minutes=1)))
            probe.append(dict(action=action, eventId=event["event_id"], title=title, recipientId=user.id,
                              registrationId=registration, recipientSession=user.token, hostSession=owner.token))
    with fixture.db.engine.begin() as connection:
        for table, batch in (("event", rows), ("event_category", categories), ("registration", pending)):
            connection.execute(fixture.db.table(table).insert(), batch)
    return users, rows, probe


def publish_payload(fixture, index):
    at = fixture.at.replace(second=0)
    start = at + timedelta(days=3)
    date = lambda value: value.strftime("%Y-%m-%dT%H:%M")
    return {"publish": True, "values": {
        "title": f"PF publication {fixture.run_id} {index:02}", "description": "JoinPal synthetic acceptance publication",
        "location": "QA", "region": "臺北市", "type": "SOCIAL", "approvalMode": "AUTO",
        "categories": ["CAT-006"], "capacity": "10", "visibility": "PUBLIC", "roomCode": "",
        "regStartAt": date(at + timedelta(hours=2)), "regEndAt": date(start - timedelta(minutes=90)),
        "startAt": date(start), "endAt": date(start + timedelta(hours=2)),
    }}


def phase_metrics(samples, start, end):
    summary = {}
    for label in ("list", "search", "detail", "publish"):
        rows = [row for row in samples if row["operation"] == label and start <= row["scheduled"] < end]
        on_time = [row for row in rows if row["sent"] is not None and start <= row["sent"] < end]
        durations = sorted(min(row["latency"] or 10, 10) if row["outcome"] == "ok" else 10
                           for row in rows)
        within = sum(row["outcome"] == "ok" and row["latency"] <= 3 for row in on_time)
        summary[label] = dict(planned=len(rows), sent_in_window=len(on_time), within_3s=within,
                              p95=durations[math.ceil(.95 * len(durations)) - 1] if durations else None,
                              ok=sum(row["outcome"] == "ok" for row in on_time),
                              http=dict(Counter(str(row["http"]) for row in rows)))
    return summary


async def measure(fixture, users, events, hold):
    ramp = hold - 60
    end = hold + 300
    queries = ("list", "list", "list", "list", "search", "search", "search", "detail", "detail", "detail")
    async with fixture.registration_clients(500, 10) as (clients, publisher):
        pending = set()
        samples = []
        planned = 0
        missing = []

        async def send(client, label, method, path, member, when, validate, payload=None):
            await asyncio.sleep(max(0, when - time.monotonic()))
            if time.monotonic() >= end:
                return dict(operation=label, scheduled=when, sent=None, outcome="window_closed",
                            latency=None, http=None, account=member.id, response={})
            row, _ = await fixture.request(client, label, method, path, user=member, scheduled=when,
                                           payload=payload, validate=validate, timeout=10)
            return row

        def query_validate(member, target, operation):
            def check(code, body):
                actor = body.get("user") or {}
                if code != 200 or actor.get("id") != member.id:
                    return False
                visible = body.get("events", [])
                if operation == "list":
                    return len(visible) >= 200
                if operation == "search":
                    return any(row["id"] == target["event_id"] and target["title"] in row["title"] for row in visible)
                return any(row["id"] == target["event_id"] for row in visible)
            return check

        for second in range(360):
            base = ramp + second
            await asyncio.sleep(max(0, base - .05 - time.monotonic()))
            done = {task for task in pending if task.done()}
            samples.extend(task.result() for task in done)
            pending.difference_update(done)
            count = 200 if second >= 60 else round(200 * (second + 1) / 60)
            active = 1000 if second >= 60 else max(1, round(1000 * (second + 1) / 60))
            for index in range(count):
                member = users[(second * 200 + index) % active]
                label = queries[planned % len(queries)]
                target = events[planned % len(events)]
                planned += 1
                if len(pending) >= 2500 or time.monotonic() >= end:
                    missing.append(dict(operation=label, scheduled=base + index / count, sent=None,
                                        outcome="not_dispatched", latency=None, http=None,
                                        account=member.id, response={}))
                    continue
                client = clients[(planned - 1) % len(clients)]
                pending.add(asyncio.create_task(send(client, label, "GET", "/api/state", member,
                    base + index / count, query_validate(member, target, label))))
            if second >= 60 and (second - 60) % 60 == 0:
                wave = (second - 60) // 60
                for index in range(wave * 10, (wave + 1) * 10):
                    pending.add(asyncio.create_task(send(publisher, "publish", "POST", "/api/events", users[900 + index],
                        base, lambda status, body: status == 201 and bool(body.get("id")), publish_payload(fixture, index))))
        if pending:
            done, expired = await asyncio.wait(pending, timeout=max(0, end + 12 - time.monotonic()))
            samples.extend(task.result() for task in done)
            for task in expired:
                task.cancel()
            await asyncio.gather(*expired, return_exceptions=True)
        samples.extend(missing)
        fixture.write("dispatch-missing.json", missing)
    return samples, phase_metrics(samples, hold, end)


async def exercise(fixture, revision, run, driver=None, require_all_ready=False):
    if hasattr(fixture, "runtime_profile"):
        fixture.write("runtime-profile.json", fixture.runtime_profile)
    users, events, probe = seed(fixture)
    print(f"{fixture.run_id}: 200 events and 1,000 verified members prepared.", flush=True)
    env = dict(os.environ)
    if hasattr(fixture, "authorization"):
        env["JOINPAL_PF02_ID_TOKEN"] = fixture.authorization.removeprefix("Bearer ")
    metadata = dict(runId=fixture.run_id, origin=fixture.origin, pilot=False, revision=revision,
                    coordinated=True, requireAllReady=require_all_ready,
                    clock="Shared Windows UTC; elapsed times come from the request driver", events=probe)
    with (fixture.output / "pf-02.log").open("wb") as browser_log:
        browser = await asyncio.create_subprocess_exec(
            "node", "tests/frontend/pf-02.mjs", str(fixture.output / "pf-02"),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=browser_log, env=env,
        )
        try:
            browser.stdin.write(json.dumps(metadata).encode())
            await browser.stdin.drain()
            browser.stdin.close()
            header = await asyncio.wait_for(browser.stdout.readline(), 1200 if require_all_ready else 600)
            if not header:
                raise RuntimeError("Browser did not publish the coordinated measurement window.")
            schedule = json.loads(header)
            fixture.write("schedule.json", schedule)
            print(f"PF-02 prepared {schedule['readyContexts']}/60 browser contexts. Starting coordinated ramp.", flush=True)
            if driver:
                hold = schedule["windowStart"] / 1000
                samples = await measure_arrival(fixture, users, events, schedule["windowStart"], driver, publish_payload)
                metrics = phase_metrics(samples, hold, hold + 300)
            else:
                hold = time.monotonic() + schedule["windowStart"] / 1000 - time.time()
                samples, metrics = await measure(fixture, users, events, hold)
            stdout, _ = await asyncio.wait_for(browser.communicate(), 30)
            browser_log.write(stdout)
        finally:
            if browser.returncode is None:
                browser.kill()
                await browser.wait()
    rows = fixture.rows("SELECT event_id, owner_id, title FROM event ORDER BY title")
    published = [row for row in rows if row["title"].startswith(f"PF publication {fixture.run_id} ")]
    commits = {(row["title"], row["owner_id"], row["event_id"]) for row in published}
    replies = {(publish_payload(fixture, index)["values"]["title"], users[900 + index].id, row["response"].get("id"))
               for index in range(50) for row in samples
               if row["operation"] == "publish" and row["account"] == users[900 + index].id and row["outcome"] == "ok"}
    exact = commits == replies and len(rows) == 250 and len(published) == 50
    checks = {kind: result["planned"] > 0 and result["sent_in_window"] == result["planned"]
              and result["within_3s"] / result["planned"] >= .95 for kind, result in metrics.items()}
    queries = [value for kind, value in metrics.items() if kind != "publish"]
    sent = sum(item["sent_in_window"] for item in queries)
    ok = sum(item["ok"] for item in queries)
    observed_queries = [row for row in samples if row["operation"] != "publish"
                        and hold <= row["scheduled"] < hold + 300
                        and row["sent"] is not None and hold <= row["sent"] < hold + 300]
    participants = len({row["account"] for row in observed_queries})
    per_second = Counter(int(row["sent"] - hold) for row in observed_queries)
    send_lags = sorted(row["sent"] - row["scheduled"] for row in observed_queries)
    fixture.write("query-cadence.json", dict(query_requests_by_second=[per_second[n] for n in range(300)],
                  expected_per_second=200, observed_members=participants,
                  p95_send_lag=send_lags[math.ceil(.95 * len(send_lags)) - 1] if send_lags else None,
                  maximum_send_lag=send_lags[-1] if send_lags else None))
    checks.update(query_integrity=sent == 60_000 and participants == 1000,
                  query_errors=sent > 0 and (sent - ok) / sent <= .001, publish_database=exact)
    result = json.loads((fixture.output / "pf-02" / "result.json").read_text(encoding="utf-8"))
    notes = fixture.rows("SELECT event_id,user_id,title FROM notification")
    observed = Counter((row["event_id"], row["user_id"], row["title"]) for row in notes)
    matching = sum(observed[item["eventId"], item["recipientId"],
                   "報名已核准" if item["action"] == "approval" else "遞補邀請"] == 1 for item in probe)
    fixture.write("pf01-result.json", dict(clock=utc(), revision=revision, origin=fixture.origin, metrics=metrics,
                  checks=checks, active_members=1000, initial_events=200, final_events=len(rows),
                  published=published, notification_database_matches=matching, pf02_samples=result["within5Seconds"]))
    pf_status = "BLOCKED" if not checks["query_integrity"] else "PASS" if all(checks.values()) else "FAIL"
    run.record("PF-01", pf_status, f"{sent}/60000 維持期查詢，{len(published)}/50 發布")
    probe_status = ("BLOCKED" if not checks["query_integrity"]
                    else "PASS" if result["passed"] and matching >= 57 else "FAIL")
    run.record("PF-02", probe_status,
               f"{result['within5Seconds']}/60 在 5 秒內，{matching}/60 資料庫通知")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--performance-run")
    parser.add_argument("--arrival-driver", type=Path, help="Independent PF-01 executable")
    parser.add_argument("--require-all-ready", action="store_true", help="Retry browser setup and require 60/60 before ramp")
    args = parser.parse_args()
    if args.arrival_driver and (not args.performance_run or not args.arrival_driver.is_file()):
        parser.error("The arrival driver requires an existing executable and a dedicated cloud performance run.")
    run = Run("PF-01-02", "JoinPal PF-01／02 同輪隔離效能驗收")
    fixture = None
    try:
        fixture = CloudFixture(run, args.performance_run) if args.performance_run else Fixture(mysql_port=MYSQL_PORT)
        if not args.performance_run:
            fixture.run_id, fixture.output = run.run_id, run.logs
            fixture.samples.close()
            fixture.samples = (run.logs / "http.jsonl").open("a", encoding="utf-8")
        asyncio.run(exercise(fixture, getattr(fixture, "revision", run.revision), run, args.arrival_driver,
                             args.require_all_ready))
    except (Exception, KeyboardInterrupt) as error:
        run.record("PF-01／02", "BLOCKED", f"正式量測未完成（{type(error).__name__}）")
    finally:
        if fixture:
            fixture.close()
        status = run.write_report()
        with run.report.open("a", encoding="utf-8") as report:
            for path in sorted(run.logs.rglob("*")):
                if path.is_file():
                    link = path.relative_to(run.logs).as_posix()
                    report.write(f"\n- [{link}](../test-runs/{run.run_id}/{link})")
            report.write("\n")
    return int(status != "PASS")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
