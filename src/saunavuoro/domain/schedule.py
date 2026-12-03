"""The schedule of a sauna: every turn of one or more days, free or taken."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from uuid import UUID

from saunavuoro.domain.booking import Booking
from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.domain.sauna import Sauna
from saunavuoro.domain.weekly_turn import WeeklyTurn


class TurnStatus(StrEnum):
    FREE = "free"
    WEEKLY = "weekly"
    BOOKED = "booked"


@dataclass(frozen=True)
class ScheduledTurn:
    starts_at: datetime
    status: TurnStatus
    apartment_id: UUID | None = None


def build_schedule(
    sauna: Sauna,
    first_day: date,
    days: int,
    weekly_turns: Sequence[WeeklyTurn],
    bookings: Sequence[Booking],
) -> list[ScheduledTurn]:
    """Return every turn of the sauna from first_day for the given number of days."""
    booked = {b.starts_at.astimezone(UTC): b.apartment_id for b in bookings}
    turns: list[ScheduledTurn] = []

    for offset in range(days):
        day = first_day + timedelta(days=offset)
        for start_time in sauna.turn_start_times():
            starts_at = datetime.combine(day, start_time, tzinfo=HELSINKI)
            weekly = next(
                (
                    t
                    for t in weekly_turns
                    if (t.weekday, t.start_time) == (day.weekday(), start_time)
                ),
                None,
            )
            if weekly is not None:
                turns.append(ScheduledTurn(starts_at, TurnStatus.WEEKLY, weekly.apartment_id))
            elif starts_at.astimezone(UTC) in booked:
                apartment_id = booked[starts_at.astimezone(UTC)]
                turns.append(ScheduledTurn(starts_at, TurnStatus.BOOKED, apartment_id))
            else:
                turns.append(ScheduledTurn(starts_at, TurnStatus.FREE))

    return turns
