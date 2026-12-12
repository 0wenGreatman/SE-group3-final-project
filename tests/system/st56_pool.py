"""Sample the real app's SQLAlchemy pool inside the local deployment image."""

import asyncio
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from hashlib import blake2s
import json
import math
import os
import sys
from threading import Lock
import time

from sqlalchemy import event

from app.main import create_app


class RequestTrace:
    def __init__(self, app, current, output):
        self.app = app
        self.current = current
        self.output = output

    async def __call__(self, scope, receive, send):
        trace_id = next((value for key, value in scope.get("headers", ())
                         if key == b"x-joinpal-st56-trace"), b"")
        if scope["type"] != "http" or not trace_id.isdigit() or len(trace_id) > 9:
            await self.app(scope, receive, send)
            return

        started = time.monotonic()
        row = dict(request_id=int(trace_id), received_utc=time.time(), response_status=None, body_bytes=0,
                   pool_acquisitions=0, pool_seconds=0.0, pool_max_seconds=0.0, sql_count=0, sql_execute_seconds=0.0)
        if scope["path"] == "/api/state":
            row.update(snapshot_queries=[], connection_holds=[])
        token = self.current.set(row)

        async def measured_send(message):
            if message["type"] == "http.response.start":
                row["response_status"] = message["status"]
                row["headers_seconds"] = time.monotonic() - started
            elif message["type"] == "http.response.body":
                row["body_bytes"] += len(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, receive, measured_send)
        finally:
            self.current.reset(token)
            row["elapsed_seconds"] = time.monotonic() - started
            self.output.write(json.dumps(row) + "\n")


def trace_service(app, current):
    engine = app.state.db.engine
    service = app.state.service

    @event.listens_for(engine.pool, "checkout")
    def checkout(connection, record, proxy):
        row = current.get()
        if row is not None and "connection_holds" in row:
            hold = dict(stage=row.get("snapshot_stage"), seconds=None)
            record.record_info["st56_hold"] = (time.monotonic(), hold)
            row["connection_holds"].append(hold)

    @event.listens_for(engine.pool, "checkin")
    def checkin(connection, record):
        started_and_hold = record.record_info.pop("st56_hold", None)
        if started_and_hold is not None:
            started, hold = started_and_hold
            hold["seconds"] = time.monotonic() - started

    @event.listens_for(engine, "before_cursor_execute")
    def before_execute(conn, cursor, statement, parameters, context, executemany):
        row = current.get()
        if row is None:
            return
        if "snapshot_queries" in row:
            frame = sys._getframe(1)
            while frame is not None:
                module = frame.f_globals.get("__name__", "")
                if module.startswith("app."):
                    break
                frame = frame.f_back
            origin = f"{module}.{frame.f_code.co_name}:{frame.f_lineno}" if frame is not None else "driver"
            template = context.compiled.string if context.compiled is not None else statement
            context.st56_query = dict(origin=origin, fingerprint=blake2s(template.encode(), digest_size=8).hexdigest(),
                                      stage=row.get("snapshot_stage"))
        context.st56_started = time.monotonic()

    @event.listens_for(engine, "after_cursor_execute")
    def after_execute(conn, cursor, statement, parameters, context, executemany):
        row = current.get()
        if row is not None:
            elapsed = time.monotonic() - context.st56_started
            row["sql_count"] += 1
            row["sql_execute_seconds"] += elapsed
            if "snapshot_queries" in row:
                row["snapshot_queries"].append(dict(context.st56_query, seconds=elapsed, rows=cursor.rowcount))

    def measured(method, field, stage=None):
        def call(*args, **kwargs):
            row = current.get()
            if row is None:
                return method(*args, **kwargs)
            previous = row.get("snapshot_stage")
            if stage is not None:
                row["snapshot_stage"] = stage
            started = time.monotonic()
            try:
                return method(*args, **kwargs)
            finally:
                row[field] = time.monotonic() - started
                if stage is not None:
                    row["snapshot_stage"] = previous
        return call

    service.sweep = measured(service.sweep, "sweep_seconds", "sweep")
    service._snapshot = measured(service._snapshot, "snapshot_read_seconds")
    service.snapshot = measured(service.snapshot, "snapshot_service_seconds", "snapshot")


def make_app():
    app = create_app()
    pool = app.state.db.engine.pool
    connect = pool.connect
    lock = Lock()
    waits = []
    acquiring = peak = 0
    current = ContextVar("st56_request", default=None)
    diagnose = os.environ.get("JOINPAL_ST56_DIAGNOSE") == "1"

    def measured_connect():
        nonlocal acquiring, peak
        start = time.monotonic()
        with lock:
            acquiring += 1
            peak = max(peak, acquiring)
        try:
            return connect()
        finally:
            elapsed = time.monotonic() - start
            with lock:
                acquiring -= 1
                waits.append(elapsed)
            row = current.get() if diagnose else None
            if row is not None:
                row["pool_acquisitions"] += 1
                row["pool_seconds"] += elapsed
                row["pool_max_seconds"] = max(row["pool_max_seconds"], elapsed)

    async def sample():
        nonlocal peak
        with open("/evidence/pool.jsonl", "w", encoding="utf-8", buffering=1) as file:
            while True:
                await asyncio.sleep(2)
                with lock:
                    ordered = sorted(waits)
                    waits.clear()
                    row = dict(at=time.time(), checked_out=pool.checkedout(), pool_status=pool.status(),
                               pool_limit=pool.size() + pool._max_overflow, peak_acquiring=peak,
                               acquisitions=len(ordered), acquisition_p95_seconds=(
                                   ordered[math.ceil(.95 * len(ordered)) - 1] if ordered else None))
                    peak = acquiring
                file.write(json.dumps(row) + "\n")

    pool.connect = measured_connect
    original = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(instance):
        async with original(instance):
            task = asyncio.create_task(sample())
            try:
                yield
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app.router.lifespan_context = lifespan
    if diagnose:
        trace_service(app, current)
        output = open("/tmp/st56-app-http.jsonl", "w", encoding="utf-8", buffering=1)
        app.add_middleware(RequestTrace, current=current, output=output)
    return app
