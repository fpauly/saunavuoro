from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from saunavuoro.domain.errors import RuleViolationError


@dataclass
class Booking:
    sauna_id: UUID
    apartment_id: UUID
    starts_at: datetime
    ends_at: datetime
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        # Booking timestamps must include timezone information.
        if self.starts_at.utcoffset() is None:
            raise RuleViolationError("Booking start time must include timezone information.")

        if self.ends_at.utcoffset() is None:
            raise RuleViolationError("Booking end time must include timezone information.")

        # The booking must end after it starts.
        if self.ends_at.astimezone(timezone.utc) <= self.starts_at.astimezone(timezone.utc):
            raise RuleViolationError("Booking must end after it starts.")
