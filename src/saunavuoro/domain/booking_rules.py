"""Rules a one-off booking must pass (ADR 0006).

Each rule is one class with a check() method that raises a domain error when the rule is broken.
CreateBooking loads a BookingContext once and calls every rule. To add a rule, write a new class
and add it to default_booking_rules(); CreateBooking does not change.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from saunavuoro.domain.booking import Booking
from saunavuoro.domain.errors import RuleViolationError, SlotTakenError
from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.domain.sauna import Sauna
from saunavuoro.domain.weekly_turn import WeeklyTurn


@dataclass(frozen=True)
class BookingContext:
    """Data the rules need, loaded once by the use case."""

    sauna: Sauna
    now: datetime
    sauna_bookings: Sequence[Booking]
    """Bookings of the sauna that overlap the requested turn."""
    weekly_turns: Sequence[WeeklyTurn]
    """Weekly turns of the sauna."""
    apartment_week_bookings: Sequence[Booking]
    """Bookings of the apartment in the same sauna and the same calendar week."""


class BookingRule(Protocol):
    def check(self, booking: Booking, context: BookingContext) -> None:
        """Raise a DomainError if the rule is broken."""
        ...


class StartsOnTurn:
    """The booking is exactly one turn of the sauna, inside its opening hours."""

    def check(self, booking: Booking, context: BookingContext) -> None:
        sauna = context.sauna
        local_start = booking.starts_at.astimezone(HELSINKI)

        if not sauna.is_turn_start(local_start.time()):
            raise RuleViolationError("Booking must start at an allowed sauna turn time.")

        duration = booking.ends_at.astimezone(UTC) - booking.starts_at.astimezone(UTC)

        if duration != timedelta(minutes=sauna.turn_length_minutes):
            raise RuleViolationError("Booking duration must match the sauna turn length.")


class WithinBookingWindow:
    """The turn is not in the past and not more than max_days_ahead days ahead."""

    def check(self, booking: Booking, context: BookingContext) -> None:
        start = booking.starts_at.astimezone(UTC)
        now = context.now.astimezone(UTC)

        if start <= now:
            raise RuleViolationError("Bookings cannot be made in the past.")

        if start > now + timedelta(days=context.sauna.max_days_ahead):
            raise RuleViolationError(
                f"Bookings can be made at most {context.sauna.max_days_ahead} days ahead."
            )


class NoWeeklyTurnClash:
    """The turn does not belong to a weekly turn of the sauna."""

    def check(self, booking: Booking, context: BookingContext) -> None:
        local_start = booking.starts_at.astimezone(HELSINKI)
        length = timedelta(minutes=context.sauna.turn_length_minutes)

        for turn in context.weekly_turns:
            if turn.weekday != local_start.weekday():
                continue

            turn_start = datetime.combine(
                local_start.date(), turn.start_time, tzinfo=HELSINKI
            ).astimezone(UTC)

            if booking.starts_at.astimezone(
                UTC
            ) < turn_start + length and turn_start < booking.ends_at.astimezone(UTC):
                raise SlotTakenError("This sauna turn is reserved as a weekly fixed turn.")


class TurnIsFree:
    """The turn is not already booked."""

    def check(self, booking: Booking, context: BookingContext) -> None:
        if any(booking.overlaps(existing) for existing in context.sauna_bookings):
            raise SlotTakenError("This booking overlaps with an existing booking.")


class WeeklyBookingLimit:
    """The apartment has fewer than max_extra_bookings_per_week bookings of this sauna that week."""

    def check(self, booking: Booking, context: BookingContext) -> None:
        limit = context.sauna.max_extra_bookings_per_week

        if len(context.apartment_week_bookings) >= limit:
            week = booking.starts_at.astimezone(HELSINKI).isocalendar().week
            raise RuleViolationError(
                f"The apartment already has {len(context.apartment_week_bookings)} extra "
                f"booking(s) in {context.sauna.name} in week {week}; the limit is {limit}."
            )


def default_booking_rules() -> list[BookingRule]:
    """The rules of the system, in the order they are checked."""
    return [
        StartsOnTurn(),
        WithinBookingWindow(),
        NoWeeklyTurnClash(),
        TurnIsFree(),
        WeeklyBookingLimit(),
    ]
