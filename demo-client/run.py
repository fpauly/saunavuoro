"""Start everything for the demo with one command.

Starts the database, runs the migrations, adds the seed data and serves the API together with
the demo page. Run it from the repository root with the virtual environment activated:

    python demo-client/run.py

Then open http://localhost:8000/ (demo page) or http://localhost:8000/docs (Swagger UI).
DB_PORT and DATABASE_URL are read from .env, like the rest of the project.
"""

import contextlib
import os
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
PORT = os.environ.get("PORT", "8000")


def run(*command: str) -> None:
    subprocess.run(command, cwd=ROOT, check=True)


def wait_for_database(seconds: int = 60) -> None:
    check = ("docker", "compose", "exec", "-T", "db", "pg_isready", "-U", "saunavuoro")
    for _ in range(seconds):
        if subprocess.run(check, cwd=ROOT, capture_output=True).returncode == 0:
            return
        time.sleep(1)
    sys.exit("The database did not start. Check `docker compose logs db`.")


def main() -> None:
    load_dotenv(ROOT / ".env")
    run("docker", "compose", "up", "-d", "db")
    wait_for_database()
    run(sys.executable, "-m", "alembic", "upgrade", "head")
    run(sys.executable, "scripts/seed.py")

    paths = [str(HERE), os.environ.get("PYTHONPATH", "")]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in paths if p)}
    print(f"\nDemo page: http://localhost:{PORT}/   Swagger UI: http://localhost:{PORT}/docs")
    print("Press Ctrl+C to stop. The database keeps running: `docker compose stop db`.\n")
    with contextlib.suppress(KeyboardInterrupt):
        subprocess.run(
            (sys.executable, "-m", "uvicorn", "serve:app", "--port", PORT), cwd=ROOT, env=env
        )


if __name__ == "__main__":
    main()
