"""Seed integration test against the SQLAlchemy repositories."""

from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.infrastructure.clock import FixedClock
from saunavuoro.infrastructure.persistence import models  # noqa: F401
from saunavuoro.infrastructure.persistence.database import Base
from saunavuoro.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from saunavuoro.seed import seed_demo_data

CLOCK = FixedClock(datetime(2026, 12, 7, 12, tzinfo=HELSINKI))


def make_sql_uow() -> SqlAlchemyUnitOfWork:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return SqlAlchemyUnitOfWork(sessionmaker(bind=engine, expire_on_commit=False))


def test_seed_saves_demo_data_and_can_be_run_again() -> None:
    uow = make_sql_uow()

    first = seed_demo_data(uow, CLOCK)
    second = seed_demo_data(uow, CLOCK)

    assert first.total_created == 23
    assert second.total_created == 0

    with uow as tx:
        assert len(tx.saunas.list_all()) == 2
        assert len(tx.apartments.list_all()) == 5
        assert len(tx.residents.list_all()) == 7
        assert len(tx.weekly_turns.list_all()) == 5
        assert len(
            tx.bookings.list_by_sauna(
                tx.saunas.list_all()[0].id,
                CLOCK.now(),
                CLOCK.now() + timedelta(days=14),
            )
        ) == 3
