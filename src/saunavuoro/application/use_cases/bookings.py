from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from saunavuoro.application.errors import NotAllowedError, NotFoundError
from saunavuoro.application.ports import Clock, UnitOfWork
from saunavuoro.domain.booking import Booking
from saunavuoro.domain.booking_rules import BookingContext, BookingRule
from saunavuoro.domain.local_time import HELSINKI, week_of


class CheckAvailability:
    def __init__(self, uow: UnitOfWork, clock: Clock) -> None:
        self._uow = uow
        self._clock = clock

    def execute(
        self,
        sauna_id: UUID,
        booking_date: date,
    ) -> list[time]:
        with self._uow as uow:
            sauna = uow.saunas.get(sauna_id)

            if sauna is None:
                raise NotFoundError("Sauna", sauna_id)

            start_of_day = datetime.combine(
                booking_date,
                time.min,
                tzinfo=HELSINKI,
            )

            end_of_day = start_of_day + timedelta(days=1)

            bookings = uow.bookings.list_by_sauna(
                sauna_id,
                start_of_day,
                end_of_day,
            )

            weekly_turns = uow.weekly_turns.list_by_sauna(sauna_id)

            now = self._clock.now()
            available_slots: list[time] = []

            for slot in sauna.turn_start_times():
                starts_at = datetime.combine(
                    booking_date,
                    slot,
                    tzinfo=HELSINKI,
                )

                ends_at = starts_at.astimezone(UTC) + timedelta(minutes=sauna.turn_length_minutes)

                if starts_at.astimezone(UTC) <= now.astimezone(UTC):
                    continue

                if starts_at.astimezone(UTC) > (
                    now.astimezone(UTC) + timedelta(days=sauna.max_days_ahead)
                ):
                    continue

                weekly_conflict = any(
                    turn.weekday == booking_date.weekday() and turn.start_time == slot
                    for turn in weekly_turns
                )

                if weekly_conflict:
                    continue

                booking_conflict = any(
                    starts_at.astimezone(UTC) < booking.ends_at.astimezone(UTC)
                    and booking.starts_at.astimezone(UTC) < ends_at
                    for booking in bookings
                )

                if not booking_conflict:
                    available_slots.append(slot)

            return available_slots


class CreateBooking:
    """Check every booking rule (ADR 0006) and save the booking.

    The rules are given in the constructor; the composition root builds the list.
    """

    def __init__(self, uow: UnitOfWork, clock: Clock, rules: Sequence[BookingRule]) -> None:
        self._uow = uow
        self._clock = clock
        self._rules = rules

    def execute(
        self,
        sauna_id: UUID,
        apartment_id: UUID,
        starts_at: datetime,
        ends_at: datetime,
    ) -> Booking:
        booking = Booking(
            sauna_id=sauna_id,
            apartment_id=apartment_id,
            starts_at=starts_at,
            ends_at=ends_at,
        )

        with self._uow as uow:
            sauna = uow.saunas.get(sauna_id)

            if sauna is None:
                raise NotFoundError("Sauna", sauna_id)

            if uow.apartments.get(apartment_id) is None:
                raise NotFoundError("Apartment", apartment_id)

            week_start, week_end = week_of(starts_at)

            context = BookingContext(
                sauna=sauna,
                now=self._clock.now(),
                sauna_bookings=uow.bookings.list_by_sauna(sauna_id, starts_at, ends_at),
                weekly_turns=uow.weekly_turns.list_by_sauna(sauna_id),
                apartment_week_bookings=[
                    b
                    for b in uow.bookings.list_by_apartment(apartment_id, week_start, week_end)
                    if b.sauna_id == sauna_id
                ],
            )

            for rule in self._rules:
                rule.check(booking, context)

            uow.bookings.add(booking)
            uow.commit()

        return booking


class CancelBooking:
    def __init__(self, uow: UnitOfWork, clock: Clock) -> None:
        self._uow = uow
        self._clock = clock

    def execute(self, booking_id: UUID, apartment_id: UUID) -> None:
        with self._uow as uow:
            booking = uow.bookings.get(booking_id)

            if booking is None:
                raise NotFoundError("Booking", booking_id)

            if booking.apartment_id != apartment_id:
                raise NotAllowedError("Only the apartment that made the booking can cancel it.")

            sauna = uow.saunas.get(booking.sauna_id)

            if sauna is None:
                raise NotFoundError("Sauna", booking.sauna_id)

            booking.check_cancellation(sauna, self._clock.now())

            uow.bookings.delete(booking_id)
            uow.commit()


class ListApartmentBookings:
    def __init__(self, uow: UnitOfWork, clock: Clock) -> None:
        self._uow = uow
        self._clock = clock

    def execute(
        self,
        apartment_id: UUID,
    ) -> tuple[list[Booking], UUID | None]:
        with self._uow as uow:
            if uow.apartments.get(apartment_id) is None:
                raise NotFoundError("Apartment", apartment_id)

            weekly_turn = uow.weekly_turns.get_by_apartment(
                apartment_id,
            )

            bookings = uow.bookings.list_by_apartment(
                apartment_id,
                self._clock.now(),
                datetime.max.replace(tzinfo=UTC),
            )

            weekly_turn_id = None

            if weekly_turn is not None:
                weekly_turn_id = weekly_turn.id

            return bookings, weekly_turn_id
