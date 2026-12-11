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
    output = Path(os.environ["JOINPAL_B_ARTIFACTS"]) / "pool.jsonl"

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
def monitor(fixture):
    try:
        import psutil
    except ImportError:
        packaged = Path(__file__).resolve().parents[2] / "output/test-runs/.person-b-deps"
        sys.path.append(str(packaged))
        import psutil

    app = psutil.Process(int(os.environ["JOINPAL_B_APP_PID"]))
    # On Windows the venv launcher can be an idle parent of the actual server.
    children = app.children(recursive=True)
    if len(children) == 1:
        app = children[0]
    generator = psutil.Process()
    app.cpu_percent()
    generator.cpu_percent()
    mysql = docker("ps", "--filter", f"label=com.docker.compose.project=joinpal-{fixture.run_id}",
                   "--filter", "label=com.docker.compose.service=mysql", "--format", "{{.ID}}")
    if not mysql or "\n" in mysql:
        raise RuntimeError("Could not resolve the disposable MySQL container for this run")
    fixture.write("environment.json", dict(
        host=dict(logical_cpus=psutil.cpu_count(), memory_bytes=psutil.virtual_memory().total, os=sys.platform),
        worker_count=1, app_pid=app.pid, generator_pid=generator.pid, psutil=psutil.__version__,
        httpx=httpx.__version__, port=fixture.origin.rsplit(":", 1)[1],
        docker_engine=docker("info", "--format", "{{.ServerVersion}} {{.NCPU}} CPUs {{.MemTotal}} bytes"),
        mysql_container=docker("inspect", "--format",
            "{{.Config.Image}} {{.Image}} memory={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}}", mysql),
        mysql=fixture.rows("SELECT VERSION() AS version, @@max_connections AS max_connections"),
    ))
    stop = Event()
    totals = dict(samples=0, mysql=0, docker=0, health=0)

    def collect():
        with (fixture.output / "resources.jsonl").open("w", encoding="utf-8", buffering=1) as file:
            with httpx.Client(base_url=fixture.origin, trust_env=False, timeout=2) as observer:
                while not stop.is_set():
                    net = psutil.net_io_counters()
                    row = dict(at=time.monotonic(), utc_epoch=time.time(),
                               host_cpu_percent=psutil.cpu_percent(), host_memory=psutil.virtual_memory()._asdict(),
                               host_net_bytes=dict(sent=net.bytes_sent, received=net.bytes_recv),
                               app_cpu_percent=app.cpu_percent(), app_rss=app.memory_info().rss,
                               generator_cpu_percent=generator.cpu_percent(), generator_rss=generator.memory_info().rss)
                    try:
                        status = fixture.rows("SELECT VARIABLE_NAME, VARIABLE_VALUE FROM performance_schema.global_status "
                                              "WHERE VARIABLE_NAME IN ('Threads_connected', 'Threads_running', "
                                              "'Innodb_row_lock_waits', 'Innodb_row_lock_time', 'Max_used_connections')")
                        row["mysql_at"] = time.monotonic()
                        row["mysql"] = {r["VARIABLE_NAME"].lower(): int(r["VARIABLE_VALUE"]) for r in status}
                        row["mysql"]["current_data_lock_waits"] = fixture.rows(
                            "SELECT COUNT(*) AS total FROM performance_schema.data_lock_waits")[0]["total"]
                        totals["mysql"] += 1
                    except Exception as error:
                        row["mysql_error"] = type(error).__name__
                    try:
                        response = observer.get("/api/health")
                        row["health"] = response.status_code
                        row["health_mysql"] = response.status_code == 200 and response.json().get("database") == "mysql"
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

    observer = Thread(target=collect, daemon=True, name="pf01-resource-monitor")
    observer.start()
    try:
        yield totals
    finally:
        stop.set()
        observer.join(timeout=15)
