"""Seed tests: the same use cases run against the in-memory unit of work."""

from datetime import datetime, timedelta

from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.infrastructure.clock import FixedClock
from saunavuoro.infrastructure.persistence.in_memory import InMemoryUnitOfWork
from saunavuoro.seed import seed_demo_data

CLOCK = FixedClock(datetime(2026, 12, 7, 12, tzinfo=HELSINKI))  # Monday


def test_seed_creates_demo_data() -> None:
    uow = InMemoryUnitOfWork()

    summary = seed_demo_data(uow, CLOCK)

    assert summary.saunas_created == 2
    assert summary.apartments_created == 5
    assert summary.residents_created == 7
    assert summary.weekly_turns_created == 5
    assert summary.bookings_created == 4
    assert len(uow.saunas.list_all()) == 2
    assert len(uow.apartments.list_all()) == 5
    assert len(uow.residents.list_all()) == 7
    assert len(uow.weekly_turns.list_all()) == 5

    upcoming_bookings = sum(
        len(
            uow.bookings.list_by_sauna(
                sauna.id,
                CLOCK.now(),
                CLOCK.now() + timedelta(days=14),
            )
        )
        for sauna in uow.saunas.list_all()
    )
    assert upcoming_bookings == 4


def test_seed_uses_realistic_relations() -> None:
    uow = InMemoryUnitOfWork()
    seed_demo_data(uow, CLOCK)

    apartments = {apartment.number: apartment for apartment in uow.apartments.list_all()}
    residents = {resident.name: resident for resident in uow.residents.list_all()}

    assert residents["Matti Virtanen"].apartment_id == apartments["A 1"].id
    assert residents["Laura Virtanen"].apartment_id == apartments["A 1"].id
    assert residents["Aino Korhonen"].apartment_id == apartments["A 2"].id
    assert residents["Eero Nieminen"].apartment_id == apartments["A 3"].id
    assert residents["Sanna Mäkelä"].apartment_id == apartments["B 1"].id
    assert residents["Juhani Laine"].apartment_id == apartments["B 2"].id
    assert residents["Emilia Laine"].apartment_id == apartments["B 2"].id


def test_seeded_weekly_turns_fit_their_sauna() -> None:
    uow = InMemoryUnitOfWork()
    seed_demo_data(uow, CLOCK)

    weekly_turns = uow.weekly_turns.list_all()

    assert len({turn.apartment_id for turn in weekly_turns}) == len(weekly_turns)
    assert len({(turn.sauna_id, turn.weekday, turn.start_time) for turn in weekly_turns}) == len(
        weekly_turns
    )

    for turn in weekly_turns:
        sauna = uow.saunas.get(turn.sauna_id)
        assert sauna is not None
        turn.check_fits(sauna)


def test_seed_is_idempotent() -> None:
    uow = InMemoryUnitOfWork()

    first = seed_demo_data(uow, CLOCK)
    counts = (
        len(uow.saunas.list_all()),
        len(uow.apartments.list_all()),
        len(uow.residents.list_all()),
        len(uow.weekly_turns.list_all()),
    )

    second = seed_demo_data(uow, CLOCK)

    assert first.total_created == 23
    assert second.total_created == 0
    assert (
        len(uow.saunas.list_all()),
        len(uow.apartments.list_all()),
        len(uow.residents.list_all()),
        len(uow.weekly_turns.list_all()),
    ) == counts
