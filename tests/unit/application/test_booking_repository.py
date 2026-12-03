from datetime import UTC, datetime, timedelta
from uuid import uuid4

from saunavuoro.domain.booking import Booking
from saunavuoro.infrastructure.persistence.in_memory import (
    InMemoryBookingRepository,
)

START = datetime(2026, 12, 2, 16, 0, tzinfo=UTC)


def test_repository_finds_partial_overlap() -> None:
    repository = InMemoryBookingRepository()

    booking = Booking(
        sauna_id=uuid4(),
        apartment_id=uuid4(),
        starts_at=START,
        ends_at=START + timedelta(minutes=90),
    )

    repository.add(booking)

    found = repository.list_by_sauna(
        booking.sauna_id,
        START + timedelta(hours=1),
        START + timedelta(hours=2),
    )

    assert found == [booking]


def test_repository_excludes_consecutive_bookings() -> None:
    repository = InMemoryBookingRepository()

    booking = Booking(
        sauna_id=uuid4(),
        apartment_id=uuid4(),
        starts_at=START,
        ends_at=START + timedelta(hours=1),
    )

    repository.add(booking)

    found = repository.list_by_sauna(
        booking.sauna_id,
        START + timedelta(hours=1),
        START + timedelta(hours=2),
    )

    assert found == []


def test_repository_excludes_other_saunas() -> None:
    repository = InMemoryBookingRepository()

    booking = Booking(
        sauna_id=uuid4(),
        apartment_id=uuid4(),
        starts_at=START,
        ends_at=START + timedelta(hours=1),
    )

    repository.add(booking)

    found = repository.list_by_sauna(
        uuid4(),
        START,
        START + timedelta(hours=1),
    )

    assert found == []


def test_repository_finds_booking_containing_requested_range() -> None:
    repository = InMemoryBookingRepository()

    booking = Booking(
        sauna_id=uuid4(),
        apartment_id=uuid4(),
        starts_at=START,
        ends_at=START + timedelta(hours=3),
    )

    repository.add(booking)

    found = repository.list_by_sauna(
        booking.sauna_id,
        START + timedelta(hours=1),
        START + timedelta(hours=2),
    )

    assert found == [booking]


def test_apartment_booking_range_excludes_end_boundary() -> None:
    repository = InMemoryBookingRepository()

    booking = Booking(
        sauna_id=uuid4(),
        apartment_id=uuid4(),
        starts_at=START,
        ends_at=START + timedelta(hours=1),
    )

    repository.add(booking)

    found = repository.list_by_apartment(
        booking.apartment_id,
        START - timedelta(days=7),
        START,
    )

    assert found == []
