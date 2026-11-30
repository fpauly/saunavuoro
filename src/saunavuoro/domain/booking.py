from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from saunavuoro.domain.errors import RuleViolationError
from saunavuoro.domain.sauna import Sauna


HELSINKI = ZoneInfo("Europe/Helsinki")


@dataclass
class Booking:
    sauna_id: UUID
    apartment_id: UUID
    starts_at: datetime
    ends_at: datetime
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if self.starts_at.utcoffset() is None:
            raise RuleViolationError("Booking start time must include timezone information.")

        if self.ends_at.utcoffset() is None:
            raise RuleViolationError("Booking end time must include timezone information.")

        if self.ends_at.astimezone(timezone.utc) <= self.starts_at.astimezone(timezone.utc):
            raise RuleViolationError("Booking must end after it starts.")

    def check_fits(self, sauna: Sauna) -> None:
        """Check opening hours and booking duration."""
        local_start = self.starts_at.astimezone(HELSINKI)

        if not sauna.is_turn_start(local_start.time()):
            raise RuleViolationError("Booking must start at an allowed sauna turn time.")

        expected_duration = timedelta(minutes=sauna.turn_length_minutes)

        actual_duration = self.ends_at.astimezone(timezone.utc) - self.starts_at.astimezone(
            timezone.utc
        )

        if actual_duration != expected_duration:
            raise RuleViolationError("Booking duration must match the sauna turn length.")

        local_end = self.ends_at.astimezone(HELSINKI)

        if local_end.date() != local_start.date() or local_end.time() > sauna.closes_at:
            raise RuleViolationError("Booking must be within the sauna's opening hours.")

    def check_booking_window(self, sauna: Sauna, now: datetime) -> None:
        """Check that the booking is within the allowed time window."""
        start = self.starts_at.astimezone(timezone.utc)
        current = now.astimezone(timezone.utc)

        if start <= current:
            raise RuleViolationError("Bookings cannot be made in the past.")

        latest = current + timedelta(days=sauna.max_days_ahead)

        if start > latest:
            raise RuleViolationError(
                f"Bookings can be made at most {sauna.max_days_ahead} days ahead."
            )

    def check_cancellation(self, sauna: Sauna, now: datetime) -> None:
        """Check whether the booking can still be cancelled."""
        start = self.starts_at.astimezone(timezone.utc)
        current = now.astimezone(timezone.utc)

        deadline = start - timedelta(hours=sauna.cancellation_deadline_hours)

        if current >= start or current > deadline:
            raise RuleViolationError(
                f"Bookings must be cancelled at least "
                f"{sauna.cancellation_deadline_hours} "
                "hours before they start."
            )

    def overlaps(self, other: "Booking") -> bool:
        """Check whether two bookings overlap in the same sauna."""
        if self.sauna_id != other.sauna_id:
            return False

        return self.starts_at.astimezone(timezone.utc) < other.ends_at.astimezone(
            timezone.utc
        ) and other.starts_at.astimezone(timezone.utc) < self.ends_at.astimezone(timezone.utc)
