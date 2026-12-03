"""Composition root: the only place where concrete implementations are chosen.

Run with: uvicorn saunavuoro.main:app --reload
"""

from saunavuoro.api.app import create_app
from saunavuoro.domain.booking_rules import default_booking_rules
from saunavuoro.infrastructure.clock import SystemClock
from saunavuoro.infrastructure.config import load_settings
from saunavuoro.infrastructure.persistence.database import make_session_factory
from saunavuoro.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork

settings = load_settings()
session_factory = make_session_factory(settings.database_url)

app = create_app(
    uow_factory=lambda: SqlAlchemyUnitOfWork(session_factory),
    clock=SystemClock(),
    booking_rules=default_booking_rules(),
)
