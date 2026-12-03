"""API tests for booking business rules."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from saunavuoro.api.app import create_app
from saunavuoro.domain.booking_rules import default_booking_rules
from saunavuoro.infrastructure.clock import FixedClock
from saunavuoro.infrastructure.persistence.in_memory import InMemoryUnitOfWork

URL = "/api/v1/bookings"
HELSINKI = ZoneInfo("Europe/Helsinki")
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=HELSINKI)
START = NOW.replace(hour=18)


def make_client(now: datetime = NOW) -> TestClient:
    uow = InMemoryUnitOfWork()

    return TestClient(
        create_app(
            uow_factory=lambda: uow,
            clock=FixedClock(now),
            booking_rules=default_booking_rules(),
        )
    )


def create_sauna(client: TestClient) -> str:
    response = client.post(
        "/api/v1/saunas",
        json={
            "name": "Test sauna",
            "opens_at": "16:00",
            "closes_at": "22:00",
            "max_extra_bookings_per_week": 1,
            "max_days_ahead": 14,
            "cancellation_deadline_hours": 2,
        },
    )

    assert response.status_code == 201
    sauna_id: str = response.json()["id"]
    return sauna_id


def create_apartment(client: TestClient, number: str) -> str:
    response = client.post(
        "/api/v1/apartments",
        json={"number": number},
    )

    assert response.status_code == 201
    apartment_id: str = response.json()["id"]
    return apartment_id


def booking_body(
    sauna_id: str,
    apartment_id: str,
    starts_at: datetime = START,
    duration: int = 60,
) -> dict[str, object]:
    return {
        "sauna_id": sauna_id,
        "apartment_id": apartment_id,
        "starts_at": starts_at.isoformat(),
        "ends_at": (starts_at + timedelta(minutes=duration)).isoformat(),
    }


def test_create_valid_booking_returns_201() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    response = client.post(
        URL,
        json=booking_body(sauna_id, apartment_id),
    )

    assert response.status_code == 201
    assert response.json()["sauna_id"] == sauna_id
    assert response.json()["apartment_id"] == apartment_id


def test_booking_outside_opening_hours_returns_422() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    response = client.post(
        URL,
        json=booking_body(
            sauna_id,
            apartment_id,
            START.replace(hour=15),
        ),
    )

    assert response.status_code == 422
    assert "allowed sauna turn time" in response.json()["detail"]


def test_invalid_booking_duration_returns_422() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    response = client.post(
        URL,
        json=booking_body(
            sauna_id,
            apartment_id,
            duration=90,
        ),
    )

    assert response.status_code == 422
    assert "Booking duration" in response.json()["detail"]


def test_booking_in_past_returns_422() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    response = client.post(
        URL,
        json=booking_body(
            sauna_id,
            apartment_id,
            START - timedelta(days=1),
        ),
    )

    assert response.status_code == 422
    assert "past" in response.json()["detail"]


def test_booking_too_far_ahead_returns_422() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    response = client.post(
        URL,
        json=booking_body(
            sauna_id,
            apartment_id,
            START + timedelta(days=15),
        ),
    )

    assert response.status_code == 422
    assert "14 days ahead" in response.json()["detail"]


def test_duplicate_booking_returns_409() -> None:
    client = make_client()
    sauna_id = create_sauna(client)

    first_apartment = create_apartment(client, "A1")
    second_apartment = create_apartment(client, "A2")

    created = client.post(
        URL,
        json=booking_body(sauna_id, first_apartment),
    )

    assert created.status_code == 201

    response = client.post(
        URL,
        json=booking_body(sauna_id, second_apartment),
    )

    assert response.status_code == 409
    assert "overlaps" in response.json()["detail"]


def test_weekly_booking_limit_returns_422() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    created = client.post(
        URL,
        json=booking_body(sauna_id, apartment_id),
    )

    assert created.status_code == 201

    response = client.post(
        URL,
        json=booking_body(
            sauna_id,
            apartment_id,
            START + timedelta(days=1),
        ),
    )

    assert response.status_code == 422
    assert "the limit is 1" in response.json()["detail"]


def test_booking_conflicting_with_weekly_turn_returns_409() -> None:
    client = make_client()
    sauna_id = create_sauna(client)

    first_apartment = create_apartment(client, "A1")
    second_apartment = create_apartment(client, "A2")

    weekly_turn = client.post(
        "/api/v1/weekly-turns",
        json={
            "sauna_id": sauna_id,
            "apartment_id": first_apartment,
            "weekday": START.weekday(),
            "start_time": "18:00",
        },
    )

    assert weekly_turn.status_code == 201

    response = client.post(
        URL,
        json=booking_body(sauna_id, second_apartment),
    )

    assert response.status_code == 409
    assert "weekly fixed turn" in response.json()["detail"]


def test_valid_cancellation_returns_204() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    created = client.post(
        URL,
        json=booking_body(sauna_id, apartment_id),
    )

    assert created.status_code == 201
    booking_id = created.json()["id"]

    response = client.delete(f"{URL}/{booking_id}", params={"apartment_id": apartment_id})

    assert response.status_code == 204


def test_late_cancellation_returns_422() -> None:
    client = make_client(START - timedelta(hours=1))
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    created = client.post(
        URL,
        json=booking_body(sauna_id, apartment_id),
    )

    assert created.status_code == 201
    booking_id = created.json()["id"]

    response = client.delete(f"{URL}/{booking_id}", params={"apartment_id": apartment_id})

    assert response.status_code == 422
    assert "cancelled at least" in response.json()["detail"]


def test_booked_slot_is_not_available() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    created = client.post(
        URL,
        json=booking_body(sauna_id, apartment_id),
    )

    assert created.status_code == 201

    response = client.get(
        f"/api/v1/saunas/{sauna_id}/availability",
        params={"booking_date": START.date().isoformat()},
    )

    assert response.status_code == 200
    assert "18:00:00" not in response.json()
    assert "19:00:00" in response.json()


def test_list_apartment_bookings() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    apartment_id = create_apartment(client, "A1")

    created = client.post(
        URL,
        json=booking_body(sauna_id, apartment_id),
    )

    assert created.status_code == 201

    response = client.get(f"/api/v1/apartments/{apartment_id}/bookings")

    assert response.status_code == 200
    assert len(response.json()["bookings"]) == 1
    assert response.json()["bookings"][0]["id"] == created.json()["id"]


def test_cancelling_another_apartments_booking_returns_403() -> None:
    client = make_client()
    sauna_id = create_sauna(client)
    owner_id = create_apartment(client, "A1")
    other_id = create_apartment(client, "A2")

    created = client.post(URL, json=booking_body(sauna_id, owner_id))
    assert created.status_code == 201

    response = client.delete(f"{URL}/{created.json()['id']}", params={"apartment_id": other_id})

    assert response.status_code == 403
