"""Run a disposable local ST-05 round and start ST-06 as soon as sending stops."""

import argparse
from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import subprocess
import socket
import sys
import time
import traceback

# Locust runs in its own process. Patch network I/O before importing HTTP clients.
sys.path.append(str(Path(__file__).resolve().parents[2] / "output/test-runs/.person-b-deps"))
os.environ["LOCUST_SKIP_MONKEY_PATCH"] = "1"
import gevent
from gevent import monkey

monkey.patch_socket()
monkey.patch_ssl()
monkey.patch_select()

from locust import HttpUser, __version__ as locust_version, task
from locust.env import Environment
from locust.exception import StopUser
from locust.stats import StatsCSVFileWriter
import psutil
import requests

from person_b import Fixture
from st56_data import Target, reconcile, seed


WEIGHTS = {
    "member": (("snapshot", "notifications", "apply", "self-checkin"), (50, 30, 15, 5)),
    "host": (("snapshot", "review", "manual-checkin"), (60, 30, 10)),
}
KINDS = ("snapshot", "notifications", "apply", "review", "self-checkin", "manual-checkin")
HEADERS = {"X-JoinPal-Request": "1"}
COOKIE = "joinpal_session"


def short_digest(data):
    """Only keep product fields required to reconcile a synthetic operation."""
    return {key: data[key] for key in ("id", "status", "checkedAt") if key in data}


def transport_errors(error):
    """Capture exception types and OS codes without logging request or exception text."""
    pending, seen, details = deque([error]), set(), []
    while pending:
        item = pending.popleft()
        if not isinstance(item, BaseException) or id(item) in seen:
            continue
        seen.add(id(item))
        row = {"type": type(item).__name__}
        for key in ("errno", "winerror"):
            code = getattr(item, key, None)
            if isinstance(code, int):
                row[key] = code
        details.append(row)
        pending.extend((item.__cause__, item.__context__, getattr(item, "reason", None), *item.args))
    return details


class Load:
    def __init__(self, fixture, actors, pilot, diagnose):
        self.fixture = fixture
        self.headers = {**HEADERS, "Origin": fixture.origin}
        if hasattr(fixture, "authorization"):
            self.headers["Authorization"] = fixture.authorization
        self.available = {role: deque(group) for role, group in actors.items()}
        self.pilot = pilot
        self.diagnose = diagnose
        self.sequence = 0
        self.phase = "warmup"
        self.rows = []
        self.timeline = []
        self.recent = deque()
        self.stop_reason = None
        self.stop_window = None
        self.last_probe_error = False

    def request_trace(self):
        if not self.diagnose:
            return {}, None
        self.sequence += 1
        return (dict(request_id=self.sequence, sent_utc=time.time()),
                {"X-JoinPal-ST56-Trace": str(self.sequence)})

    def record(self, row):
        self.rows.append(row)
        self.fixture.samples.write(json.dumps(row, ensure_ascii=False) + "\n")
        if row["phase"] in {"ramp", "steady"}:
            self.recent.append(row)

    def fail(self, reason):
        if self.stop_reason is None:
            self.stop_reason = reason

    def check_recent(self, now):
        while self.recent and self.recent[0]["finished"] <= now - 30:
            self.recent.popleft()
        requests = len(self.recent)
        if requests >= 100:
            failures = sum(row["outcome"] != "ok" for row in self.recent)
            if failures / requests >= .05:
                self.stop_window = dict(checked_at=now, seconds=30, requests=requests, failures=failures)
                self.fail("rolling_30s_fail_rate_at_least_5_percent")


class Scenario(HttpUser):
    abstract = True

    def on_start(self):
        self.load = self.environment.st56
        self.actor = self.load.available[self.role].popleft()
        self.client.trust_env = False
        self.client.headers.update(self.load.headers)
        self.client.cookies.set(COOKIE, self.actor.user.token, path="/api")
        self.warmup_tasks = deque(WEIGHTS[self.role][0]) if self.load.pilot else deque()

    def wait_time(self):
        bounds = (2, 5) if self.role == "member" else (4, 8)
        return self.actor.rng.uniform(*bounds)

    @task
    def act(self):
        phase = self.load.phase
        if phase == "unload":
            raise StopUser()
        ops, weights = WEIGHTS[self.role]
        if phase == "ramp":
            op = "snapshot"
        elif self.warmup_tasks:
            op = self.warmup_tasks.popleft()
        else:
            op = self.actor.rng.choices(ops, weights)[0]
        target = None
        if op in self.actor.tasks:
            options = self.actor.tasks[op]
            if not options:
                self.load.fail(f"fixture_exhausted_{self.role}_{op}")
                return
            target = options.popleft()
        self.execute(phase, op, target)

    def execute(self, phase, op, target):
        method, path, payload = "GET", "/api/state", None
        if op == "notifications":
            path = "/api/notifications"
        elif op == "apply":
            method, path = "POST", f"/api/events/{target.event}/registrations"
        elif op == "review":
            method, path = "POST", f"/api/registrations/{target.registration}/review"
            payload = {"decision": "APPROVED"}
        elif op == "self-checkin":
            method, path = "POST", f"/api/events/{target.event}/check-in"
        elif op == "manual-checkin":
            method, path = "POST", f"/api/registrations/{target.registration}/check-in"
        began, code, data = time.monotonic(), None, {}
        outcome = "Timeout"
        name = f"{self.role}:{op}"
        trace, headers = self.load.request_trace()
        try:
            with gevent.Timeout(10):
                with self.client.request(method, path, json=payload, headers=headers, timeout=10, allow_redirects=False,
                                         name=name, catch_response=True) as response:
                    code = response.status_code or None
                    if code in (200, 201):
                        try:
                            data = response.json()
                        except ValueError:
                            data = {}
                        if not isinstance(data, dict):
                            data = {}
                        outcome = self.validate(op, target, code, data)
                    else:
                        outcome = f"http_{code}" if code is not None else type(response.error).__name__
                        if trace and code is None:
                            trace["transport_errors"] = transport_errors(response.error)
                    if outcome != "ok":
                        response.failure(outcome)
        except gevent.Timeout:
            self.environment.events.request.fire(request_type=method, name=name, response_time=10000,
                                                 response_length=0, exception=RuntimeError("Timeout"), context={})
        finished = time.monotonic()
        if trace:
            trace["finished_utc"] = time.time()
        self.load.record(dict(phase=phase, role=self.role, operation=op, account=self.actor.user.id,
                              method=method, path=path, sent=began, finished=finished, http=code,
                              latency=10 if outcome == "Timeout" or "Timeout" in outcome else finished - began,
                              outcome=outcome, target=asdict(target) if target else None,
                              response=short_digest(data), **trace))

    def validate(self, op, target, code, data):
        user_id = self.actor.user.id
        if op == "snapshot":
            user = data.get("user") or {}
            if user.get("id") and user["id"] != user_id:
                self.load.fail("incorrect_snapshot_identity")
            valid = (data.get("source") == "api" and user.get("id") == user_id and user.get("verified") is True
                     and any(event.get("id") == self.actor.event and
                             (self.role == "member" or event.get("ownerId") == user_id)
                             for event in data.get("events", [])))
        elif op == "notifications":
            notes = data.get("notifications")
            valid = data.get("userId") == user_id and isinstance(notes, list)
            if isinstance(notes, list) and any(note.get("userId") != user_id for note in notes):
                self.load.fail("incorrect_notification_recipient")
                valid = False
        elif op == "apply":
            accepted = ("APPROVED", "WAITLISTED") if target.expected == "HOT" else (target.expected,)
            valid = code == 201 and bool(data.get("id")) and data.get("status") in accepted
        elif op == "review":
            valid = data.get("status") == "APPROVED"
        else:
            valid = isinstance(data.get("checkedAt"), int)
            if op == "self-checkin":
                valid &= data.get("status") == "CHECKED_IN"
        if not valid:
            self.load.fail(f"incorrect_business_result_{op}")
        return "ok" if valid else "business_result"


class Member(Scenario):
    role = "member"
    weight = 4


class Host(Scenario):
    role = "host"
    weight = 1


def recovery(load, probes, password, event_id, stopped, interval, deadline):
    samples, streak = [], 0
    for index, user in enumerate(probes):
        planned = stopped + index * interval
        if planned >= stopped + deadline:
            break
        gevent.sleep(max(0, planned - time.monotonic()))
        steps, started, attempt, login_http = {}, time.monotonic(), None, None
        try:
            with gevent.Timeout(min(interval - .1, stopped + deadline - started)):
                with requests.Session() as client:
                    client.trust_env = False
                    client.headers.update(load.headers)

                    def call(method, path, payload=None):
                        return client.request(method, load.fixture.origin + path, json=payload,
                                              timeout=10, allow_redirects=False)

                    health = call("GET", "/api/health")
                    steps["health"] = health.status_code == 200 and health.json().get("database") == "mysql"
                    login = call("POST", "/api/auth/login", {"email": user.email, "password": password})
                    login_http = login.status_code
                    steps["login"] = login.status_code == 200 and bool(client.cookies.get(COOKIE))
                    if steps["login"]:
                        state = call("GET", "/api/state")
                        doc = state.json()
                        steps["list"] = (state.ok and (doc.get("user") or {}).get("id") == user.id
                                         and any(row.get("id") == event_id for row in doc.get("events", [])))
                        began = time.monotonic()
                        target = Target(event_id, user.id, "APPROVED")
                        attempt = dict(phase="recovery", role="probe", operation="apply", account=user.id,
                                       sent=began, target=asdict(target), outcome="unconfirmed", response={})
                        apply = call("POST", f"/api/events/{event_id}/registrations")
                        body = apply.json()
                        steps["apply"] = apply.status_code == 201 and body.get("status") == "APPROVED" and bool(body.get("id"))
                        attempt.update(outcome="ok" if steps["apply"] else "mismatch",
                                       response=short_digest(body), http=apply.status_code, finished=time.monotonic())
                        notes = call("GET", "/api/notifications")
                        steps["notification"] = notes.ok and any(
                            item.get("userId") == user.id and item.get("eventId") == event_id
                            for item in notes.json().get("notifications", []))
        except (gevent.Timeout, requests.RequestException, ValueError) as error:
            steps["error"] = type(error).__name__
        finished = time.monotonic()
        if attempt is not None:
            attempt.setdefault("finished", finished)
            attempt.setdefault("http", None)
            load.record(attempt)
        success = (len(steps) == 5 and all(value is True for value in steps.values())
                   and finished <= stopped + deadline)
        samples.append(dict(planned_seconds=round(planned - stopped, 3), started_seconds=round(started - stopped, 3),
                            completed_seconds=round(finished - stopped, 3), account=user.id,
                            login_http=login_http, checks=steps, success=success))
        load.fixture.write("recovery.json", samples)
        streak = streak + 1 if success else 0
        if streak == 2 or finished >= stopped + deadline:
            break
    return dict(success=streak == 2, probes=samples, deadline_seconds=deadline,
                first_success_seconds=next((s["completed_seconds"] for s in samples if s["success"]), None),
                sustained_success_seconds=samples[-1]["completed_seconds"] if streak == 2 else None,
                manual_intervention=False)


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, encoding="utf-8",
                                   stderr=subprocess.DEVNULL, timeout=5).strip()


def resources(load, containers):
    generator = psutil.Process()
    generator.cpu_percent()
    with (load.fixture.output / "resources.jsonl").open("w", encoding="utf-8", buffering=1) as file:
        while load.phase != "complete":
            mark = time.monotonic()
            net = psutil.net_io_counters()
            row = dict(at=mark, utc=time.time(), phase=load.phase, host_cpu=psutil.cpu_percent(),
                       host_memory=psutil.virtual_memory()._asdict(), generator_cpu=generator.cpu_percent(),
                       generator_rss=generator.memory_info().rss, host_network=[net.bytes_sent, net.bytes_recv])
            try:
                sql = load.fixture.rows("SELECT VARIABLE_NAME, VARIABLE_VALUE FROM performance_schema.global_status "
                    "WHERE VARIABLE_NAME IN ('Threads_connected','Threads_running','Innodb_row_lock_waits','Innodb_row_lock_time')")
                row["mysql"] = {r["VARIABLE_NAME"].lower(): int(r["VARIABLE_VALUE"]) for r in sql}
                row["pending_mysql_data_locks"] = load.fixture.rows(
                    "SELECT COUNT(*) AS total FROM performance_schema.data_lock_waits")[0]["total"]
            except Exception as error:
                row["mysql_error"] = type(error).__name__
            if containers:
                try:
                    stats = gevent.get_hub().threadpool.apply(docker, ("stats", "--no-stream", "--format", "{{json .}}", *containers))
                    row["containers"] = [json.loads(line) for line in stats.splitlines()]
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    row["container_error"] = type(error).__name__
            file.write(json.dumps(row) + "\n")
            gevent.sleep(max(0, 5 - (time.monotonic() - mark)))


def health_watch(load):
    with requests.Session() as client:
        client.trust_env = False
        client.headers.update(load.headers)
        while load.phase in {"warmup", "ramp", "steady"}:
            began, code = time.monotonic(), None
            phase = load.phase
            trace, headers = load.request_trace()
            try:
                with gevent.Timeout(3):
                    response = client.get(load.fixture.origin + "/api/health", headers=headers,
                                          timeout=3, allow_redirects=False)
                    code = response.status_code
            except (requests.RequestException, gevent.Timeout) as error:
                if trace:
                    trace["transport_errors"] = transport_errors(error)
            healthy = code == 200
            finished = time.monotonic()
            if trace:
                trace.update(sent=began, finished_utc=time.time(), load_phase=phase,
                             http=code, latency=finished - began)
            load.record(dict(phase="monitor", operation="health", finished=finished,
                             outcome="ok" if healthy else "unreachable", **trace))
            if not healthy and load.last_probe_error and load.phase in {"ramp", "steady"}:
                load.fail("service_unreachable")
            load.last_probe_error = not healthy
            gevent.sleep(2)


def metrics(series, duration):
    values = sorted(row["latency"] for row in series)
    failed = sum(row["outcome"] != "ok" for row in series)
    return dict(requests=len(series), failures=failed, p95_seconds=(
                round(values[math.ceil(.95 * len(values)) - 1], 4) if values else None),
                failure_rate=failed / len(series) if series else None,
                rps=len(series) / duration if duration else 0,
                successful_rps=(len(series) - failed) / duration if duration else 0)


def run(fixture, count, round_number, pilot, diagnose):
    seed_number = 20261212
    actors, probes, password, event_id, seeded, baseline = seed(fixture, count, seed_number)
    if baseline["verified_sessions"] != count + len(probes):
        raise ValueError("ST56 fixture unavailable: sessions not prepared")
    cloud = hasattr(fixture, "authorization")
    containers = None
    if cloud:
        compute = {"origin": fixture.origin, "revision": fixture.revision, **fixture.runtime_profile}
    else:
        app = os.environ["JOINPAL_B_APP_CONTAINER"]
        mysql = docker("ps", "--filter", f"label=com.docker.compose.project=joinpal-{fixture.run_id}",
                       "--filter", "label=com.docker.compose.service=mysql", "--format", "{{.ID}}")
        if not mysql or "\n" in mysql:
            raise ValueError("ST56 fixture unavailable: dedicated MySQL not found")
        containers = (app, mysql)
        compute = {"docker": docker("info", "--format", "{{.ServerVersion}} {{.NCPU}} {{.MemTotal}}"),
                   "containers": docker("inspect", "--format",
                     "{{.Name}} {{.Image}} {{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}", *containers).splitlines()}
    fixture.write("environment.json", dict(
        locust=locust_version, logical_cpus=psutil.cpu_count(), host_memory=psutil.virtual_memory().total,
        platform=sys.platform, worker_count=1,
        mysql=fixture.rows("SELECT VERSION() AS version, @@max_connections AS max_connections"),
        monotonic=time.monotonic(), utc=datetime.now(timezone.utc).isoformat(), **compute))
    fixture.write("seed.json", baseline)
    load = Load(fixture, actors, pilot, diagnose)
    env = Environment(user_classes=[Member, Host], host=fixture.origin, stop_timeout=11)
    env.st56 = load
    runner = env.create_local_runner()
    writer = StatsCSVFileWriter(env, [.50, .95, .99], str(fixture.output / "locust"), full_history=True)
    csv_worker = gevent.spawn(writer.stats_writer)
    observer = gevent.spawn(resources, load, containers)
    health = gevent.spawn(health_watch, load)
    warm_seconds, ramp_seconds, steady_seconds = (3, 5, 30) if pilot else (30, 60, 300)
    initial = time.monotonic()
    with requests.Session() as warm:
        warm.trust_env = False
        warm.headers.update(load.headers)
        warm.cookies.set(COOKIE, actors["member"][0].user.token, path="/api")
        for tick in range(warm_seconds):
            gevent.sleep(max(0, initial + tick - time.monotonic()))
            try:
                with gevent.Timeout(3):
                    warm.get(fixture.origin + "/api/state", timeout=3)
            except (requests.RequestException, gevent.Timeout):
                load.fail("warmup_unavailable")
                break
        gevent.sleep(max(0, initial + warm_seconds - time.monotonic()))
    load.phase = "ramp"
    # Initialize Locust once; then add the exact role counts on a monotonic schedule.
    # Its relative spawn sleeps can drift past the fixed ramp deadline on Windows.
    runner.start(0, spawn_rate=1)
    runner.spawning_greenlet.get()
    start = time.monotonic()

    def wait_until(end):
        while time.monotonic() < end and not load.stop_reason:
            now = time.monotonic()
            load.check_recent(now)
            load.timeline.append(dict(elapsed=round(now - start, 3), phase=load.phase,
                                      users=runner.user_count, roles=dict(runner.user_classes_count)))
            gevent.sleep(min(.5, max(0, end - now)))

    for tick in range(1, ramp_seconds + 1):
        wait_until(start + tick)
        if load.stop_reason:
            break
        targets = {"Member": (count * 4 // 5) * tick // ramp_seconds,
                   "Host": (count // 5) * tick // ramp_seconds}
        active = runner.user_classes_count
        runner.spawn_users({role: total - active.get(role, 0) for role, total in targets.items()})
    steady_start = time.monotonic()
    roles = dict(runner.user_classes_count)
    achieved = (runner.user_count == count and roles.get("Member") == count * 4 // 5 and roles.get("Host") == count // 5
                and steady_start <= start + ramp_seconds + 1)
    if not load.stop_reason:
        if achieved:
            load.phase = "steady"
            wait_until(steady_start + steady_seconds)
        else:
            load.fail("fixture_active_role_counts")
    stopped = time.monotonic()
    was_steady = load.phase == "steady"
    load.phase = "unload"  # The request path cannot start any more work.
    probe_job = gevent.spawn(recovery, load, probes, password, event_id, stopped, 5 if pilot else 30,
                            50 if pilot else 300)
    stop_job = gevent.spawn(runner.stop)
    stop_job.get()
    restored = probe_job.get()
    load.phase = "complete"
    observer.join(timeout=10)
    health.kill()
    gevent.sleep(1.1)  # Let the native CSV writer take a final sample.
    csv_worker.kill()
    for name in ("requests", "stats_history", "failures", "exceptions"):
        getattr(writer, f"{name}_csv_filehandle").close()
    runner.quit()

    observed = [row for row in load.rows if row["phase"] == "steady"]
    duration = stopped - steady_start if was_steady else 0
    reconcile_result = reconcile(fixture, baseline, seeded, (row for row in load.rows if row.get("target")))
    fixture.write("reconciliation.json", reconcile_result)
    fixture.write("timeline.json", load.timeline)
    for kind in KINDS:
        count_for_kind = sum(row["operation"] == kind for row in observed)
        print(f"{kind} {count_for_kind}", flush=True)
    tasks = {kind: metrics([row for row in observed if row["operation"] == kind], duration) for kind in KINDS}
    total = metrics(observed, duration)
    invariant = all(reconcile_result["checks"].values())
    required_metrics = ("resources.jsonl",) if cloud else ("pool.jsonl", "resources.jsonl")
    monitored = all((fixture.output / name).stat().st_size > 0 for name in required_metrics)
    setup_invalid = bool(load.stop_reason and load.stop_reason.startswith("fixture_")) or bool(runner.exceptions) or not monitored
    stable = (not load.stop_reason and not setup_invalid and achieved and duration >= steady_seconds
              and all(row["requests"] and row["p95_seconds"] <= 3 for row in tasks.values())
              and total["failure_rate"] is not None and total["failure_rate"] < .05 and invariant)
    return dict(case="ST-05/06", pilot=pilot, diagnose=diagnose, users=count, round=round_number, actual_roles=roles,
                disposition="stable" if stable else "invalid" if setup_invalid else "unstable",
                stop_reason=load.stop_reason, stop_window=load.stop_window,
                start=start, steady_start=steady_start, stopped=stopped,
                warmup_seconds=warm_seconds, ramp_seconds=ramp_seconds,
                requested_seconds=steady_seconds, observed_seconds=round(duration, 3), steady=total, operations=tasks,
                phase_outcomes=dict(Counter(f"{row['phase']}/{row['outcome']}" for row in load.rows)),
                http_statuses=dict(Counter(str(row["http"]) for row in observed)), hot_counts=reconcile_result["hot_counts"],
                reconciliation_counts=reconcile_result["counts"], checks=reconcile_result["checks"],
                recovery={**restored, "database_consistent": invariant, "post_restore_pf01_pf02": "NOT_RUN"},
                passed=stable and restored["success"] and invariant)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", type=int, choices=(100, 200, 300, 400, 500, 1000), required=True)
    parser.add_argument("--round", type=int, choices=(1, 2, 3), required=True)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--cloud-run", help="Dedicated acceptance schema suffix provisioned by setup-acceptance.ps1")
    parser.add_argument("--diagnose", action="store_true")
    args = parser.parse_args()
    if args.cloud_run:
        return run_cloud(args)
    fixture = Fixture()
    try:
        result = run(fixture, 10 if args.pilot else args.users, args.round, args.pilot, args.diagnose)
        fixture.write("result.json", result)
        if result["disposition"] == "invalid":
            print("ST56 fixture unavailable")
        return int(not result["passed"])
    finally:
        fixture.close()


def run_cloud(args):
    from st_cloud import CloudFixture
    from run_local import Run

    sys.stdout.reconfigure(encoding="utf-8")
    count = 10 if args.pilot else args.users
    report = Run("ST-05-06-CLOUD", f"JoinPal ST-05／06 隔離雲端 {count} 人第 {args.round} 輪")
    fixture = None
    try:
        with sql_proxy(report) as port:
            fixture = CloudFixture(report, performance_run=args.cloud_run, proxy_port=port)
            result = run(fixture, count, args.round, args.pilot, args.diagnose)
            result["revision"] = fixture.revision
            fixture.write("result.json", result)
            fixture.close()
            fixture = None
        label = {"stable": "PASS", "unstable": "FAIL", "invalid": "BLOCKED"}[result["disposition"]]
        report.record("ST-05", label, format_result(result))
        report.record("ST-06 恢復探測", "PASS" if result["recovery"]["success"] else "FAIL",
                      f"第二次成功 {result['recovery']['sustained_success_seconds']} 秒；正式判定另含乾淨資料 PF 複跑")
    except (Exception, KeyboardInterrupt) as error:
        report.record("ST-05／06", "BLOCKED", f"雲端執行未完成（{type(error).__name__}）")
        trace = [f"{Path(frame.filename).name}:{frame.lineno} {frame.name}"
                 for frame in traceback.extract_tb(error.__traceback__)]
        (report.logs / "runner-error.json").write_text(json.dumps({
            "type": type(error).__name__, "errno": getattr(error, "errno", None), "frames": trace,
        }, indent=2), encoding="utf-8")
        print(f"ST-05／06 {type(error).__name__}", flush=True)
    finally:
        if fixture:
            fixture.close()
        status = report.write_report()
        with report.report.open("a", encoding="utf-8") as file:
            command = f"python tests/system/st56.py --cloud-run {args.cloud_run} --users {args.users} --round {args.round}"
            file.write(f"\n- 重跑指令 `{command}{' --pilot' if args.pilot else ''}`。使用全新的等價驗收資料庫。\n")
            for item in sorted(report.logs.iterdir()):
                if item.is_file():
                    file.write(f"- [{item.name}](../test-runs/{report.run_id}/{item.name})\n")
    return int(status != "PASS")


@contextmanager
def sql_proxy(report):
    from sys04_cloud import OPERATOR, PROJECT, REGION, SOURCE

    binary = Path(__file__).resolve().parents[2] / "output/test-runs/tools/cloud-sql-proxy-2.28.2.exe"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with (report.logs / "sql-proxy.log").open("wb") as log:
        child = subprocess.Popen([str(binary), "--gcloud-auth", "--address=127.0.0.1", f"--port={port}",
                                  f"{PROJECT}:{REGION}:{SOURCE}"],
                                 env={**os.environ, "CLOUDSDK_CORE_ACCOUNT": OPERATOR, "CLOUDSDK_CORE_PROJECT": PROJECT},
                                 stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            until = time.monotonic() + 40
            while time.monotonic() < until and child.poll() is None:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    gevent.sleep(.2)
            else:
                raise RuntimeError("The isolated Cloud SQL Auth Proxy did not become ready.")
            yield port
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)


def format_result(result):
    return (f"{result['steady']['requests']} 筆，{result['observed_seconds']} 秒，"
            f"停止原因 {result['stop_reason'] or '完成'}")


if __name__ == "__main__":
    raise SystemExit(main())
