"""Run a measured Locust ST-05 round and immediately collect ST-06 recovery probes."""

import argparse
from collections import Counter
from datetime import timedelta
import json
import math
import secrets
import subprocess
import sys
import time

import httpx
import psutil
from sqlalchemy import select

from st_cloud import CloudFixture
from sys04_cloud import utc
from run_local import Run
from app.service import hasher, uid


def seed(fixture, count):
    users = fixture.users(count + 12)
    members = users[:count]
    participants = [user for index, user in enumerate(members) if index % 5 != 0]
    by_id = {user.id: {"id": user.id, "session": user.token, "index": index,
                      "role": "host" if index % 5 == 0 else "participant",
                      "paths": {"state": "/api/state", "notifications": "/api/notifications"}}
             for index, user in enumerate(members)}
    events, categories, registrations = [], [], []

    def create(owner, label, capacity, mode="AUTO", active_checkin=False):
        start = fixture.at - timedelta(minutes=1) if active_checkin else None
        row = fixture.event_row(owner, f"ST-05 {fixture.run_id} {label}", capacity, mode, start)
        events.append(row)
        categories.append({"event_id": row["event_id"], "category_id": "CAT-006"})
        return row["event_id"]

    def register(event_id, member, status):
        registration = uid()
        registrations.append(dict(registration_id=registration, event_id=event_id, user_id=member.id,
                                  status=status, registered_at=fixture.at - timedelta(hours=2)))
        return registration

    hot = create(members[0], "hot", 20)
    ordinary = [create(members[0], f"application-{i}", count, "AUTO" if i % 2 else "MANUAL") for i in range(55)]
    self_checkins = [create(members[0], f"self-{i}", count, active_checkin=True) for i in range(36)]
    for index, member in enumerate(participants):
        apply = ([hot] if index < len(participants) // 2 else []) + ordinary[index % 55:] + ordinary[:index % 55]
        by_id[member.id]["paths"].update(apply=[f"/api/events/{event}/registrations" for event in apply],
                                        self=[f"/api/events/{event}/check-in" for event in self_checkins])
        for event in self_checkins:
            register(event, member, "APPROVED")
    for index, owner in enumerate(members[::5]):
        review_event = create(owner, f"review-{index}", 100, "MANUAL")
        manual_event = create(owner, f"manual-{index}", 50, active_checkin=True)
        review_members = [user for user in members if user.id != owner.id][:90]
        by_id[owner.id]["paths"].update(
            review=[f"/api/registrations/{register(review_event, user, 'PENDING')}/review"
                    for user in review_members],
            manual=[f"/api/registrations/{register(manual_event, user, 'APPROVED')}/check-in"
                    for user in participants[:45]],
        )
    recover = create(members[0], "recovery", 20)
    password = secrets.token_urlsafe(24) + "Aa1!"
    password_hash = hasher.hash(password)
    with fixture.db.engine.begin() as connection:
        for table, rows in (("event", events), ("event_category", categories), ("registration", registrations)):
            connection.execute(fixture.db.table(table).insert(), rows)
        table = fixture.db.table("user")
        for user in users[count:]:
            user.email = f"recovery-{user.id}@example.com"
            connection.execute(table.update().where(table.c.user_id == user.id)
                               .values(email=user.email, password_hash=password_hash))
    return list(by_id.values()), events, registrations, (recover, users[count:], password, members[0])


def recover(fixture, recovery, index):
    event, people, password, owner = recovery
    user = people[index]
    headers = {"Authorization": fixture.authorization, "X-JoinPal-Request": "1", "Origin": fixture.origin}
    started = time.time()
    statuses = {}
    try:
        with httpx.Client(base_url=fixture.origin, headers=headers, timeout=3, trust_env=False) as client:
            health = client.get("/api/health")
            login = client.post("/api/auth/login", json={"email": user.email, "password": password})
            state = client.get("/api/state")
            registration = client.post(f"/api/events/{event}/registrations")
            # Use an independent owner session for expected notice ownership.
            client.cookies.clear()
            notice = client.get("/api/notifications", headers={"Cookie": f"joinpal_session={owner.token}"})
            statuses = dict(health=health.status_code, login=login.status_code, state=state.status_code,
                            apply=registration.status_code, notification=notice.status_code)
            persisted = fixture.rows("SELECT user_id FROM registration WHERE event_id=:id AND user_id=:member",
                                     id=event, member=user.id)
            response_id = registration.json().get("id")
            matches = fixture.rows("SELECT user_id FROM notification WHERE event_id=:id AND source_event_key=:source",
                                   id=event, source=response_id)
            successful = (statuses == dict(health=200, login=200, state=200, apply=201, notification=200)
                          and health.json() == {"status": "ok", "database": "mysql"}
                          and (state.json().get("user") or {}).get("id") == user.id
                          and any(row["id"] == event for row in state.json().get("events", []))
                          and registration.json().get("status") in {"APPROVED", "WAITLISTED"}
                          and notice.json().get("userId") == owner.id and len(persisted) == 1
                          and {row["user_id"] for row in matches} == {user.id, owner.id})
    except (httpx.HTTPError, TypeError, ValueError):
        successful = False
    return dict(index=index, started=started, finished=time.time(), status=statuses, success=successful)


def reconcile(fixture, events, seeded, samples):
    event_ids = [row["event_id"] for row in events]
    tables = ("registration", "check_in", "waitlist_offer", "notification")
    result = {}
    with fixture.db.engine.connect() as connection:
        for name in tables:
            table = fixture.db.table(name)
            if name == "check_in":
                registrations = fixture.db.table("registration")
                query = select(table).select_from(table.join(registrations,
                    table.c.registration_id == registrations.c.registration_id)).where(registrations.c.event_id.in_(event_ids))
            else:
                query = select(table).where(table.c.event_id.in_(event_ids))
            rows = [dict(row) for row in connection.execute(query).mappings()]
            if name == "notification":
                rows = [{key: row[key] for key in ("event_id", "user_id", "source_event_key")} for row in rows]
            result[name] = rows
    registrations = result["registration"]
    active = [row for row in registrations if row["status"] in {"APPROVED", "WAITLISTED", "PENDING"} and not row["closed_result"]]
    filled = Counter(row["event_id"] for row in active if row["status"] == "APPROVED")
    filled.update(row["event_id"] for row in result["waitlist_offer"] if row["status"] == "OFFERED")
    notes = Counter((row["event_id"], row["source_event_key"], row["user_id"]) for row in result["notification"])
    seeded_ids = {row["registration_id"] for row in seeded}
    expected_notes = set()
    owners = {row["event_id"]: row["owner_id"] for row in events}
    for row in registrations:
        if row["registration_id"] not in seeded_ids:
            expected_notes.update((row["event_id"], row["registration_id"], recipient)
                                  for recipient in (row["user_id"], owners[row["event_id"]]))
        if row["registration_id"] in seeded_ids and row["reviewed_at"]:
            expected_notes.add((row["event_id"], f"review:{row['registration_id']}", row["user_id"]))
    by_registration = {row["registration_id"]: row for row in registrations}
    checks = dict(
        capacity=all(filled[event["event_id"]] <= event["capacity"] for event in events),
        unique_registration=len({(row["event_id"], row["user_id"]) for row in active}) == len(active),
        unique_checkin=len({(by_registration[row["registration_id"]]["event_id"],
                             by_registration[row["registration_id"]]["user_id"]) for row in result["check_in"]})
                         == len(result["check_in"]),
        notification_targets=notes == Counter({key: 1 for key in expected_notes}),
    )
    applied = {(row["event_id"], row["user_id"]) for row in registrations if row["registration_id"] not in seeded_ids}
    wrote = {row["response_id"] for row in samples if row["label"] == "apply" and row["ok"]}
    manual = {(row["registration_id"], row["operator_id"]) for row in result["check_in"] if row["method"] == "MANUAL"}
    self_checkins = {(by_registration[row["registration_id"]]["event_id"], row["operator_id"])
                     for row in result["check_in"] if row["method"] == "SELF"}
    review = {(row["registration_id"], row["reviewed_by"]) for row in registrations if row["reviewed_at"]}
    actions = {"apply": applied, "review": review, "self": self_checkins, "manual": manual}
    checks["success_commit"] = wrote.issubset(by_registration) and all(
        (row["path"].split("/")[3], row["user"]) in actions[row["label"]]
        for row in samples if row["ok"] and row["label"] in actions)
    ambiguous = [dict(user=row["user"], target=row["path"].split("/")[3], operation=row["label"],
                      committed=(row["path"].split("/")[3], row["user"]) in actions[row["label"]])
                 for row in samples if row["label"] in actions and not row["ok"]]
    fixture.write("reconciliation.json", {**result, "checks": checks, "ambiguous_write_results": ambiguous})
    return checks


def run_round(fixture, run, count, pilot):
    users, events, seeded, recovery = seed(fixture, count)
    fixture.write("baseline.json", {"events": len(events), "preseeded_registrations": len(seeded),
                                    "participants": count * 4 // 5, "hosts": count // 5, "seed": 71})
    parameters = dict(users=users, count=count, seed=71, origin=fixture.origin, authorization=fixture.authorization,
                      output=str(run.logs), warm=2 if pilot else 30, ramp=5 if pilot else 60, hold=30 if pilot else 300)
    readings, probes = [], []
    status_names = "'Threads_connected','Threads_running','Innodb_row_lock_current_waits','Innodb_row_lock_time'"
    monitor_ok = True
    with (run.logs / "locust.log").open("wb") as log:
        proc = subprocess.Popen([sys.executable, "tests/system/st_locust.py"], stdin=subprocess.PIPE,
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            proc.stdin.write(json.dumps(parameters).encode())
            proc.stdin.close()
            marker = run.logs / "unload.json"
            next_monitor = 0
            while not marker.exists():
                if proc.poll() is not None:
                    raise RuntimeError("Locust ended before the unload marker.")
                if time.monotonic() >= next_monitor:
                    try:
                        readings.append(dict(at=utc(), load_cpu_percent=psutil.cpu_percent(),
                                             load_free_memory=psutil.virtual_memory().available,
                                             mysql=fixture.rows(f"SHOW GLOBAL STATUS WHERE Variable_name IN ({status_names})")))
                    except Exception:
                        monitor_ok = False
                    next_monitor = time.monotonic() + 10
                time.sleep(.25)
            unload = json.loads(marker.read_text(encoding="utf-8"))["stop"]
            for index in range(11):
                interval = 4 if pilot else 30
                time.sleep(max(0, unload + index * interval - time.time()))
                probe = recover(fixture, recovery, index)
                probes.append(probe)
                print(f"Recovery {index + 1}: {probe['success']}", flush=True)
                if ((len(probes) >= 2 and all(row["success"] for row in probes[-2:]))
                        or probe["finished"] - probe["started"] > interval):
                    break
            if proc.wait(timeout=30) != 0:
                raise RuntimeError("Locust exited unsuccessfully.")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            fixture.write("resource-samples.json", readings)
            fixture.write("recovery.json", probes)
    samples = [json.loads(line) for line in (run.logs / "operations.jsonl").read_text(encoding="utf-8").splitlines()]
    window = json.loads((run.logs / "locust-window.json").read_text(encoding="utf-8"))
    hold = [row for row in samples if window["start"] <= row["started"] < window["stop"]]
    by_kind = {}
    for label in ("state", "notifications", "apply", "review", "self", "manual"):
        rows = [row for row in hold if row["label"] == label]
        seconds = sorted(row["seconds"] for row in rows)
        by_kind[label] = dict(count=len(rows), failures=sum(not row["ok"] for row in rows),
                             p95=seconds[math.ceil(.95 * len(seconds)) - 1] if seconds else None)
    db = reconcile(fixture, events, seeded, samples)
    failures = sum(not row["ok"] for row in hold)
    ratios = failures / len(hold) if hold else 1
    effective = window["stop"] - window["start"]
    run_valid = window["active_at_start"] == count and not window["exhaustion"] and bool(readings) and monitor_ok
    stable = run_valid and not window["reason"] and effective >= (30 if pilot else 300) and ratios < .05 and all(db.values()) and all(
        item["count"] and item["p95"] <= 3 for item in by_kind.values())
    recovered = (len(probes) >= 2 and all(row["success"] for row in probes[-2:]) and
                 probes[-1]["finished"] - unload <= 300 and all(db.values()))
    fixture.write("result.json", dict(pilot=pilot, target=count, revision=fixture.revision, window=window,
                  effective_seconds=effective, samples=len(hold), fail_rate=ratios, operations=by_kind, database=db,
                  run_valid=run_valid, stable=stable, recovered_probe=recovered,
                  recovery_seconds=probes[-1]["finished"] - unload if probes else None))
    run.record("ST-05", "PASS" if stable and pilot else "BLOCKED" if not run_valid or stable else "FAIL",
               f"{len(hold)} 筆，失敗率 {ratios:.2%}；正式輪次另核對 Cloud Run／Cloud SQL 資源監控與連線池")
    run.record("ST-06 恢復探測", "PASS" if recovered else "FAIL", f"{sum(row['success'] for row in probes)} 筆成功探測")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, choices=[10, 100, 200, 300, 400, 500, 1000], default=100)
    args = parser.parse_args()
    run = Run("ST-05-06-CLOUD", f"JoinPal ST-05／06 隔離雲端 {args.count} 人")
    fixture = None
    try:
        fixture = CloudFixture(run)
        run_round(fixture, run, args.count, args.count == 10)
    except (Exception, KeyboardInterrupt) as error:
        run.record("ST-05／06", "BLOCKED", f"測試未完成（{type(error).__name__}）")
    finally:
        if fixture:
            fixture.close()
        result = run.write_report()
        with run.report.open("a", encoding="utf-8") as report:
            report.write(f"\n- 重跑：`python tests/system/st_mixed.py --count {args.count}`。\n")
            for path in sorted(run.logs.iterdir()):
                if path.is_file():
                    report.write(f"- [{path.name}](../test-runs/{run.run_id}/{path.name})\n")
    return int(result != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
