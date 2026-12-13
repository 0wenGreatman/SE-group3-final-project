"""Initialize the schema without seeding, then start the same-origin app."""
import os
import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.db import Database


def main():
    settings = Settings()
    settings.validate()
    db = Database(settings.database_url)
    try:
        # Private-network DNS/database may become available after the app starts.
        for attempt in range(24):
            try:
                with db.engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                break
            except OperationalError:
                if attempt == 23:
                    raise RuntimeError("Database did not become ready") from None
                print("Waiting for database...", flush=True)
                time.sleep(5)
        db.migrate()
        print("Schema ready; existing data preserved.", flush=True)
    finally:
        db.engine.dispose()
    # One Python process uses one CPU. Raise UVICORN_WORKERS only where the container has more than one,
    # since each extra process can hold 15 more database connections.
    workers = os.environ.get("UVICORN_WORKERS", "1")
    if not workers.isdigit() or not 1 <= int(workers) <= 16:
        raise RuntimeError("UVICORN_WORKERS must be a whole number from 1 to 16")
    os.execvp("uvicorn", ["uvicorn", "app.main:app", "--host", "0.0.0.0",
                         "--port", os.environ.get("PORT", "8080"),
                         "--workers", workers, "--no-access-log", "--no-proxy-headers"])


if __name__ == "__main__":
    main()
