"""API tests for /saunas: real FastAPI app, in-memory storage."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from saunavuoro.api.app import create_app
from saunavuoro.domain.booking_rules import default_booking_rules
from saunavuoro.infrastructure.clock import SystemClock
from saunavuoro.infrastructure.persistence.in_memory import InMemoryUnitOfWork

URL = "/api/v1/saunas"
SAUNA = {
    "name": "Lower sauna",
    "opens_at": "17:00",
    "closes_at": "22:00",
}


def make_client() -> TestClient:
    uow = InMemoryUnitOfWork()
    return TestClient(
        create_app(
            uow_factory=lambda: uow, clock=SystemClock(), booking_rules=default_booking_rules()
        )
    )


def test_crud_flow() -> None:
    client = make_client()

    created = client.post(URL, json=SAUNA)
    assert created.status_code == 201
    sauna_id = created.json()["id"]
    assert created.json()["turn_length_minutes"] == 60

    assert client.get(f"{URL}/{sauna_id}").json()["name"] == "Lower sauna"
    assert [s["name"] for s in client.get(URL).json()] == ["Lower sauna"]

    updated = client.put(
        f"{URL}/{sauna_id}",
        json=SAUNA | {"name": "Upper sauna", "opens_at": "18:00", "closes_at": "21:00"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Upper sauna"
    assert updated.json()["opens_at"] == "18:00:00"

    assert client.delete(f"{URL}/{sauna_id}").status_code == 204
    assert client.get(f"{URL}/{sauna_id}").status_code == 404


def test_invalid_opening_hours_return_422() -> None:
    client = make_client()
    response = client.post(URL, json=SAUNA | {"closes_at": "16:00"})
    assert response.status_code == 422


def test_administrator_can_set_and_update_booking_rules() -> None:
    client = make_client()
    rules = {
        "turn_length_minutes": 90,
        "max_extra_bookings_per_week": 3,
        "max_days_ahead": 30,
        "cancellation_deadline_hours": 4,
    }

    created = client.post(URL, json=SAUNA | rules)
    assert created.status_code == 201
    body = created.json()
    assert {name: body[name] for name in rules} == rules

    sauna_id = body["id"]
    new_rules = {
        "turn_length_minutes": 30,
        "max_extra_bookings_per_week": 0,
        "max_days_ahead": 7,
        "cancellation_deadline_hours": 1,
    }
    updated = client.put(f"{URL}/{sauna_id}", json=SAUNA | new_rules)
    assert updated.status_code == 200
    assert {name: updated.json()[name] for name in new_rules} == new_rules


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("turn_length_minutes", 0),
        ("max_extra_bookings_per_week", -1),
        ("max_days_ahead", -1),
        ("cancellation_deadline_hours", -1),
    ],
)
def test_invalid_booking_rules_return_422(field: str, value: int) -> None:
    response = make_client().post(URL, json=SAUNA | {field: value})
    assert response.status_code == 422


def test_schedule_lists_every_turn_of_the_day() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(f"{URL}/{sauna_id}/schedule", params={"start_date": "2026-12-01"})

    assert response.status_code == 200
    assert [t["status"] for t in response.json()] == ["free"] * 5


def test_schedule_longer_than_a_week_returns_422() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(
        f"{URL}/{sauna_id}/schedule", params={"start_date": "2026-12-01", "days": 8}
    )

    assert response.status_code == 422


def test_schedule_for_a_given_day_using_date() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(f"{URL}/{sauna_id}/schedule", params={"date": "2026-12-01"})

    assert response.status_code == 200
    assert len(response.json()) == 5
    assert {turn["starts_at"][:10] for turn in response.json()} == {"2026-12-01"}


def test_schedule_for_a_given_iso_week() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(f"{URL}/{sauna_id}/schedule", params={"week": "2026-W49"})

    assert response.status_code == 200
    assert len(response.json()) == 35
    assert response.json()[0]["starts_at"].startswith("2026-11-30")
    assert response.json()[-1]["starts_at"].startswith("2026-12-06")


def test_schedule_week_accepts_any_date_in_the_week() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(f"{URL}/{sauna_id}/schedule", params={"week": "2026-12-03"})

    assert response.status_code == 200
    assert response.json()[0]["starts_at"].startswith("2026-11-30")


def test_schedule_for_seven_days_from_week_start() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(
        f"{URL}/{sauna_id}/schedule", params={"week_start": "2026-11-30"}
    )

    assert response.status_code == 200
    assert len(response.json()) == 35


def test_schedule_with_more_than_one_period_returns_422() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(
        f"{URL}/{sauna_id}/schedule",
        params={"date": "2026-12-01", "week": "2026-W49"},
    )

    assert response.status_code == 422


def test_schedule_without_a_period_returns_422() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    assert client.get(f"{URL}/{sauna_id}/schedule").status_code == 422


def test_schedule_with_an_invalid_week_returns_422() -> None:
    client = make_client()
    sauna_id = client.post(URL, json=SAUNA).json()["id"]

    response = client.get(f"{URL}/{sauna_id}/schedule", params={"week": "not-a-week"})

    assert response.status_code == 422


def test_schedule_for_an_unknown_sauna_returns_404() -> None:
    client = make_client()

    response = client.get(
        f"{URL}/{uuid4()}/schedule", params={"date": "2026-12-01"}
    )

    assert response.status_code == 404
