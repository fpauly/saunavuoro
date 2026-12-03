"""Each booking rule is tested alone, with plain domain objects and no repositories."""

from collections.abc import Sequence
from datetime import datetime, time, timedelta
from uuid import uuid4

import pytest

from saunavuoro.domain.booking import Booking
from saunavuoro.domain.booking_rules import (
    BookingContext,
    NoWeeklyTurnClash,
    StartsOnTurn,
    TurnIsFree,
    WeeklyBookingLimit,
    WithinBookingWindow,
)
from saunavuoro.domain.errors import RuleViolationError, SlotTakenError
from saunavuoro.domain.local_time import HELSINKI, week_of
from saunavuoro.domain.sauna import Sauna
from saunavuoro.domain.weekly_turn import WeeklyTurn

# Tuesday 1 December 2026, 12:00 local time.
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=HELSINKI)

SAUNA = Sauna(
    name="Test sauna",
    opens_at=time(16, 0),
    closes_at=time(22, 0),
    max_extra_bookings_per_week=1,
    max_days_ahead=14,
    cancellation_deadline_hours=2,
)


def make_booking(starts_at: datetime, minutes: int = 60, sauna: Sauna = SAUNA) -> Booking:
    return Booking(
        sauna_id=sauna.id,
        apartment_id=uuid4(),
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=minutes),
    )


def context(
    sauna_bookings: Sequence[Booking] = (),
    weekly_turns: Sequence[WeeklyTurn] = (),
    apartment_week_bookings: Sequence[Booking] = (),
) -> BookingContext:
    return BookingContext(
        sauna=SAUNA,
        now=NOW,
        sauna_bookings=sauna_bookings,
        weekly_turns=weekly_turns,
        apartment_week_bookings=apartment_week_bookings,
    )


# StartsOnTurn


def test_turn_inside_opening_hours_is_accepted() -> None:
    StartsOnTurn().check(make_booking(NOW.replace(hour=18)), context())


@pytest.mark.parametrize(
    "start",
    [time(15), time(22), time(18, 30)],
    ids=["before opening", "at closing", "not on the grid"],
)
def test_start_outside_the_turn_grid_is_rejected(start: time) -> None:
    booking = make_booking(datetime.combine(NOW.date(), start, tzinfo=HELSINKI))

    with pytest.raises(RuleViolationError, match="allowed sauna turn time"):
        StartsOnTurn().check(booking, context())


def test_wrong_duration_is_rejected() -> None:
    with pytest.raises(RuleViolationError, match="Booking duration"):
        StartsOnTurn().check(make_booking(NOW.replace(hour=18), minutes=90), context())


# WithinBookingWindow


def test_booking_in_the_past_is_rejected() -> None:
    with pytest.raises(RuleViolationError, match="past"):
        WithinBookingWindow().check(make_booking(NOW - timedelta(hours=1)), context())


def test_booking_exactly_max_days_ahead_is_accepted() -> None:
    WithinBookingWindow().check(make_booking(NOW + timedelta(days=14)), context())


def test_booking_more_than_max_days_ahead_is_rejected() -> None:
    booking = make_booking(NOW + timedelta(days=14, minutes=1))

    with pytest.raises(RuleViolationError, match="14 days ahead"):
        WithinBookingWindow().check(booking, context())


# NoWeeklyTurnClash


def weekly_turn(weekday: int, start: time) -> WeeklyTurn:
    return WeeklyTurn(sauna_id=SAUNA.id, apartment_id=uuid4(), weekday=weekday, start_time=start)


def test_turn_of_a_weekly_turn_is_taken() -> None:
    booking = make_booking(NOW.replace(hour=18))
    turns = [weekly_turn(NOW.weekday(), time(18))]

    with pytest.raises(SlotTakenError, match="weekly fixed turn"):
        NoWeeklyTurnClash().check(booking, context(weekly_turns=turns))


def test_weekly_turn_on_another_day_or_time_is_no_clash() -> None:
    booking = make_booking(NOW.replace(hour=18))
    turns = [weekly_turn(NOW.weekday() + 1, time(18)), weekly_turn(NOW.weekday(), time(19))]

    NoWeeklyTurnClash().check(booking, context(weekly_turns=turns))


# TurnIsFree


def test_booked_turn_is_taken() -> None:
    booking = make_booking(NOW.replace(hour=18))
    existing = make_booking(NOW.replace(hour=18))

    with pytest.raises(SlotTakenError, match="overlaps"):
        TurnIsFree().check(booking, context(sauna_bookings=[existing]))


def test_next_turn_is_free() -> None:
    booking = make_booking(NOW.replace(hour=18))
    existing = make_booking(NOW.replace(hour=19))

    TurnIsFree().check(booking, context(sauna_bookings=[existing]))


# WeeklyBookingLimit


def test_first_extra_booking_of_the_week_is_accepted() -> None:
    WeeklyBookingLimit().check(make_booking(NOW.replace(hour=18)), context())


def test_booking_over_the_weekly_limit_is_rejected() -> None:
    earlier = make_booking(NOW.replace(hour=17))

    with pytest.raises(RuleViolationError, match="week 49; the limit is 1"):
        WeeklyBookingLimit().check(
            make_booking(NOW.replace(hour=18)), context(apartment_week_bookings=[earlier])
        )


# Calendar week


def test_week_runs_from_monday_to_monday_in_local_time() -> None:
    start, end = week_of(NOW)

    assert start == datetime(2026, 11, 30, tzinfo=HELSINKI)
    assert end == datetime(2026, 12, 7, tzinfo=HELSINKI)


def test_sunday_evening_belongs_to_the_same_week() -> None:
    sunday_evening = datetime(2026, 12, 6, 21, tzinfo=HELSINKI)

    assert week_of(sunday_evening) == week_of(NOW)
