"""Checks that the API documentation is generated and up to date."""

import json
from pathlib import Path

from saunavuoro.api.app import create_app
from saunavuoro.domain.booking_rules import default_booking_rules
from saunavuoro.infrastructure.clock import SystemClock
from saunavuoro.infrastructure.persistence.in_memory import InMemoryUnitOfWork

EXPORTED = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def test_error_responses_are_documented() -> None:
    spec = create_app(
        uow_factory=InMemoryUnitOfWork, clock=SystemClock(), booking_rules=default_booking_rules()
    ).openapi()
    post = spec["paths"]["/api/v1/apartments"]["post"]
    assert {"201", "409", "422"} <= set(post["responses"])


def test_exported_openapi_is_up_to_date() -> None:
    spec = create_app(
        uow_factory=InMemoryUnitOfWork, clock=SystemClock(), booking_rules=default_booking_rules()
    ).openapi()
    assert json.loads(EXPORTED.read_text(encoding="utf-8")) == spec, (
        "docs/openapi.json is outdated. Run: python scripts/export_openapi.py"
    )
