from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from saunavuoro.domain.errors import RuleViolationError
from saunavuoro.domain.sauna import Sauna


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

        if self.ends_at.astimezone(UTC) <= self.starts_at.astimezone(UTC):
            raise RuleViolationError("Booking must end after it starts.")

    def check_cancellation(self, sauna: Sauna, now: datetime) -> None:
        """Raise RuleViolationError if the cancellation deadline has passed."""
        deadline = self.starts_at.astimezone(UTC) - timedelta(
            hours=sauna.cancellation_deadline_hours
        )

        if now.astimezone(UTC) > deadline:
            raise RuleViolationError(
                f"Bookings must be cancelled at least "
                f"{sauna.cancellation_deadline_hours} hours before they start."
            )

    def overlaps(self, other: "Booking") -> bool:
        """Check whether two bookings overlap in the same sauna."""
        if self.sauna_id != other.sauna_id:
            return False

        return self.starts_at.astimezone(UTC) < other.ends_at.astimezone(
            UTC
        ) and other.starts_at.astimezone(UTC) < self.ends_at.astimezone(UTC)
