from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from saunavuoro.application.errors import ConflictError, NotFoundError
from saunavuoro.application.ports import Clock, UnitOfWork
from saunavuoro.domain.booking import Booking
from saunavuoro.domain.errors import RuleViolationError


HELSINKI = ZoneInfo("Europe/Helsinki")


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

                ends_at = starts_at.astimezone(timezone.utc) + timedelta(
                    minutes=sauna.turn_length_minutes
                )

                if starts_at.astimezone(timezone.utc) <= now.astimezone(timezone.utc):
                    continue

                if starts_at.astimezone(timezone.utc) > (
                    now.astimezone(timezone.utc) + timedelta(days=sauna.max_days_ahead)
                ):
                    continue

                weekly_conflict = any(
                    turn.weekday == booking_date.weekday() and turn.start_time == slot
                    for turn in weekly_turns
                )

                if weekly_conflict:
                    continue

                booking_conflict = any(
                    starts_at.astimezone(timezone.utc) < booking.ends_at.astimezone(timezone.utc)
                    and booking.starts_at.astimezone(timezone.utc) < ends_at
                    for booking in bookings
                )

                if not booking_conflict:
                    available_slots.append(slot)

            return available_slots


class CreateBooking:
    def __init__(self, uow: UnitOfWork, clock: Clock) -> None:
        self._uow = uow
        self._clock = clock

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

            # Validate opening hours, duration and booking window.
            booking.check_fits(sauna)
            booking.check_booking_window(
                sauna,
                self._clock.now(),
            )

            local_start = starts_at.astimezone(HELSINKI)

            # Prevent conflicts with weekly fixed turns.
            weekly_turn = uow.weekly_turns.get_by_slot(
                sauna_id,
                local_start.weekday(),
                local_start.time(),
            )

            if weekly_turn is not None:
                raise ConflictError("This sauna turn is reserved as a weekly fixed turn.")

            # Prevent overlapping one-off bookings.
            existing_bookings = uow.bookings.list_by_sauna(
                sauna_id,
                starts_at,
                ends_at,
            )

            if any(booking.overlaps(existing) for existing in existing_bookings):
                raise ConflictError("This booking overlaps with an existing booking.")

            # Determine the calendar week in Helsinki time.
            monday = local_start.date() - timedelta(days=local_start.weekday())

            week_start = datetime.combine(
                monday,
                time.min,
                tzinfo=HELSINKI,
            )

            week_end = week_start + timedelta(days=7)

            weekly_bookings = uow.bookings.list_by_apartment(
                apartment_id,
                week_start,
                week_end,
            )

            # Enforce the weekly extra booking limit.
            if len(weekly_bookings) >= sauna.max_extra_bookings_per_week:
                raise RuleViolationError(
                    "The maximum number of extra bookings per week "
                    f"({sauna.max_extra_bookings_per_week}) "
                    "has been reached."
                )

            uow.bookings.add(booking)
            uow.commit()

        return booking


class CancelBooking:
    def __init__(self, uow: UnitOfWork, clock: Clock) -> None:
        self._uow = uow
        self._clock = clock

    def execute(
        self,
        booking_id: UUID,
    ) -> None:
        with self._uow as uow:
            booking = uow.bookings.get(booking_id)

            if booking is None:
                raise NotFoundError("Booking", booking_id)

            sauna = uow.saunas.get(booking.sauna_id)

            if sauna is None:
                raise NotFoundError("Sauna", booking.sauna_id)

            # Enforce the cancellation deadline.
            booking.check_cancellation(
                sauna,
                self._clock.now(),
            )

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
                datetime.max.replace(tzinfo=timezone.utc),
            )

            weekly_turn_id = None

            if weekly_turn is not None:
                weekly_turn_id = weekly_turn.id

            return bookings, weekly_turn_id
