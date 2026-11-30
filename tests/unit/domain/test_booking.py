from datetime import datetime, time, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from saunavuoro.domain.booking import Booking
from saunavuoro.domain.errors import RuleViolationError
from saunavuoro.domain.sauna import Sauna


HELSINKI = ZoneInfo("Europe/Helsinki")

START = datetime(2026, 12, 1, 16, 0, tzinfo=timezone.utc)
END = START + timedelta(hours=1)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=HELSINKI)


@pytest.fixture
def sauna() -> Sauna:
    return Sauna(
        name="Test sauna",
        opens_at=time(16, 0),
        closes_at=time(22, 0),
        turn_length_minutes=60,
        max_extra_bookings_per_week=1,
        max_days_ahead=14,
        cancellation_deadline_hours=2,
    )


def make_booking(
    sauna: Sauna,
    starts_at: datetime,
    duration: int = 60,
) -> Booking:
    return Booking(
        sauna_id=sauna.id,
        apartment_id=uuid4(),
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=duration),
    )


def test_valid_booking() -> None:
    booking = Booking(
        sauna_id=uuid4(),
        apartment_id=uuid4(),
        starts_at=START,
        ends_at=END,
    )

    assert booking.starts_at == START
    assert booking.ends_at == END


def test_booking_end_before_start() -> None:
    with pytest.raises(
        RuleViolationError,
        match="Booking must end after it starts",
    ):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START,
            ends_at=START - timedelta(hours=1),
        )


def test_booking_end_equals_start() -> None:
    with pytest.raises(
        RuleViolationError,
        match="Booking must end after it starts",
    ):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START,
            ends_at=START,
        )


def test_booking_start_without_timezone() -> None:
    with pytest.raises(
        RuleViolationError,
        match="Booking start time must include timezone information",
    ):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START.replace(tzinfo=None),
            ends_at=END,
        )


def test_booking_end_without_timezone() -> None:
    with pytest.raises(
        RuleViolationError,
        match="Booking end time must include timezone information",
    ):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START,
            ends_at=END.replace(tzinfo=None),
        )


def test_booking_within_opening_hours(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW.replace(hour=18),
    )

    booking.check_fits(sauna)


def test_booking_before_opening_hours(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW.replace(hour=15),
    )

    with pytest.raises(RuleViolationError, match="allowed sauna turn time"):
        booking.check_fits(sauna)


def test_booking_after_closing_hours(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW.replace(hour=22),
    )

    with pytest.raises(RuleViolationError, match="allowed sauna turn time"):
        booking.check_fits(sauna)


def test_booking_invalid_start_time(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW.replace(hour=18, minute=30),
    )

    with pytest.raises(RuleViolationError, match="allowed sauna turn time"):
        booking.check_fits(sauna)


def test_booking_invalid_duration(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW.replace(hour=18),
        duration=90,
    )

    with pytest.raises(RuleViolationError, match="Booking duration"):
        booking.check_fits(sauna)


def test_booking_in_past(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW - timedelta(hours=1),
    )

    with pytest.raises(RuleViolationError, match="past"):
        booking.check_booking_window(sauna, NOW)


def test_booking_within_allowed_window(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW + timedelta(days=7),
    )

    booking.check_booking_window(sauna, NOW)


def test_booking_too_far_ahead(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW + timedelta(days=15),
    )

    with pytest.raises(RuleViolationError, match="14 days ahead"):
        booking.check_booking_window(sauna, NOW)


def test_booking_at_maximum_days_ahead(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW + timedelta(days=14),
    )

    booking.check_booking_window(sauna, NOW)


def test_cancellation_before_deadline(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW + timedelta(hours=4),
    )

    booking.check_cancellation(sauna, NOW)


def test_cancellation_at_deadline(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW + timedelta(hours=2),
    )

    booking.check_cancellation(sauna, NOW)


def test_cancellation_after_deadline(sauna: Sauna) -> None:
    booking = make_booking(
        sauna,
        NOW + timedelta(hours=1),
    )

    with pytest.raises(RuleViolationError, match="cancelled at least"):
        booking.check_cancellation(sauna, NOW)


def test_overlapping_bookings(sauna: Sauna) -> None:
    first = make_booking(
        sauna,
        NOW.replace(hour=18),
    )

    second = make_booking(
        sauna,
        NOW.replace(hour=18, minute=30),
    )

    assert first.overlaps(second)


def test_consecutive_bookings_do_not_overlap(sauna: Sauna) -> None:
    first = make_booking(
        sauna,
        NOW.replace(hour=18),
    )

    second = make_booking(
        sauna,
        NOW.replace(hour=19),
    )

    assert not first.overlaps(second)


def test_bookings_in_different_saunas_do_not_overlap(
    sauna: Sauna,
) -> None:
    first = make_booking(
        sauna,
        NOW.replace(hour=18),
    )

    second = Booking(
        sauna_id=uuid4(),
        apartment_id=uuid4(),
        starts_at=first.starts_at,
        ends_at=first.ends_at,
    )

    assert not first.overlaps(second)
