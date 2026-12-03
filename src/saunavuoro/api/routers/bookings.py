from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from saunavuoro.api.dependencies import BookingRules, CurrentClock, Uow
from saunavuoro.api.schemas.bookings import (
    ApartmentBookingsOut,
    BookingIn,
    BookingOut,
)
from saunavuoro.api.schemas.errors import error_responses
from saunavuoro.application.use_cases.bookings import (
    CancelBooking,
    CheckAvailability,
    CreateBooking,
    ListApartmentBookings,
)

router = APIRouter(tags=["bookings"])


@router.get(
    "/saunas/{sauna_id}/availability",
    summary="Check sauna availability",
    responses=error_responses(404, 422),
)
def check_availability(
    sauna_id: UUID,
    uow: Uow,
    clock: CurrentClock,
    booking_date: Annotated[date, Query(description="Date to check availability")],
) -> list[str]:
    """Return all free turn start times for a sauna on a given day."""

    available_slots = CheckAvailability(uow, clock).execute(
        sauna_id,
        booking_date,
    )

    return [slot.isoformat() for slot in available_slots]


@router.post(
    "/bookings",
    status_code=status.HTTP_201_CREATED,
    summary="Create a booking",
    responses=error_responses(404, 409, 422),
)
def create_booking(
    body: BookingIn,
    uow: Uow,
    clock: CurrentClock,
    rules: BookingRules,
) -> BookingOut:
    """Create a one-off booking."""

    booking = CreateBooking(uow, clock, rules).execute(
        body.sauna_id,
        body.apartment_id,
        body.starts_at,
        body.ends_at,
    )

    return BookingOut.from_entity(booking)


@router.delete(
    "/bookings/{booking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Cancel a booking",
    responses=error_responses(403, 404, 422),
)
def cancel_booking(
    booking_id: UUID,
    uow: Uow,
    clock: CurrentClock,
    apartment_id: Annotated[UUID, Query(description="Apartment cancelling the booking.")],
) -> None:
    """Cancel a booking of the apartment. Another apartment's booking returns 403."""

    CancelBooking(uow, clock).execute(booking_id, apartment_id)


@router.get(
    "/apartments/{apartment_id}/bookings",
    summary="List apartment bookings",
    responses=error_responses(404, 422),
)
def list_apartment_bookings(
    apartment_id: UUID,
    uow: Uow,
    clock: CurrentClock,
) -> ApartmentBookingsOut:
    """Return weekly turn and upcoming bookings of an apartment."""

    bookings, weekly_turn_id = ListApartmentBookings(
        uow,
        clock,
    ).execute(apartment_id)

    return ApartmentBookingsOut(
        apartment_id=apartment_id,
        weekly_turn_id=weekly_turn_id,
        bookings=[BookingOut.from_entity(booking) for booking in bookings],
    )
