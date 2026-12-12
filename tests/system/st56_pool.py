"""Sample the real app's SQLAlchemy pool inside the local deployment image."""

import asyncio
from contextlib import asynccontextmanager, suppress
import json
import math
from threading import Lock
import time

from app.main import create_app


def make_app():
    app = create_app()
    pool = app.state.db.engine.pool
    connect = pool.connect
    lock = Lock()
    waits = []
    acquiring = peak = 0

    def measured_connect():
        nonlocal acquiring, peak
        start = time.monotonic()
        with lock:
            acquiring += 1
            peak = max(peak, acquiring)
        try:
            return connect()
        finally:
            with lock:
                acquiring -= 1
                waits.append(time.monotonic() - start)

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
    return app
