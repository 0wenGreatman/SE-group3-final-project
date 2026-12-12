import io
import json
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.pool import QueuePool


@pytest.mark.parametrize("raise_error", [False, True], ids=["ok", "unhandled-error"])
def test_st56_health_trace_records_response_and_times_database_work(monkeypatch, raise_error):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "system"))
    import st56_pool

    clock = SimpleNamespace(seconds=0)

    def advance(seconds):
        clock.seconds += seconds

    class HealthOutput(io.StringIO):
        def write(self, line):
            stage = json.loads(line)["stage"]
            if stage in {"pool_start", "pool_acquired", "sql_start", "sql_done"}:
                advance(5)
            return super().write(line)

    http_output = io.StringIO()
    health_output = HealthOutput()
    outputs = {
        "/tmp/st56-app-http.jsonl": http_output,
        "/tmp/st56-app-health.jsonl": health_output,
        "/evidence/pool.jsonl": io.StringIO(),
    }
    monkeypatch.setenv("JOINPAL_ST56_DIAGNOSE", "1")
    monkeypatch.setattr(st56_pool, "open", lambda path, *args, **kwargs: outputs[path], raising=False)
    monkeypatch.setattr(st56_pool, "time", SimpleNamespace(
        monotonic=lambda: clock.seconds, time=lambda: clock.seconds,
    ))

    engine = create_engine("sqlite://", poolclass=QueuePool, connect_args={"check_same_thread": False})
    pool_connect = engine.pool.connect

    def connect():
        advance(2)
        return pool_connect()

    monkeypatch.setattr(engine.pool, "connect", connect)
    app = FastAPI()

    def unused():
        pass

    app.state.db = SimpleNamespace(engine=engine)
    app.state.service = SimpleNamespace(sweep=unused, snapshot=unused, _snapshot=unused)

    @app.get("/api/health")
    def health():
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
        if raise_error:
            raise RuntimeError("simulated health failure")
        return {"status": "ok"}

    monkeypatch.setattr(st56_pool, "create_app", lambda: app)
    traced = st56_pool.make_app()

    @event.listens_for(engine, "before_cursor_execute")
    def simulate_query_time(*_):
        advance(3)

    try:
        with TestClient(traced, raise_server_exceptions=False) as client:
            response = client.get("/api/health", headers={"X-JoinPal-ST56-Trace": "42"})
    finally:
        engine.dispose()

    expected_status = 500 if raise_error else 200
    assert response.status_code == expected_status
    request = json.loads(http_output.getvalue())
    assert request["request_id"] == 42
    assert request["response_status"] == expected_status
    assert request["pool_seconds"] == 2
    assert request["sql_execute_seconds"] == 3

    stages = {row["stage"]: row for row in map(json.loads, health_output.getvalue().splitlines())}
    assert stages["pool_acquired"]["acquire_seconds"] == 2
    assert stages["sql_done"]["execute_seconds"] == 3
    assert stages["http_headers"]["status"] == expected_status
    assert stages["app_done"]["status"] == expected_status
