"""Serve the demo page next to the unchanged API, from one origin (the page calls /api/v1)."""

from pathlib import Path

from fastapi.staticfiles import StaticFiles

from saunavuoro.main import app

app.mount("/", StaticFiles(directory=Path(__file__).parent, html=True), name="demo")
