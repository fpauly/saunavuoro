from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from saunavuoro.domain.booking import Booking
from saunavuoro.domain.errors import RuleViolationError


START = datetime(2026, 12, 1, 16, 0, tzinfo=timezone.utc)
END = START + timedelta(hours=1)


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
    with pytest.raises(RuleViolationError, match="Booking must end after it starts."):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START,
            ends_at=START - timedelta(hours=1),
        )


def test_booking_end_equals_start() -> None:
    with pytest.raises(RuleViolationError, match="Booking must end after it starts."):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START,
            ends_at=START,
        )


def test_booking_start_without_timezone() -> None:
    with pytest.raises(
        RuleViolationError, match="Booking start time must include timezone information."
    ):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START.replace(tzinfo=None),
            ends_at=END,
        )


def test_booking_end_without_timezone() -> None:
    with pytest.raises(
        RuleViolationError, match="Booking end time must include timezone information."
    ):
        Booking(
            sauna_id=uuid4(),
            apartment_id=uuid4(),
            starts_at=START,
            ends_at=END.replace(tzinfo=None),
        )
