"""Fill the database with demo data.

Run from the project root after the migrations:

    python scripts/seed.py

The script is idempotent: running it again keeps existing records and only adds
what is missing. Use DATABASE_URL or --database-url to choose the database.
"""

import argparse

from sqlalchemy.exc import SQLAlchemyError

from saunavuoro.infrastructure.clock import SystemClock
from saunavuoro.infrastructure.config import load_settings
from saunavuoro.infrastructure.persistence.database import make_session_factory
from saunavuoro.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from saunavuoro.seed import seed_demo_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed SaunaVuoro with demo data.")
    parser.add_argument(
        "--database-url",
        help="SQLAlchemy database URL. Defaults to DATABASE_URL from the environment.",
    )
    args = parser.parse_args()

    database_url = args.database_url or load_settings().database_url
    session_factory = make_session_factory(database_url)

    try:
        summary = seed_demo_data(
            SqlAlchemyUnitOfWork(session_factory),
            SystemClock(),
        )
    except SQLAlchemyError as exc:
        raise SystemExit(
            "Could not seed the database. Make sure it is running and run "
            "`alembic upgrade head` first."
        ) from exc

    print(f"Seed complete: {summary}.")


if __name__ == "__main__":
    main()
