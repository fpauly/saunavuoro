"""Demo data for development and presentations.

The seed is idempotent: every record is matched by a natural key (sauna name,
apartment number, resident name, apartment's weekly turn, or booking slot), so
running it again does not create duplicates. Existing records are left untouched.

The data is created through the application use cases, so the same business
rules are enforced as in the REST API.
"""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from uuid import UUID

from saunavuoro.application.ports import Clock, UnitOfWork
from saunavuoro.application.use_cases.apartments import CreateApartment
from saunavuoro.application.use_cases.bookings import CreateBooking
from saunavuoro.application.use_cases.residents import CreateResident
from saunavuoro.application.use_cases.saunas import CreateSauna
from saunavuoro.application.use_cases.weekly_turns import AssignWeeklyTurn
from saunavuoro.domain.apartment import Apartment
from saunavuoro.domain.booking_rules import default_booking_rules
from saunavuoro.domain.local_time import HELSINKI
from saunavuoro.domain.sauna import Sauna


@dataclass(frozen=True)
class SaunaSeed:
    name: str
    opens_at: time
    closes_at: time
    max_extra_bookings_per_week: int = 1
    max_days_ahead: int = 14
    cancellation_deadline_hours: int = 2


@dataclass(frozen=True)
class WeeklyTurnSeed:
    apartment_number: str
    sauna_name: str
    weekday: int
    start_time: time


@dataclass(frozen=True)
class BookingSeed:
    apartment_number: str
    sauna_name: str
    weekday: int
    start_time: time


@dataclass
class SeedSummary:
    """Number of records created by one seed run."""

    saunas_created: int = 0
    apartments_created: int = 0
    residents_created: int = 0
    weekly_turns_created: int = 0
    bookings_created: int = 0

    @property
    def total_created(self) -> int:
        return (
            self.saunas_created
            + self.apartments_created
            + self.residents_created
            + self.weekly_turns_created
            + self.bookings_created
        )

    def __str__(self) -> str:
        return (
            f"{self.saunas_created} sauna(s), {self.apartments_created} apartment(s), "
            f"{self.residents_created} resident(s), "
            f"{self.weekly_turns_created} weekly turn(s) and "
            f"{self.bookings_created} booking(s) created"
        )


SAUNAS = (
    SaunaSeed(
        name="Lower sauna",
        opens_at=time(17),
        closes_at=time(22),
        max_extra_bookings_per_week=1,
    ),
    SaunaSeed(
        name="Upper sauna",
        opens_at=time(18),
        closes_at=time(21),
        max_extra_bookings_per_week=2,
    ),
)


APARTMENTS = ("A 1", "A 2", "A 3", "B 1", "B 2")


RESIDENTS = {
    "A 1": ("Matti Virtanen", "Laura Virtanen"),
    "A 2": ("Aino Korhonen",),
    "A 3": ("Eero Nieminen",),
    "B 1": ("Sanna Mäkelä",),
    "B 2": ("Juhani Laine", "Emilia Laine"),
}


WEEKLY_TURNS = (
    WeeklyTurnSeed("A 1", "Lower sauna", weekday=0, start_time=time(18)),
    WeeklyTurnSeed("A 2", "Lower sauna", weekday=2, start_time=time(19)),
    WeeklyTurnSeed("B 1", "Lower sauna", weekday=4, start_time=time(20)),
    WeeklyTurnSeed("A 3", "Upper sauna", weekday=3, start_time=time(18)),
    WeeklyTurnSeed("B 2", "Upper sauna", weekday=5, start_time=time(19)),
)


# One-off bookings are placed on the next occurrence of each weekday, so the
# demo remains useful whenever the seed is run for the first time.
BOOKINGS = (
    BookingSeed("A 1", "Lower sauna", weekday=1, start_time=time(18)),
    BookingSeed("A 2", "Lower sauna", weekday=6, start_time=time(17)),
    BookingSeed("B 1", "Lower sauna", weekday=3, start_time=time(19)),
    BookingSeed("A 3", "Upper sauna", weekday=6, start_time=time(18)),
)


def _find_sauna(uow: UnitOfWork, name: str) -> Sauna | None:
    with uow as tx:
        return next((s for s in tx.saunas.list_all() if s.name == name), None)


def _find_apartment(uow: UnitOfWork, number: str) -> Apartment | None:
    with uow as tx:
        return tx.apartments.get_by_number(number)


def _has_resident(uow: UnitOfWork, apartment_id: UUID, name: str) -> bool:
    with uow as tx:
        return any(
            resident.name == name
            for resident in tx.residents.list_by_apartment(apartment_id)
        )


def _has_weekly_turn(uow: UnitOfWork, apartment_id: UUID) -> bool:
    with uow as tx:
        return tx.weekly_turns.get_by_apartment(apartment_id) is not None


def _has_slot(uow: UnitOfWork, sauna_id: UUID, weekday: int, start_time: time) -> bool:
    with uow as tx:
        return tx.weekly_turns.get_by_slot(sauna_id, weekday, start_time) is not None


def _next_weekday(now: datetime, weekday: int, start_time: time) -> datetime:
    """Return the next occurrence of a weekday, always at least one day ahead."""
    today = now.astimezone(HELSINKI).date()
    days_ahead = (weekday - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return datetime.combine(today + timedelta(days=days_ahead), start_time, tzinfo=HELSINKI)


def _has_upcoming_bookings(uow: UnitOfWork, saunas: list[Sauna], now: datetime) -> bool:
    horizon = now + timedelta(days=max(sauna.max_days_ahead for sauna in saunas))
    with uow as tx:
        return any(tx.bookings.list_by_sauna(sauna.id, now, horizon) for sauna in saunas)


def seed_demo_data(uow: UnitOfWork, clock: Clock) -> SeedSummary:
    """Create the demo data and return how many records were added."""
    summary = SeedSummary()
    now = clock.now()

    saunas: dict[str, Sauna] = {}
    for spec in SAUNAS:
        sauna = _find_sauna(uow, spec.name)
        if sauna is None:
            sauna = CreateSauna(uow).execute(
                spec.name,
                spec.opens_at,
                spec.closes_at,
                max_extra_bookings_per_week=spec.max_extra_bookings_per_week,
                max_days_ahead=spec.max_days_ahead,
                cancellation_deadline_hours=spec.cancellation_deadline_hours,
            )
            summary.saunas_created += 1
        saunas[spec.name] = sauna

    apartments: dict[str, Apartment] = {}
    for number in APARTMENTS:
        apartment = _find_apartment(uow, number)
        if apartment is None:
            apartment = CreateApartment(uow).execute(number)
            summary.apartments_created += 1
        apartments[number] = apartment

    for apartment_number, names in RESIDENTS.items():
        apartment = apartments[apartment_number]
        for name in names:
            if not _has_resident(uow, apartment.id, name):
                CreateResident(uow).execute(apartment.id, name)
                summary.residents_created += 1

    for seed in WEEKLY_TURNS:
        apartment = apartments[seed.apartment_number]
        sauna = saunas[seed.sauna_name]
        if (
            not sauna.is_turn_start(seed.start_time)
            or _has_weekly_turn(uow, apartment.id)
            or _has_slot(uow, sauna.id, seed.weekday, seed.start_time)
        ):
            continue
        AssignWeeklyTurn(uow, clock).execute(
            sauna.id,
            apartment.id,
            seed.weekday,
            seed.start_time,
        )
        summary.weekly_turns_created += 1

    # Do not add more demo bookings when the database already has upcoming ones.
    if not _has_upcoming_bookings(uow, list(saunas.values()), now):
        for booking_seed in BOOKINGS:
            apartment = apartments[booking_seed.apartment_number]
            sauna = saunas[booking_seed.sauna_name]
            if _has_slot(uow, sauna.id, booking_seed.weekday, booking_seed.start_time):
                continue

            starts_at = _next_weekday(now, booking_seed.weekday, booking_seed.start_time)
            ends_at = starts_at + timedelta(minutes=sauna.turn_length_minutes)

            with uow as tx:
                already_exists = tx.bookings.get_by_slot(sauna.id, starts_at) is not None

            if already_exists:
                continue

            CreateBooking(uow, clock, default_booking_rules()).execute(
                sauna.id,
                apartment.id,
                starts_at,
                ends_at,
            )
            summary.bookings_created += 1

    return summary
