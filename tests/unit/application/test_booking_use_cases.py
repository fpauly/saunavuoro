from datetime import datetime, time, timedelta
from uuid import uuid4

import pytest

from saunavuoro.application.errors import ConflictError, NotAllowedError
from saunavuoro.application.use_cases.bookings import (
    CancelBooking,
    CheckAvailability,
    CreateBooking,
)
from saunavuoro.application.use_cases.weekly_turns import (
    AssignWeeklyTurn,
    ChangeWeeklyTurn,
)
from saunavuoro.domain.apartment import Apartment
from saunavuoro.domain.booking_rules import default_booking_rules
from saunavuoro.domain.errors import RuleViolationError, SlotTakenError
from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.domain.sauna import Sauna
from saunavuoro.domain.weekly_turn import WeeklyTurn
from saunavuoro.infrastructure.clock import FixedClock
from saunavuoro.infrastructure.persistence.in_memory import InMemoryUnitOfWork

RULES = default_booking_rules()
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=HELSINKI)
START = NOW.replace(hour=18)
END = START + timedelta(hours=1)


@pytest.fixture
def setup() -> tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock]:
    uow = InMemoryUnitOfWork()

    sauna = Sauna(
        name="Test sauna",
        opens_at=time(16, 0),
        closes_at=time(22, 0),
        max_extra_bookings_per_week=1,
        max_days_ahead=14,
        cancellation_deadline_hours=2,
    )

    apartment = Apartment(number="A1")
    clock = FixedClock(NOW)

    with uow:
        uow.saunas.add(sauna)
        uow.apartments.add(apartment)
        uow.commit()

    return uow, sauna, apartment, clock


def test_create_valid_booking(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    booking = CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    with uow:
        assert uow.bookings.get(booking.id) is not None


def test_reject_booking_outside_opening_hours(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    start = NOW.replace(hour=15)

    with pytest.raises(RuleViolationError, match="allowed sauna turn time"):
        CreateBooking(uow, clock, RULES).execute(
            sauna.id,
            apartment.id,
            start,
            start + timedelta(hours=1),
        )


def test_reject_booking_in_past(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    start = START - timedelta(days=1)

    with pytest.raises(RuleViolationError, match="past"):
        CreateBooking(uow, clock, RULES).execute(
            sauna.id,
            apartment.id,
            start,
            start + timedelta(hours=1),
        )


def test_reject_booking_too_far_ahead(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    start = START + timedelta(days=15)

    with pytest.raises(RuleViolationError, match="14 days ahead"):
        CreateBooking(uow, clock, RULES).execute(
            sauna.id,
            apartment.id,
            start,
            start + timedelta(hours=1),
        )


def test_reject_second_booking_in_same_week(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    with pytest.raises(RuleViolationError, match="the limit is 1"):
        CreateBooking(uow, clock, RULES).execute(
            sauna.id,
            apartment.id,
            START + timedelta(days=1),
            END + timedelta(days=1),
        )


def test_bookings_in_another_sauna_do_not_count_towards_the_limit(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup
    other = Sauna(name="Upper sauna", opens_at=time(16, 0), closes_at=time(22, 0))

    with uow:
        uow.saunas.add(other)
        uow.commit()

    CreateBooking(uow, clock, RULES).execute(other.id, apartment.id, START, END)

    booking = CreateBooking(uow, clock, RULES).execute(
        sauna.id,
        apartment.id,
        START + timedelta(days=1),
        END + timedelta(days=1),
    )

    with uow:
        assert uow.bookings.get(booking.id) is not None


def test_allow_booking_in_next_week(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    booking = CreateBooking(uow, clock, RULES).execute(
        sauna.id,
        apartment.id,
        START + timedelta(days=7),
        END + timedelta(days=7),
    )

    with uow:
        assert uow.bookings.get(booking.id) is not None


def test_reject_duplicate_booking(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    second_apartment = Apartment(number="A2")

    with uow:
        uow.apartments.add(second_apartment)
        uow.commit()

    CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    with pytest.raises(SlotTakenError):
        CreateBooking(uow, clock, RULES).execute(sauna.id, second_apartment.id, START, END)


def test_reject_booking_conflicting_with_weekly_turn(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    weekly_turn = WeeklyTurn(
        sauna_id=sauna.id,
        apartment_id=apartment.id,
        weekday=START.weekday(),
        start_time=START.time(),
    )

    with uow:
        uow.weekly_turns.add(weekly_turn)
        uow.commit()

    with pytest.raises(SlotTakenError, match="weekly fixed turn"):
        CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)


def test_cancel_booking_before_deadline(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    booking = CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    CancelBooking(uow, clock).execute(booking.id, apartment.id)

    with uow:
        assert uow.bookings.get(booking.id) is None


def test_reject_cancellation_by_another_apartment(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    booking = CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    with pytest.raises(NotAllowedError):
        CancelBooking(uow, clock).execute(booking.id, uuid4())


def test_reject_cancellation_after_deadline(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    booking = CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    late_clock = FixedClock(START - timedelta(hours=1))

    with pytest.raises(RuleViolationError, match="cancelled at least"):
        CancelBooking(uow, late_clock).execute(booking.id, apartment.id)

    with uow:
        assert uow.bookings.get(booking.id) is not None


def test_booked_slot_is_not_available(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    available = CheckAvailability(uow, clock).execute(sauna.id, START.date())

    assert START.time() not in available
    assert time(19, 0) in available


def test_reject_weekly_turn_conflicting_with_booking(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    with pytest.raises(
        ConflictError,
        match="overlaps with an existing one-off booking",
    ):
        AssignWeeklyTurn(uow, clock).execute(
            sauna.id,
            apartment.id,
            START.weekday(),
            START.time(),
        )

    with uow:
        assert uow.weekly_turns.get_by_apartment(apartment.id) is None


def test_reject_weekly_turn_change_conflicting_with_booking(
    setup: tuple[InMemoryUnitOfWork, Sauna, Apartment, FixedClock],
) -> None:
    uow, sauna, apartment, clock = setup

    weekly_turn = AssignWeeklyTurn(uow, clock).execute(
        sauna.id,
        apartment.id,
        START.weekday(),
        time(17, 0),
    )

    CreateBooking(uow, clock, RULES).execute(sauna.id, apartment.id, START, END)

    with pytest.raises(
        ConflictError,
        match="overlaps with an existing one-off booking",
    ):
        ChangeWeeklyTurn(uow, clock).execute(
            weekly_turn.id,
            sauna.id,
            apartment.id,
            START.weekday(),
            START.time(),
        )

    with uow:
        saved_turn = uow.weekly_turns.get(weekly_turn.id)

        assert saved_turn is not None
        assert saved_turn.start_time == time(17, 0)
