"""/saunas endpoints. Routers only convert data and call use cases (no business logic).

The docstring of each endpoint is shown as its description in Swagger UI.
"""

from datetime import date, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from saunavuoro.api.dependencies import CurrentClock, Uow
from saunavuoro.api.schemas.errors import error_responses
from saunavuoro.api.schemas.saunas import SaunaIn, SaunaOut, ScheduledTurnOut
from saunavuoro.application.use_cases.saunas import (
    CreateSauna,
    DeleteSauna,
    GetSauna,
    GetSaunaSchedule,
    ListSaunas,
    UpdateSauna,
)
from saunavuoro.domain.errors import RuleViolationError

router = APIRouter(prefix="/saunas", tags=["saunas"])


def _week_start(value: str) -> date:
    """Read an ISO week (2026-W49) or a date in the week and return its Monday."""
    if "-W" in value.upper():
        try:
            year, week = value.upper().split("-W", 1)
            return date.fromisocalendar(int(year), int(week), 1)
        except ValueError as exc:
            raise RuleViolationError(
                "week must be an ISO week (YYYY-Www) or a date in the week."
            ) from exc

    try:
        day = date.fromisoformat(value)
    except ValueError as exc:
        raise RuleViolationError(
            "week must be an ISO week (YYYY-Www) or a date in the week."
        ) from exc

    return day - timedelta(days=day.weekday())


def _schedule_period(
    start_date: date | None,
    schedule_date: date | None,
    week_start: date | None,
    week: str | None,
    days: int | None,
) -> tuple[date, int]:
    """Turn the query parameters into the first day and length of the schedule."""
    selectors = [
        start_date is not None,
        schedule_date is not None,
        week_start is not None,
        week is not None,
    ]

    if sum(selectors) != 1:
        raise RuleViolationError(
            "Give exactly one of start_date, date, week_start or week."
        )

    if schedule_date is not None:
        if days not in (None, 1):
            raise RuleViolationError("days cannot be used with date; a day is one day.")
        return schedule_date, 1

    if week_start is not None:
        if days not in (None, 7):
            raise RuleViolationError("days cannot be used with week_start; a week is seven days.")
        return week_start, 7

    if week is not None:
        if days not in (None, 7):
            raise RuleViolationError("days cannot be used with week; a week is seven days.")
        return _week_start(week), 7

    if start_date is None:
        raise RuleViolationError("A start date is required.")

    return start_date, days if days is not None else 1


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create a sauna",
    responses=error_responses(422),
)
def create_sauna(body: SaunaIn, uow: Uow) -> SaunaOut:
    """Add a new sauna with its opening hours and booking rules."""
    sauna = CreateSauna(uow).execute(
        body.name,
        body.opens_at,
        body.closes_at,
        body.turn_length_minutes,
        body.max_extra_bookings_per_week,
        body.max_days_ahead,
        body.cancellation_deadline_hours,
    )
    return SaunaOut.from_entity(sauna)


@router.get("", summary="List saunas")
def list_saunas(uow: Uow) -> list[SaunaOut]:
    """Return all saunas, sorted by name."""
    return [SaunaOut.from_entity(s) for s in ListSaunas(uow).execute()]


@router.get(
    "/{sauna_id}",
    summary="Get a sauna",
    responses=error_responses(404, 422),
)
def get_sauna(sauna_id: UUID, uow: Uow) -> SaunaOut:
    """Return one sauna by id."""
    return SaunaOut.from_entity(GetSauna(uow).execute(sauna_id))


@router.get(
    "/{sauna_id}/schedule",
    summary="Get the schedule of a sauna",
    responses=error_responses(404, 422),
)
def get_sauna_schedule(
    sauna_id: UUID,
    uow: Uow,
    start_date: Annotated[
        date | None,
        Query(description="First day of a schedule of one to seven days."),
    ] = None,
    days: Annotated[
        int | None,
        Query(ge=1, le=7, description="Number of days: 1 for a day, 7 for a week."),
    ] = None,
    schedule_date: Annotated[
        date | None,
        Query(alias="date", description="Return the turns of this single day."),
    ] = None,
    week_start: Annotated[
        date | None,
        Query(description="Return the seven days starting on this date."),
    ] = None,
    week: Annotated[
        str | None,
        Query(
            description=(
                "Return a calendar week (Monday to Sunday) as an ISO week "
                "(for example 2026-W49) or as any date in that week."
            )
        ),
    ] = None,
) -> list[ScheduledTurnOut]:
    """Return every turn of the sauna for a given day or week.

    Select exactly one period:

    * `date=2026-12-01` for one day
    * `week=2026-W49` or `week=2026-12-01` for the Monday-Sunday week
    * `week_start=2026-11-30` for seven days starting on that date
    * `start_date=2026-12-01&days=7` for one to seven days

    Each turn is `free`, `weekly` or `booked`, with the apartment that has it.
    """
    first_day, period_days = _schedule_period(
        start_date,
        schedule_date,
        week_start,
        week,
        days,
    )
    turns = GetSaunaSchedule(uow).execute(sauna_id, first_day, period_days)
    return [ScheduledTurnOut.from_entity(t) for t in turns]


@router.put(
    "/{sauna_id}",
    summary="Update a sauna",
    responses=error_responses(404, 409, 422),
)
def update_sauna(sauna_id: UUID, body: SaunaIn, uow: Uow, clock: CurrentClock) -> SaunaOut:
    """Change the sauna's name, opening hours or booking rules.

    Returns 409 if a weekly turn or a future booking would not fit the new opening hours or
    turn length.
    """
    sauna = UpdateSauna(uow, clock).execute(
        sauna_id,
        body.name,
        body.opens_at,
        body.closes_at,
        body.turn_length_minutes,
        body.max_extra_bookings_per_week,
        body.max_days_ahead,
        body.cancellation_deadline_hours,
    )
    return SaunaOut.from_entity(sauna)


@router.delete(
    "/{sauna_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a sauna",
    responses=error_responses(404, 409, 422),
)
def delete_sauna(sauna_id: UUID, uow: Uow) -> None:
    """Remove a sauna. A sauna with weekly turns or bookings cannot be deleted."""
    DeleteSauna(uow).execute(sauna_id)
