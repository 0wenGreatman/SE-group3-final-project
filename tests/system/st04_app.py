"""Start the regular FastAPI app with a test-controlled Taipei clock."""

from datetime import datetime
import os
from pathlib import Path

from app import domain, registrations, service
from app.main import create_app


def make_app():
    clock = Path(os.environ["JOINPAL_B_ARTIFACTS"]) / "st04-clock.txt"
    real_now = domain.now

    def controlled_now():
        try:
            return datetime.fromisoformat(clock.read_text(encoding="ascii"))
        except FileNotFoundError:
            return real_now()

    # The routes and the real lifespan worker both use this clock.
    domain.now = registrations.now = service.now = controlled_now
    return create_app()
