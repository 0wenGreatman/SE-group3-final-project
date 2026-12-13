"""Local PF-01 measurements. Only the test factory instruments the app pool."""

import asyncio
from contextlib import asynccontextmanager, contextmanager, suppress
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Lock, Thread
import time

import httpx


def monitoring_coverage(output, clock, expected_workers):
    def read(path):
        if not path.exists():
            return []
        with path.open(encoding="utf-8") as file:
            return [json.loads(line) for line in file]

    resources = read(output / "resources.jsonl")
    pools = sorted(output.glob("pool-*.jsonl"))
    timings = {
        "resources": [row["at"] for row in resources],
        "mysql": [row["mysql_at"] for row in resources if "mysql_at" in row],
        "docker": [row["docker_at"] for row in resources if "docker_at" in row],
        "health": [row["health_at"] for row in resources if "health_at" in row],
    }
    timings.update({path.stem: [row["at"] for row in read(path)] for path in pools})
    phases = {"ramp": (clock["start"], clock["steady_start"]),
              "steady": (clock["steady_start"], clock["steady_end"])}
    coverage = {}
    for phase, (start, end) in phases.items():
        coverage[phase] = {}
        for source, timestamps in timings.items():
            points = sorted(timestamp for timestamp in timestamps if start <= timestamp < end)
            boundaries = [start, *points, end]
            coverage[phase][source] = dict(samples=len(points), max_gap_seconds=max(
                after - before for before, after in zip(boundaries, boundaries[1:])))
    # Allow up to three nominal five-second resource intervals between usable samples.
    complete = len(pools) == expected_workers and all(
        source["samples"] and source["max_gap_seconds"] <= 15
        for phase in coverage.values() for source in phase.values())
    return dict(phases=coverage, expected_workers=expected_workers, observed_workers=len(pools), complete=complete)


def make_app():
    from app.main import create_app

    app = create_app()
    pool = app.state.db.engine.pool
    connect = pool.connect
    mutex = Lock()
    durations = []
    pending = peak_pending = peak_checked_out = 0

    def measured_connect():
        nonlocal pending, peak_pending, peak_checked_out
        started = time.monotonic()
        with mutex:
            pending += 1
            peak_pending = max(peak_pending, pending)
        try:
            return connect()
        finally:
            with mutex:
                pending -= 1
                peak_checked_out = max(peak_checked_out, pool.checkedout())
                durations.append(time.monotonic() - started)

    pool.connect = measured_connect
    original = app.router.lifespan_context
    output = Path(os.environ["JOINPAL_B_ARTIFACTS"]) / f"pool-{os.getpid()}.jsonl"

    async def report():
        nonlocal peak_pending, peak_checked_out
        with output.open("w", encoding="utf-8", buffering=1) as file:
            while True:
                await asyncio.sleep(2)
                with mutex:
                    ordered = sorted(durations)
                    durations.clear()
                    sample = dict(at=time.monotonic(), checked_out=pool.checkedout(), pool_status=pool.status(),
                                  peak_checked_out=peak_checked_out, peak_acquiring=peak_pending,
                                  acquisitions=len(ordered),
                                  acquisition_p95_seconds=ordered[math.ceil(len(ordered) * .95) - 1] if ordered else None)
                    peak_pending, peak_checked_out = pending, pool.checkedout()
                file.write(json.dumps(sample) + "\n")

    @asynccontextmanager
    async def lifespan(instance):
        async with original(instance):
            observer = asyncio.create_task(report())
            try:
                yield
            finally:
                observer.cancel()
                with suppress(asyncio.CancelledError):
                    await observer

    app.router.lifespan_context = lifespan
    return app


def docker(*parts):
    return subprocess.check_output(["docker", *parts], text=True, encoding="utf-8",
                                   stderr=subprocess.DEVNULL, timeout=5).strip()


@contextmanager
def monitor(fixture, expected_workers):
    try:
        import psutil
    except ImportError:
        packaged = Path(__file__).resolve().parents[2] / "output/test-runs/.person-b-deps"
        sys.path.append(str(packaged))
        import psutil

    # Each app lifespan creates a unique pool file. Use those PIDs instead of the Uvicorn supervisor.
    deadline = time.monotonic() + 10
    pools = sorted(fixture.output.glob("pool-*.jsonl"))
    while len(pools) < expected_workers and time.monotonic() < deadline:
        time.sleep(0.1)
        pools = sorted(fixture.output.glob("pool-*.jsonl"))
    if len(pools) != expected_workers:
        raise RuntimeError(f"Expected {expected_workers} monitored FastAPI workers, found {len(pools)}")
    apps = [psutil.Process(int(path.stem.removeprefix("pool-"))) for path in pools]
    generator = psutil.Process()
    for app in apps:
        app.cpu_percent()
    generator.cpu_percent()
    mysql = docker("ps", "--filter", f"label=com.docker.compose.project=joinpal-{fixture.run_id}",
                   "--filter", "label=com.docker.compose.service=mysql", "--format", "{{.ID}}")
    if not mysql or "\n" in mysql:
        raise RuntimeError("Could not resolve the disposable MySQL container for this run")
    fixture.write("environment.json", dict(
        host=dict(logical_cpus=psutil.cpu_count(), memory_bytes=psutil.virtual_memory().total, os=sys.platform),
        worker_count=len(apps), app_pids=[app.pid for app in apps], generator_pid=generator.pid, psutil=psutil.__version__,
        httpx=httpx.__version__, port=fixture.origin.rsplit(":", 1)[1],
        docker_engine=docker("info", "--format", "{{.ServerVersion}} {{.NCPU}} CPUs {{.MemTotal}} bytes"),
        mysql_container=docker("inspect", "--format",
            "{{.Config.Image}} {{.Image}} memory={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}}", mysql),
        mysql=fixture.rows("SELECT VERSION() AS version, @@max_connections AS max_connections"),
    ))
    stop = Event()
    totals = dict(samples=0, mysql=0, docker=0, health=0, observer_error=None)

    def collect():
        with (fixture.output / "resources.jsonl").open("w", encoding="utf-8", buffering=1) as file:
            with httpx.Client(base_url=fixture.origin, trust_env=False, timeout=2) as observer:
                while not stop.is_set():
                    net = psutil.net_io_counters()
                    workers = [dict(pid=app.pid, cpu_percent=app.cpu_percent(), rss=app.memory_info().rss)
                               for app in apps]
                    row = dict(at=time.monotonic(), utc_epoch=time.time(),
                               host_cpu_percent=psutil.cpu_percent(), host_memory=psutil.virtual_memory()._asdict(),
                               host_net_bytes=dict(sent=net.bytes_sent, received=net.bytes_recv),
                               app_workers=workers, app_cpu_percent=sum(worker["cpu_percent"] for worker in workers),
                               app_rss=sum(worker["rss"] for worker in workers),
                               generator_cpu_percent=generator.cpu_percent(), generator_rss=generator.memory_info().rss)
                    try:
                        status = fixture.rows("SELECT VARIABLE_NAME, VARIABLE_VALUE FROM performance_schema.global_status "
                                              "WHERE VARIABLE_NAME IN ('Threads_connected', 'Threads_running', "
                                              "'Innodb_row_lock_waits', 'Innodb_row_lock_time', 'Max_used_connections')")
                        mysql_status = {r["VARIABLE_NAME"].lower(): int(r["VARIABLE_VALUE"]) for r in status}
                        mysql_status["current_data_lock_waits"] = fixture.rows(
                            "SELECT COUNT(*) AS total FROM performance_schema.data_lock_waits")[0]["total"]
                        row.update(mysql_at=time.monotonic(), mysql=mysql_status)
                        totals["mysql"] += 1
                    except Exception as error:
                        row["mysql_error"] = type(error).__name__
                    row["health_at"] = time.monotonic()
                    try:
                        response = observer.get("/api/health")
                        row["health"] = response.status_code
                        body = response.json() if response.status_code == 200 else None
                        row["health_mysql"] = isinstance(body, dict) and body.get("database") == "mysql"
                    except (ValueError, httpx.HTTPError) as error:
                        row["health_error"] = type(error).__name__
                    totals["health"] += 1
                    try:
                        row["docker_mysql"] = json.loads(docker("stats", "--no-stream", "--format", "{{json .}}", mysql))
                        row["docker_at"] = time.monotonic()
                        totals["docker"] += 1
                    except (OSError, ValueError, subprocess.SubprocessError) as error:
                        row["docker_error"] = type(error).__name__
                    file.write(json.dumps(row) + "\n")
                    totals["samples"] += 1
                    stop.wait(max(0, 5 - (time.monotonic() - row["at"])))

    def observe():
        try:
            collect()
        except (OSError, psutil.Error) as error:
            totals["observer_error"] = type(error).__name__

    observer = Thread(target=observe, daemon=True, name="pf01-resource-monitor")
    observer.start()
    try:
        yield totals
    finally:
        stop.set()
        observer.join(timeout=15)
        if observer.is_alive():
            totals["observer_error"] = "shutdown_timeout"
