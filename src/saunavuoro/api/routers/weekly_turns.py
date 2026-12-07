"""/weekly-turns endpoints. Routers only convert data and call use cases (no business logic).

The docstring of each endpoint is shown as its description in Swagger UI.
"""

from uuid import UUID

from fastapi import APIRouter, status

from saunavuoro.api.dependencies import CurrentClock, Uow
from saunavuoro.api.schemas.errors import error_responses
from saunavuoro.api.schemas.weekly_turns import (
    ApartmentWeeklyTurnIn,
    WeeklyTurnIn,
    WeeklyTurnOut,
)
from saunavuoro.application.use_cases.weekly_turns import (
    AssignWeeklyTurn,
    ChangeWeeklyTurn,
    GetApartmentWeeklyTurn,
    GetWeeklyTurn,
    ListWeeklyTurns,
    RemoveApartmentWeeklyTurn,
    RemoveWeeklyTurn,
    SetApartmentWeeklyTurn,
)

router = APIRouter(prefix="/weekly-turns", tags=["weekly-turns"])
apartment_router = APIRouter(prefix="/apartments", tags=["weekly-turns"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Assign a weekly turn",
    responses=error_responses(404, 409, 422),
)
def assign_weekly_turn(
    body: WeeklyTurnIn,
    uow: Uow,
    clock: CurrentClock,
) -> WeeklyTurnOut:
    """Give an apartment a fixed turn in a sauna every week.

    An apartment can have only one weekly turn, and a turn can belong to only one apartment.
    The start time must be one of the sauna's turn start times.
    """
    turn = AssignWeeklyTurn(uow, clock).execute(
        body.sauna_id,
        body.apartment_id,
        body.weekday,
        body.start_time,
    )
    return WeeklyTurnOut.from_entity(turn)


@router.get("", summary="List weekly turns", responses=error_responses(422))
def list_weekly_turns(
    uow: Uow,
    sauna_id: UUID | None = None,
    apartment_id: UUID | None = None,
) -> list[WeeklyTurnOut]:
    """Return weekly turns sorted by weekday and start time.

    Use `sauna_id` to see all turns of one sauna, or `apartment_id` to see an apartment's turn.
    """
    turns = ListWeeklyTurns(uow).execute(
        sauna_id=sauna_id,
        apartment_id=apartment_id,
    )
    return [WeeklyTurnOut.from_entity(t) for t in turns]


@router.get(
    "/{turn_id}",
    summary="Get a weekly turn",
    responses=error_responses(404, 422),
)
def get_weekly_turn(turn_id: UUID, uow: Uow) -> WeeklyTurnOut:
    """Return one weekly turn by id."""
    return WeeklyTurnOut.from_entity(GetWeeklyTurn(uow).execute(turn_id))


@router.put(
    "/{turn_id}",
    summary="Change a weekly turn",
    responses=error_responses(404, 409, 422),
)
def change_weekly_turn(
    turn_id: UUID,
    body: WeeklyTurnIn,
    uow: Uow,
    clock: CurrentClock,
) -> WeeklyTurnOut:
    """Move a weekly turn to another day, time or sauna, or give it to another apartment."""
    turn = ChangeWeeklyTurn(uow, clock).execute(
        turn_id,
        body.sauna_id,
        body.apartment_id,
        body.weekday,
        body.start_time,
    )
    return WeeklyTurnOut.from_entity(turn)


@router.delete(
    "/{turn_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a weekly turn",
    responses=error_responses(404, 422),
)
def remove_weekly_turn(turn_id: UUID, uow: Uow) -> None:
    """Remove an apartment's weekly turn. The time becomes free for one-off bookings."""
    RemoveWeeklyTurn(uow).execute(turn_id)


@apartment_router.get(
    "/{apartment_id}/weekly-turn",
    summary="Get an apartment's weekly turn",
    responses=error_responses(404, 422),
)
def get_apartment_weekly_turn(apartment_id: UUID, uow: Uow) -> WeeklyTurnOut:
    """Return the fixed turn of one apartment."""
    return WeeklyTurnOut.from_entity(GetApartmentWeeklyTurn(uow).execute(apartment_id))


@apartment_router.post(
    "/{apartment_id}/weekly-turn",
    status_code=status.HTTP_201_CREATED,
    summary="Assign an apartment's weekly turn",
    responses=error_responses(404, 409, 422),
)
def assign_apartment_weekly_turn(
    apartment_id: UUID,
    body: ApartmentWeeklyTurnIn,
    uow: Uow,
    clock: CurrentClock,
) -> WeeklyTurnOut:
    """Give an apartment a fixed turn in a sauna every week.

    An apartment can have only one weekly turn, and a turn can belong to only one apartment.
    The start time must be one of the sauna's turn start times.
    """
    turn = AssignWeeklyTurn(uow, clock).execute(
        body.sauna_id,
        apartment_id,
        body.weekday,
        body.start_time,
    )
    return WeeklyTurnOut.from_entity(turn)


@apartment_router.put(
    "/{apartment_id}/weekly-turn",
    summary="Assign or change an apartment's weekly turn",
    responses=error_responses(404, 409, 422),
)
def set_apartment_weekly_turn(
    apartment_id: UUID,
    body: ApartmentWeeklyTurnIn,
    uow: Uow,
    clock: CurrentClock,
) -> WeeklyTurnOut:
    """Assign a fixed turn to the apartment, or move its existing turn.

    The apartment is identified by the URL, so its turn does not need to be known first.
    The new turn may be on another day or time, or in another sauna.
    """
    turn = SetApartmentWeeklyTurn(uow, clock).execute(
        apartment_id,
        body.sauna_id,
        body.weekday,
        body.start_time,
    )
    return WeeklyTurnOut.from_entity(turn)


@apartment_router.delete(
    "/{apartment_id}/weekly-turn",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove an apartment's weekly turn",
    responses=error_responses(404, 422),
)
def remove_apartment_weekly_turn(apartment_id: UUID, uow: Uow) -> None:
    """Remove the apartment's fixed turn. The time becomes free for one-off bookings."""
    RemoveApartmentWeeklyTurn(uow).execute(apartment_id)
