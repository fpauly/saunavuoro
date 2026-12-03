"""Local time of the building. All local rules (opening hours, weekly turns, weeks) use it."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

HELSINKI = ZoneInfo("Europe/Helsinki")


def week_of(moment: datetime) -> tuple[datetime, datetime]:
    """Return the start (Monday 00:00) and end (next Monday 00:00) of the local calendar week."""
    local = moment.astimezone(HELSINKI)
    monday = local.date() - timedelta(days=local.weekday())
    start = datetime.combine(monday, time.min, tzinfo=HELSINKI)
    end = datetime.combine(monday + timedelta(days=7), time.min, tzinfo=HELSINKI)
    return start, end
