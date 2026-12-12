"""run_person_b.app_server stops uvicorn with all of its workers, so the next round can start on the same port, and
starts no round on a port that another service still holds."""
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
import json
import os


async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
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


def test_every_worker_stops_and_the_next_round_gets_the_port(server):
    with run_person_b.app_server(server.run, server.env, server.port, workers=2) as command:
        assert command
        workers = [pid for pid, _ in started_workers(server.pids, 2)]
    assert still_alive(workers) == []
    assert not accepts(server.port)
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


def test_a_port_another_service_holds_blocks_the_round_before_it_starts(server):
    # Say a round before left a service behind: it answers the health check this round waits for.
    other = ThreadingHTTPServer(("127.0.0.1", server.port), Health)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    try:
        with run_person_b.app_server(server.run, server.env, server.port, workers=2) as command:
            assert command is None
        assert [row[:2] for row in server.recorded] == [("啟動 FastAPI", "BLOCKED")]
        assert not server.pids.exists()  # No uvicorn of this round started.
        assert accepts(server.port)  # The other service is left alone.
    finally:
        other.shutdown()
        other.server_close()
