"""Serve the instrumented frontend with the normal local acceptance API."""

from pathlib import Path

from app.main import create_app


def make_app():
    frontend = Path(__file__).resolve().parents[3] / "code" / "frontend" / "dist-coverage"
    if not (frontend / "coverage-inventory.json").is_file():
        raise RuntimeError("Build the instrumented frontend before collecting acceptance coverage")
    return create_app(frontend_directory=frontend)
