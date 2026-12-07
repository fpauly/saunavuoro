# Architecture and Design

## Diagrams

| Diagram | File |
| ------- | ---- |
| Layer component diagram | [diagrams/layer-component-diagram.svg](diagrams/layer-component-diagram.svg) |
| Data model (ER) | [diagrams/er-data-model.svg](diagrams/er-data-model.svg) |
| Deployment | [diagrams/deployment-diagram.svg](diagrams/deployment-diagram.svg) |
| Sequence: create an apartment | [diagrams/sequence-create-apartment.svg](diagrams/sequence-create-apartment.svg) |
| Components of the booking feature | [below](#booking-components) |
| Sequence: create a booking | [below](#request-flow-post-apiv1bookings) |

## Layers and the dependency rule

```text
              main.py  (composition root: chooses implementations, wires everything)
                 |
       +---------+----------+
       v                    v
      api             infrastructure
  (FastAPI routers,    (SQLAlchemy models, repositories,
   schemas)             unit of work, config)
       |                    |   implements the ports
       +---------+----------+
                 v
            application
       (use cases + ports)
                 |
                 v
              domain
   (entities, business rules, errors)
```

Source code dependencies point **inward only**:

| Layer          | May import                  | Must not import                                 |
| -------------- | --------------------------- | ----------------------------------------------- |
| domain         | standard library only       | application, api, infrastructure, any framework |
| application    | domain                      | api, infrastructure, FastAPI, SQLAlchemy        |
| infrastructure | application (ports), domain | api                                             |
| api            | application, domain         | infrastructure                                  |
| `main.py`      | everything                  | –                                               |

## Example feature: Apartment

`Apartment` is implemented through every layer and is the model for all other features.

| Layer          | File                                                  | What it does                                               |
| -------------- | ----------------------------------------------------- | ---------------------------------------------------------- |
| domain         | `domain/apartment.py`, `domain/errors.py`             | Entity and its rule (number not empty, max 20 chars)       |
| application    | `application/ports.py`                                | `ApartmentRepository` interface, `UnitOfWork`              |
| application    | `application/use_cases/apartments.py`                 | Create, Get, List, Update, Delete (one class per use case) |
| infrastructure | `infrastructure/persistence/models.py`                | `ApartmentModel` and the ORM models of all other tables    |
| infrastructure | `infrastructure/persistence/apartment_repository.py`  | SQLAlchemy repository, converts model ↔ entity             |
| infrastructure | `infrastructure/persistence/in_memory.py`             | In-memory repository for tests                             |
| infrastructure | `infrastructure/persistence/unit_of_work.py`          | Transaction: commit or roll back                           |
| api            | `api/schemas/apartments.py`                           | Request/response models, entity → response                 |
| api            | `api/routers/apartments.py`                           | `/api/v1/apartments` endpoints, calls use cases only       |
| api            | `api/errors.py`                                       | Errors → HTTP status (404, 409, 422)                       |
| api            | `api/schemas/errors.py`                               | Error response models + `error_responses()` for OpenAPI    |
| migrations     | `migrations/versions/0001_create_apartments.py`       | Creates the table                                          |
| migrations     | `migrations/versions/0002_create_remaining_tables.py` | Creates residents, saunas, weekly_turns, bookings          |

### Request flow: `POST /api/v1/apartments`

1. The router validates the JSON body with `ApartmentIn`.
2. The router calls `CreateApartment(uow).execute(number)`. The `uow` is injected (Dependency Injection); the router does not know it is SQLAlchemy.
3. The use case creates an `Apartment` (the domain checks the number), checks that the number is unique and saves it through the repository port, then commits.
4. The router converts the entity to `ApartmentOut` and returns `201`. If an error is raised, `api/errors.py` turns it into `404`, `409` or `422`.

## Shared foundation (already in place)

Everything below exists for all features, so each feature only adds its own files:

| What                      | Where                                                                               |
| ------------------------- | ----------------------------------------------------------------------------------- |
| Entities (fields only)    | `domain/resident.py`, `domain/weekly_turn.py`, `domain/booking.py`                  |
| Sauna + time grid         | `domain/sauna.py`: `turn_start_times()`, `is_turn_start()`, `turn_end()`            |
| Repository ports, `Clock` | `application/ports.py`                                                              |
| SQL repositories          | `infrastructure/persistence/*_repository.py`, all in `unit_of_work.py`              |
| In-memory repositories    | `infrastructure/persistence/in_memory.py`                                           |
| Clock                     | `infrastructure/clock.py`: `SystemClock` (Europe/Helsinki), `FixedClock` for tests  |
| Local time                | `domain/local_time.py`: `HELSINKI`, `week_of()`; the only place the time zone is set |
| Empty routers             | `api/routers/{residents,saunas,weekly_turns,bookings}.py`, included in `api/app.py` |

Errors:

| Raise                                        | Layer       | HTTP |
| -------------------------------------------- | ----------- | ---- |
| `RuleViolationError("...")`                  | domain      | 422  |
| `NotFoundError(resource, id)`                | application | 404  |
| `ConflictError("...")`, `AlreadyExistsError` | application | 409  |
| `SlotTakenError("...")`                     | domain      | 409  |
| `NotAllowedError("...")`                    | application | 403  |

A database constraint error on `commit()` (for example two bookings of the same turn, or deleting
a sauna that still has bookings) is turned into `ConflictError` by the unit of work.

Times: `Clock.now()` returns an aware datetime in Europe/Helsinki. Use cases get the clock as a
constructor argument; routers get it with the `CurrentClock` dependency. Bookings are stored as UTC.

## How to add a feature (copy the Apartment example)

Example: `Sauna`.

1. **Domain** – add the rules to the entity (`domain/sauna.py`). Raise `RuleViolationError`.
2. **Use cases** – `application/use_cases/saunas.py`: one class per use case.
3. **API** – `api/schemas/saunas.py`, and the endpoints in `api/routers/saunas.py`.
   - Give every endpoint a `summary=`, a docstring (shown as the description in Swagger UI) and `responses=error_responses(...)` listing the error codes it can return.
   - Add a `Field(description=..., examples=[...])` to schema fields.
4. **Tests** – `tests/unit/domain/`, `tests/unit/application/`, `tests/integration/`.
5. If a repository method is missing, add it to the port in `application/ports.py`, the SQL
   repository and the in-memory repository.
6. Only if you change a table: `alembic revision --autogenerate -m "..."` (database must be running), then check the generated file.
7. Run `python scripts/export_openapi.py` to update `docs/openapi.json`, then `pytest` and `mypy` before committing.

## API documentation (OpenAPI)

FastAPI generates an OpenAPI 3.1 specification from the code (code-first). It is served at `/openapi.json` and shown by Swagger UI (`/docs`) and ReDoc (`/redoc`). A copy is kept in `docs/openapi.json`; a test fails if the copy is out of date.

## Business rules and validation

Business rules are enforced in the Domain and Application layers, independently of the REST API and database implementation.

The rules of a one-off booking are separate classes in `domain/booking_rules.py` ([ADR 0006](adr/0006-booking-rules-as-components.md)). `CreateBooking` loads a `BookingContext` once and calls every rule in the list it was given; `main.py` passes `default_booking_rules()` to `create_app()`. To add a rule, write a new class with a `check(booking, context)` method and add it to `default_booking_rules()`.

### Implemented business rules

- Bookings must have valid, timezone-aware start and end times.
- Bookings must follow the sauna's opening hours and configured turn duration.
- An apartment can have at most one weekly fixed turn.
- Extra bookings are limited by the weekly booking limit of the sauna (counted per sauna).
- Bookings cannot be made in the past.
- Bookings cannot exceed the configured maximum advance booking period.
- Cancellations must respect the configured cancellation deadline.
- Overlapping one-off bookings are rejected.
- Conflicts between weekly fixed turns and one-off bookings are rejected when creating bookings or assigning and changing weekly turns.
- A sauna's opening hours or turn length cannot be changed while a weekly turn or a future booking would no longer fit them (`409`).
- Invalid operations return descriptive error messages.

### Booking components

```mermaid
flowchart TB
    subgraph API
        BR[routers/bookings.py]
        DEP[dependencies.py<br/>Uow, CurrentClock, BookingRules]
    end
    subgraph Application
        UC[use_cases/bookings.py<br/>CreateBooking, CancelBooking,<br/>CheckAvailability, ListApartmentBookings]
        PORTS[ports.py<br/>UnitOfWork, BookingRepository,<br/>WeeklyTurnRepository, Clock]
    end
    subgraph Domain
        RULES[booking_rules.py<br/>BookingRule, BookingContext,<br/>5 rule classes]
        ENT[booking.py, sauna.py, weekly_turn.py]
        LT[local_time.py]
    end
    subgraph Infrastructure
        SQL[booking_repository.py<br/>unit_of_work.py]
        CLK[clock.py<br/>SystemClock, FixedClock]
    end
    MAIN[main.py<br/>composition root]

    BR --> DEP
    BR --> UC
    UC --> PORTS
    UC --> RULES
    RULES --> ENT
    RULES --> LT
    SQL -. implements .-> PORTS
    CLK -. implements .-> PORTS
    MAIN --> BR
    MAIN --> SQL
    MAIN --> CLK
    MAIN --> RULES
```

All arrows point inward. `tests/unit/test_dependency_rule.py` fails if a layer imports an outer layer or a framework it must not use.

### Request flow: `POST /api/v1/bookings`

```mermaid
sequenceDiagram
    participant C as Client
    participant R as routers/bookings.py
    participant U as CreateBooking
    participant W as UnitOfWork
    participant Rules as BookingRule list
    C->>R: POST /api/v1/bookings
    R->>U: CreateBooking(uow, clock, rules).execute(...)
    U->>W: get sauna and apartment
    alt not found
        U-->>R: NotFoundError
        R-->>C: 404
    end
    U->>W: load bookings, weekly turns, apartment's bookings of the week
    U->>Rules: check(booking, context) for every rule
    alt a rule is broken
        Rules-->>R: RuleViolationError / SlotTakenError
        R-->>C: 422 / 409
    end
    U->>W: add(booking), commit()
    R-->>C: 201 BookingOut
```

### Sauna schedule

`GET /api/v1/saunas/{id}/schedule` returns every turn of the sauna for a day or a week. An administrator selects the period with one of `date=2026-12-01` (one day), `week=2026-W49` or `week=2026-12-01` (the Monday–Sunday week), `week_start=2026-11-30` (seven days from that date), or `start_date=2026-12-01&days=7` (one to seven days). Each turn is `free`, `weekly` or `booked`, with the apartment that has it (`domain/schedule.py`, `GetSaunaSchedule`).

### Apartment weekly turn

An administrator can manage an apartment's fixed turn through the apartment resource, without knowing the turn id: `GET`, `POST`, `PUT` and `DELETE /api/v1/apartments/{id}/weekly-turn`. `POST` assigns a turn and rejects a second one (`409`); `PUT` assigns a turn when the apartment has none and changes the existing turn otherwise. The flat `/api/v1/weekly-turns` endpoints remain available for listing turns and managing them by id. Both route sets use the same use cases and business rules (`application/use_cases/weekly_turns.py`).

### Time handling

Booking times are compared and stored in UTC. Sauna opening hours, recurring weekly turns and calendar week boundaries are evaluated in the Europe/Helsinki time zone (`domain/local_time.py`).

Every use case that needs the current time (bookings, weekly turns, updating a sauna) gets a `Clock` in its constructor; routers get it with the `CurrentClock` dependency. No use case calls `datetime.now()` ([ADR 0005](adr/0005-time-handling.md)).

### Default booking policy

| Rule                           | Default    |
| ------------------------------ | ---------- |
| Turn duration                  | 60 minutes |
| Extra bookings per week        | 1          |
| Maximum advance booking period | 14 days    |
| Cancellation deadline          | 2 hours    |

Calendar weeks run from Monday to Sunday. The advance booking period is calculated as an elapsed duration. Cancellation is permitted exactly at the cancellation deadline.

The weekly limit is counted per sauna: bookings in another sauna do not count towards the limit of the sauna being booked, because each sauna has its own `max_extra_bookings_per_week`.

### Concurrency and limitations

Database uniqueness constraints prevent duplicate booking slots and duplicate weekly turns. Database integrity errors are converted into application-level conflict errors.

Application-level validation prevents overlapping bookings and violations of booking limits during normal sequential operations. However, concurrent transactions may still bypass some application-level checks.

Full concurrency protection would require additional transaction isolation or locking mechanisms. This remains a potential future improvement.

### Testing

Business rules are covered by domain unit tests, application unit tests, in-memory repository tests and API integration tests. FixedClock is used to make time-dependent tests deterministic.

Concurrent PostgreSQL transactions have not been independently tested.
