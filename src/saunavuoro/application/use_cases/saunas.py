"""Sauna use cases. One class per use case, each with an execute() method."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from saunavuoro.application.errors import ConflictError, NotFoundError
from saunavuoro.application.ports import Clock, UnitOfWork
from saunavuoro.domain.booking import Booking
from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.domain.sauna import Sauna
from saunavuoro.domain.schedule import ScheduledTurn, build_schedule


def _fits(sauna: Sauna, booking: Booking) -> bool:
    """True if the booking is still exactly one turn of the sauna."""
    length = booking.ends_at.astimezone(UTC) - booking.starts_at.astimezone(UTC)
    return sauna.is_turn_start(booking.starts_at.astimezone(HELSINKI).time()) and (
        length == timedelta(minutes=sauna.turn_length_minutes)
    )


class CreateSauna:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(
        self,
        name: str,
        opens_at: time,
        closes_at: time,
        turn_length_minutes: int = 60,
        max_extra_bookings_per_week: int = 1,
        max_days_ahead: int = 14,
        cancellation_deadline_hours: int = 2,
    ) -> Sauna:
        sauna = Sauna(
            name=name,
            opens_at=opens_at,
            closes_at=closes_at,
            turn_length_minutes=turn_length_minutes,
            max_extra_bookings_per_week=max_extra_bookings_per_week,
            max_days_ahead=max_days_ahead,
            cancellation_deadline_hours=cancellation_deadline_hours,
        )
        with self._uow as uow:
            uow.saunas.add(sauna)
            uow.commit()
        return sauna


class GetSauna:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, sauna_id: UUID) -> Sauna:
        with self._uow as uow:
            sauna = uow.saunas.get(sauna_id)
        if sauna is None:
            raise NotFoundError("Sauna", sauna_id)
        return sauna


class ListSaunas:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self) -> list[Sauna]:
        with self._uow as uow:
            return uow.saunas.list_all()


class UpdateSauna:
    """Change a sauna. Refused if a weekly turn or a future booking would no longer fit."""

    def __init__(self, uow: UnitOfWork, clock: Clock) -> None:
        self._uow = uow
        self._clock = clock

    def execute(
        self,
        sauna_id: UUID,
        name: str,
        opens_at: time,
        closes_at: time,
        turn_length_minutes: int = 60,
        max_extra_bookings_per_week: int = 1,
        max_days_ahead: int = 14,
        cancellation_deadline_hours: int = 2,
    ) -> Sauna:
        with self._uow as uow:
            if uow.saunas.get(sauna_id) is None:
                raise NotFoundError("Sauna", sauna_id)
            sauna = Sauna(
                id=sauna_id,
                name=name,
                opens_at=opens_at,
                closes_at=closes_at,
                turn_length_minutes=turn_length_minutes,
                max_extra_bookings_per_week=max_extra_bookings_per_week,
                max_days_ahead=max_days_ahead,
                cancellation_deadline_hours=cancellation_deadline_hours,
            )

            turns = [
                t
                for t in uow.weekly_turns.list_by_sauna(sauna_id)
                if not sauna.is_turn_start(t.start_time)
            ]
            if turns:
                raise ConflictError(
                    f"{len(turns)} weekly turn(s) would not fit the new opening hours or turn "
                    "length. Move or remove them first."
                )

            bookings = [
                b
                for b in uow.bookings.list_by_sauna(
                    sauna_id, self._clock.now(), datetime.max.replace(tzinfo=UTC)
                )
                if not _fits(sauna, b)
            ]
            if bookings:
                raise ConflictError(
                    f"{len(bookings)} future booking(s) would not fit the new opening hours or "
                    "turn length. Cancel them first."
                )

            uow.saunas.update(sauna)
            uow.commit()
        return sauna


class DeleteSauna:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, sauna_id: UUID) -> None:
        with self._uow as uow:
            if uow.saunas.get(sauna_id) is None:
                raise NotFoundError("Sauna", sauna_id)
            uow.saunas.delete(sauna_id)
            uow.commit()


class GetSaunaSchedule:
    """All turns of a sauna for one or more days: free, weekly turn or booked."""

    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def execute(self, sauna_id: UUID, first_day: date, days: int) -> list[ScheduledTurn]:
        with self._uow as uow:
            sauna = uow.saunas.get(sauna_id)
            if sauna is None:
                raise NotFoundError("Sauna", sauna_id)

            start = datetime.combine(first_day, time.min, tzinfo=HELSINKI)
            end = datetime.combine(first_day + timedelta(days=days), time.min, tzinfo=HELSINKI)

            return build_schedule(
                sauna,
                first_day,
                days,
                uow.weekly_turns.list_by_sauna(sauna_id),
                uow.bookings.list_by_sauna(sauna_id, start, end),
            )
