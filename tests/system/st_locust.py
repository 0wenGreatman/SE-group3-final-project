"""Execute one weighted ST-05 round with disposable credentials from stdin."""

from collections import defaultdict
import csv
import json
from pathlib import Path
import random
import sys
import time

import gevent
from locust import HttpUser, between, task
from locust.env import Environment
from locust.stats import StatsCSVFileWriter


def main():
    config = json.load(sys.stdin)
    output = Path(config["output"])
    identities = iter(config["users"])
    window = {"phase": "warm", "start": 0, "stop": None, "reason": None}
    samples = []
    history = []
    exhaustion = []
    log = (output / "operations.jsonl").open("w", encoding="utf-8")

    class Member(HttpUser):
        host = config["origin"]
        wait_time = between(1, 2)

        def on_start(self):
            self.member = next(identities)
            self.randomizer = random.Random(self.member["index"] + config["seed"])
            self.client.headers.update({
                "Authorization": config["authorization"], "X-JoinPal-Request": "1",
                "Cookie": f"joinpal_session={self.member['session']}", "Origin": config["origin"],
            })

        @task
        def operation(self):
            role = self.member["role"]
            if window["phase"] != "hold":
                label = "state"
            elif role == "host":
                label = self.randomizer.choices(("state", "review", "manual"), (60, 30, 10))[0]
            else:
                label = self.randomizer.choices(("state", "notifications", "apply", "self"), (50, 30, 15, 5))[0]
            options = self.member["paths"].get(label)
            if isinstance(options, list):
                if not options:
                    exhaustion.append({"role": role, "operation": label})
                    window["reason"] = "write_fixture_exhausted"
                    return
                path = options.pop(0)
            else:
                path = options
            method = "GET" if label in {"state", "notifications"} else "POST"
            payload = {"decision": "APPROVED"} if label == "review" else None
            started = time.time()
            with self.client.request(method, path, name=label, json=payload, timeout=10,
                                     allow_redirects=False, catch_response=True) as response:
                try:
                    body = response.json()
                except (TypeError, ValueError):
                    body = {}
                actor = body.get("user") or {}
                expected = {
                    "state": response.status_code == 200 and actor.get("id") == self.member["id"],
                    "notifications": response.status_code == 200 and body.get("userId") == self.member["id"],
                    "apply": response.status_code == 201 and body.get("status") in {"APPROVED", "WAITLISTED", "PENDING"}
                             and bool(body.get("id")),
                    "review": response.status_code == 200 and body.get("status") == "APPROVED",
                    "self": response.status_code == 200 and body.get("status") == "CHECKED_IN"
                            and isinstance(body.get("checkedAt"), int),
                    "manual": response.status_code == 200 and isinstance(body.get("checkedAt"), int),
                }.get(label, False)
                actual_seconds = time.time() - started
                expected = bool(expected and actual_seconds <= 10)
                if not expected:
                    response.failure(f"{label}: HTTP {response.status_code} or unexpected business result")
                elapsed = min(10, actual_seconds)
                row = dict(role=role, user=self.member["id"], label=label, started=started, ended=time.time(),
                           seconds=elapsed, observed_seconds=actual_seconds, status=response.status_code, ok=expected, path=path,
                           response_id=body.get("id"), checked_at=body.get("checkedAt"))
                log.write(json.dumps(row) + "\n")
                samples.append(row)

    environment = Environment(user_classes=[Member])
    runner = environment.create_local_runner()
    native_csv = StatsCSVFileWriter(environment, [.5, .95, .99], str(output / "locust-native"), full_history=True)
    csv_writer = gevent.spawn(native_csv.stats_writer)
    try:
        runner.spawn_users({"Member": min(5, config["count"])}, wait=False)
        for _ in range(config["warm"]):
            gevent.sleep(1)
        window["phase"] = "ramp"
        phase_start = time.monotonic()
        for second in range(config["ramp"]):
            target = round(config["count"] * (second + 1) / config["ramp"])
            if target > runner.user_count:
                runner.spawn_users({"Member": target - runner.user_count}, wait=False)
            gevent.sleep(max(0, phase_start + second + 1 - time.monotonic()))
            history.append({"at": time.time(), "phase": "ramp", "users": runner.user_count})
        window["active_at_start"] = runner.user_count
        window["start"] = time.time()
        window["phase"] = "hold"
        print(f"ST-05 hold started with {runner.user_count} users.", flush=True)
        for _ in range(config["hold"]):
            gevent.sleep(1)
            now = time.time()
            recent = [item for item in samples if max(window["start"], now - 30) <= item["ended"] <= now
                      and item["started"] >= window["start"]]
            history.append({"at": now, "phase": "hold", "users": runner.user_count, "recent": len(recent),
                            "failed": sum(not item["ok"] for item in recent)})
            if window["reason"] or (len(recent) >= 100 and sum(not item["ok"] for item in recent) / len(recent) >= .05):
                window["reason"] = window["reason"] or "rolling_fail_rate_5_percent"
                break
        window["stop"] = time.time()
        window["phase"] = "stopped"
        (output / "unload.json").write_text(json.dumps(window), encoding="utf-8")
        runner.environment.stop_timeout = 10
        runner.stop()
        groups = defaultdict(list)
        for row in samples:
            if window["start"] <= row["started"] < window["stop"]:
                groups[row["label"]].append(row)
        with (output / "locust-stats.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["operation", "count", "failures", "p95_seconds"])
            for label, rows in groups.items():
                ordered = sorted(row["seconds"] for row in rows)
                writer.writerow([label, len(rows), sum(not row["ok"] for row in rows),
                                 ordered[(len(rows) * 95 + 99) // 100 - 1]])
        with (output / "locust-history.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, ["at", "phase", "users", "recent", "failed"])
            writer.writeheader()
            writer.writerows(history)
        (output / "locust-window.json").write_text(
            json.dumps({**window, "exhaustion": exhaustion, "history": history}), encoding="utf-8")
    finally:
        runner.quit()
        csv_writer.kill()
        log.close()


if __name__ == "__main__":
    main()
