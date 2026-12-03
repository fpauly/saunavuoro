from datetime import date, datetime, time, timedelta
from uuid import uuid4

from saunavuoro.domain.booking import Booking
from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.domain.sauna import Sauna
from saunavuoro.domain.schedule import TurnStatus, build_schedule
from saunavuoro.domain.weekly_turn import WeeklyTurn

SAUNA = Sauna(name="Lower sauna", opens_at=time(17), closes_at=time(20))
TUESDAY = date(2026, 12, 1)


def test_day_shows_weekly_booked_and_free_turns() -> None:
    weekly = WeeklyTurn(
        sauna_id=SAUNA.id, apartment_id=uuid4(), weekday=TUESDAY.weekday(), start_time=time(17)
    )
    starts_at = datetime.combine(TUESDAY, time(19), tzinfo=HELSINKI)
    booking = Booking(
        sauna_id=SAUNA.id,
        apartment_id=uuid4(),
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=1),
    )

    turns = build_schedule(SAUNA, TUESDAY, 1, [weekly], [booking])

    assert [(t.starts_at.time(), t.status) for t in turns] == [
        (time(17), TurnStatus.WEEKLY),
        (time(18), TurnStatus.FREE),
        (time(19), TurnStatus.BOOKED),
    ]
    assert turns[0].apartment_id == weekly.apartment_id
    assert turns[2].apartment_id == booking.apartment_id


def test_week_repeats_the_weekly_turn_only_on_its_weekday() -> None:
    weekly = WeeklyTurn(
        sauna_id=SAUNA.id, apartment_id=uuid4(), weekday=TUESDAY.weekday(), start_time=time(18)
    )

    turns = build_schedule(SAUNA, TUESDAY - timedelta(days=1), 7, [weekly], [])

    assert len(turns) == 21
    assert [t.starts_at.date() for t in turns if t.status is TurnStatus.WEEKLY] == [TUESDAY]
