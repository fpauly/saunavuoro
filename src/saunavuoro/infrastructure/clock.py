from datetime import datetime

from saunavuoro.domain.local_time import HELSINKI


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(HELSINKI)


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current
