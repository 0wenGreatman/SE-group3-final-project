"""run_person_b.app_server stops uvicorn with all of its workers, so the next round can start on the same port, and
runs no round whose port another service holds, whenever that service took it."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_person_b  # noqa: E402

# Each worker notes its PID and its supervisor's, and answers the health check app_server waits for.
APP = '''
import asyncio
import json
import os


async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                if os.environ.get("EXPECT_PROACTOR"):
                    assert isinstance(asyncio.get_running_loop(), asyncio.ProactorEventLoop)
                with open(os.environ["WORKER_PIDS"], "a", encoding="utf-8") as file:
                    file.write(f"{os.getpid()} {os.getppid()}\\n")
            await send({"type": message["type"] + ".complete"})
            if message["type"] == "lifespan.shutdown":
                return
    await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": json.dumps({"status": "ok", "database": "mysql"}).encode()})


def make():
    return app
'''


@pytest.fixture
def server(tmp_path):
    (tmp_path / "tiny_app.py").write_text(APP, encoding="utf-8")
    pids = tmp_path / "workers.txt"
    env = {**os.environ, "JOINPAL_B_FACTORY": "tiny_app:make", "PYTHONPATH": str(tmp_path), "WORKER_PIDS": str(pids)}
    recorded = []
    run = SimpleNamespace(logs=tmp_path, record=lambda *row: recorded.append(row))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return SimpleNamespace(run=run, env=env, pids=pids, recorded=recorded, port=port)


def started_workers(pids, count):
    """(pid, supervisor pid) of each worker, once `count` of them have started."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        rows = [tuple(map(int, line.split())) for line in pids.read_text(encoding="utf-8").splitlines()] if pids.exists() else []
        if len(rows) >= count:
            return rows
        time.sleep(0.1)
    raise AssertionError(f"{count} workers did not start")


def alive(pid):
    if os.name == "nt":
        # Its "no match" message is in the console's code page, which UTF-8 mode would fail to decode.
        listed = subprocess.run(["tasklist", "/fi", f"PID eq {pid}", "/fo", "csv", "/nh"],
                                capture_output=True, text=True, errors="replace").stdout
        return f'"{pid}"' in listed
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def still_alive(pids, wait=10):
    deadline = time.monotonic() + wait
    while any(alive(pid) for pid in pids) and time.monotonic() < deadline:
        time.sleep(0.1)
    return [pid for pid in pids if alive(pid)]


def accepts(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


@pytest.mark.parametrize("windows_proactor", [False, True] if os.name == "nt" else [False])
def test_every_worker_stops_and_the_next_round_gets_the_port(server, windows_proactor):
    if windows_proactor:
        server.env["EXPECT_PROACTOR"] = "1"
    with run_person_b.app_server(server.run, server.env, server.port, workers=2,
                                 windows_proactor=windows_proactor) as command:
        assert command
        workers = [pid for pid, _ in started_workers(server.pids, 2)]
    assert still_alive(workers) == []
    assert not accepts(server.port)
    server.env.pop("EXPECT_PROACTOR", None)
    with run_person_b.app_server(server.run, server.env, server.port) as command:
        assert command
    assert server.recorded == []


def test_workers_are_stopped_after_their_supervisor_was_killed(server):
    # The supervisor ends at once and stops none of its workers. On Windows, os.kill is TerminateProcess.
    with run_person_b.app_server(server.run, server.env, server.port, workers=2) as command:
        assert command
        rows = started_workers(server.pids, 2)
        os.kill(rows[0][1], getattr(signal, "SIGKILL", signal.SIGTERM))
    assert still_alive([pid for pid, _ in rows]) == []
    assert not accepts(server.port)
    assert server.recorded == []


def test_a_port_still_served_after_stopping_blocks_the_round(server, monkeypatch):
    stop, listening = run_person_b.stop_server, run_person_b.listening
    left = []
    monkeypatch.setattr(run_person_b, "stop_server", left.append)  # The server is left running.
    monkeypatch.setattr(run_person_b, "listening", lambda port, wait=5: listening(port, wait=0))
    try:
        with run_person_b.app_server(server.run, server.env, server.port) as command:
            assert command
        assert [row[:2] for row in server.recorded] == [("停止 FastAPI", "BLOCKED")]
    finally:
        for process in left:
            stop(process)


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"status": "ok", "database": "mysql"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def serve_health(port):
    """Another service on the port that answers the same health check as JoinPal, without this round's token."""
    other = ThreadingHTTPServer(("127.0.0.1", port), Health)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    return other


def test_a_port_another_service_holds_blocks_the_round_before_it_starts(server):
    # Say a round before left a service behind: it answers the health check this round waits for.
    other = serve_health(server.port)
    try:
        with run_person_b.app_server(server.run, server.env, server.port, workers=2) as command:
            assert command is None
        assert [row[:2] for row in server.recorded] == [("啟動 FastAPI", "BLOCKED")]
        assert not server.pids.exists()  # No uvicorn of this round started.
        assert accepts(server.port)  # The other service is left alone.
    finally:
        other.shutdown()
        other.server_close()


def test_a_port_taken_after_the_check_blocks_the_round_before_its_tests(server, monkeypatch):
    # The port is free when app_server checks it, and another service takes it before uvicorn binds it.
    start, others = run_person_b.start_server, []

    def start_after_another(*args):
        others.append(serve_health(server.port))
        return start(*args)

    monkeypatch.setattr(run_person_b, "start_server", start_after_another)
    try:
        with run_person_b.app_server(server.run, server.env, server.port, workers=2) as command:
            assert command is None
        assert [row[:2] for row in server.recorded] == [("啟動 FastAPI", "BLOCKED")]
        assert accepts(server.port)  # The other service is left alone.
    finally:
        for other in others:
            other.shutdown()
            other.server_close()
    rows = started_workers(server.pids, 0)
    assert still_alive([pid for pid, _ in rows]) == []  # Whatever this round started is stopped.


def test_loopback_listeners_reads_windows_netstat():
    # Windows translates the state column, as this German one; the rows are read without it.
    netstat = """
Aktive Verbindungen

  Proto  Lokale Adresse         Remoteadresse          Status           PID
  TCP    0.0.0.0:135            0.0.0.0:0              ABHÖREN         1032
  TCP    0.0.0.0:15185          0.0.0.0:0              ABHÖREN         4120
  TCP    127.0.0.1:15185        0.0.0.0:0              ABHÖREN         5236
  TCP    127.0.0.1:15185        127.0.0.1:50311        HERGESTELLT     5236
  TCP    127.0.0.1:50311        127.0.0.1:15185        WARTEND         0
  TCP    127.0.0.1:151850       0.0.0.0:0              ABHÖREN         6100
  TCP    192.168.1.5:15185      0.0.0.0:0              ABHÖREN         7000
"""
    assert run_person_b.loopback_listeners(netstat, 15185) == {4120, 5236}
