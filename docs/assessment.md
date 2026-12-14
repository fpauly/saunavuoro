# Assessment Criteria: Where to Find It

This page answers each criterion of the course assessment table with a short explanation and links to the code or documentation that shows it. Links open the exact file and lines on GitHub.

Checked on 2026-12-12 against `main` (`99bb95b`): `pytest` 164 passed (114 unit, 50 integration), `mypy --strict` no issues in 52 files.

| Category | Points |
| --- | --- |
| [A. Clean architecture](#a-clean-architecture) | 8 |
| [B. Quality of architecture and design principles](#b-quality-of-architecture-and-design-principles) | 8 |
| [C. Domain-based design and code quality](#c-domain-based-design-and-code-quality) | 2 |
| [D. Interfaces and integrations](#d-interfaces-and-integrations) | 4 |
| [E. Documentation and trade-off analysis](#e-documentation-and-trade-off-analysis) | 9 |
| [F. Testing and QA](#f-testing-and-qa) | 3 |

**Find by topic**

| Topic | Section |
| --- | --- |
| Clean Architecture layers, project structure | [A1](#a1-the-architecture-follows-the-dependency-rule-2-p), [A2](#a2-the-project-structure-reflects-clean-architecture-2-p) |
| Dependency rule (and the test that enforces it) | [A1](#a1-the-architecture-follows-the-dependency-rule-2-p) |
| Use cases, validation, error handling | [A3](#a3-the-application-layer-contains-use-cases-services-validation-and-error-handling-2-p) |
| SOLID principles | [B1](#b1-at-least-two-solid-principles-2-p) |
| Dependency Injection, composition root | [B2](#b2-dependency-injection-decouples-components-1-p) |
| Adding a new business rule, extensibility | [B3](#b3-maintainability-and-extension-with-minimal-impact-3-p) |
| Static typing (mypy strict) | [B4](#b4-static-typing-is-applied-consistently-2-p) |
| Domain model, entities, value objects | [C2](#c2-the-domain-layer-contains-entities-values--1-p) |
| REST API design, status codes | [D1](#d1-restful-api-best-practices-2-p) |
| Swagger / OpenAPI | [D2](#d2-interactive-swagger--openapi-documentation-2-p) |
| Diagrams | [E1](#e1-layer-component-diagram--two-other-architectural-diagrams-3-p) |
| Architecture Decision Records (ADRs) | [E2](#e2-main-architectural-decisions-are-documented-and-justified-3-p) |
| Trade-offs and alternatives | [E3](#e3-alternatives-and-trade-offs-are-discussed-1-p) |
| Benefits and drawbacks of Clean Architecture | [E4](#e4-benefits-and-drawbacks-of-clean-architecture-2-p) |
| Tests | [F1](#f1-unit-and-integration-tests-1-p), [F2](#f2-testing-follows-clean-architecture-2-p) |

---

## A. Clean architecture

### A1. The architecture follows the dependency rule (2 p)

Source code dependencies point inward only: `api` and `infrastructure` → `application` → `domain`. The domain and application layers import no framework (FastAPI, Pydantic, SQLAlchemy).

The rule is **enforced by a test**, not only by review. The test parses the imports of every file in each layer and fails on a forbidden one:

- [tests/unit/test_dependency_rule.py](../tests/unit/test_dependency_rule.py#L12-L22): forbidden imports per layer
- [tests/unit/test_dependency_rule.py](../tests/unit/test_dependency_rule.py#L36-L45): the test itself
- [docs/design.md: Layers and the dependency rule](design.md#layers-and-the-dependency-rule)
- [Layer component diagram](diagrams/layer-component-diagram.svg)

Inner layers define interfaces (ports) that outer layers implement, so the database code depends on the application, not the other way round:

- [application/ports.py](../src/saunavuoro/application/ports.py#L19-L92): repository, clock and unit of work interfaces (`Protocol`)
- [infrastructure/persistence/unit_of_work.py](../src/saunavuoro/infrastructure/persistence/unit_of_work.py): the SQL implementation

### A2. The project structure reflects Clean Architecture (2 p)

One package per layer, with a composition root on top:

| Layer | Folder |
| --- | --- |
| Entities (domain) | [src/saunavuoro/domain/](../src/saunavuoro/domain/) |
| Use cases (application) | [src/saunavuoro/application/](../src/saunavuoro/application/) |
| Interface adapters (REST API) | [src/saunavuoro/api/](../src/saunavuoro/api/) |
| Frameworks and drivers (infrastructure) | [src/saunavuoro/infrastructure/](../src/saunavuoro/infrastructure/) |
| Composition root | [src/saunavuoro/main.py](../src/saunavuoro/main.py) |

Tests mirror the layers: [tests/unit/domain/](../tests/unit/domain/), [tests/unit/application/](../tests/unit/application/), [tests/integration/](../tests/integration/). See also [README: Repository Structure](../README.md#repository-structure).

### A3. The application layer contains use cases, services, validation and error handling (2 p)

- **Use cases**: one class per use case with an `execute()` method, in [application/use_cases/](../src/saunavuoro/application/use_cases/). Example: [`CreateBooking`](../src/saunavuoro/application/use_cases/bookings.py#L84-L138) loads the data, checks every booking rule and saves inside one unit of work.
- **Validation**: existence and uniqueness checks in the use cases (for example [`CreateBooking`](../src/saunavuoro/application/use_cases/bookings.py#L110-L116) returns *not found* for a missing sauna or apartment); business rule validation in the domain, called by the use cases.
- **Error handling**: typed errors in [application/errors.py](../src/saunavuoro/application/errors.py) (`NotFoundError`, `ConflictError`, `AlreadyExistsError`, `NotAllowedError`) and [domain/errors.py](../src/saunavuoro/domain/errors.py) (`RuleViolationError`, `SlotTakenError`).

**Result types or an equivalent technique:** we use **typed exceptions** as the equivalent technique. The decision, the alternative (result types) and the trade-off are documented in [ADR 0003](adr/0003-use-exceptions-for-errors.md) and [trade-offs.md §3.2](trade-offs.md#32-exceptions-or-result-types). The exceptions are mapped to HTTP status codes in a single place ([api/errors.py](../src/saunavuoro/api/errors.py#L16-L28)), so use cases never deal with HTTP.

### A4. The interface adapters layer converts data and has no business logic (1 p)

Each router only does three things: convert the request into arguments, call one use case, and convert the result into a response schema.

- Router example: [api/routers/bookings.py `create_booking`](../src/saunavuoro/api/routers/bookings.py#L45-L66)
- Request / response models with conversion from entities (`from_entity`): [api/schemas/bookings.py](../src/saunavuoro/api/schemas/bookings.py)
- Error → HTTP conversion: [api/errors.py](../src/saunavuoro/api/errors.py)

No router contains an `if` about business rules; the only loops convert lists of entities into response models. The test [test_dependency_rule.py](../tests/unit/test_dependency_rule.py#L21) also forbids the API from importing infrastructure.

### A5. Frameworks and drivers hold infrastructure, isolated from business rules (1 p)

- Database: SQLAlchemy ORM models and constraints in [infrastructure/persistence/models.py](../src/saunavuoro/infrastructure/persistence/models.py), repositories in [infrastructure/persistence/](../src/saunavuoro/infrastructure/persistence/), migrations in [migrations/versions/](../migrations/versions/)
- Configuration: [infrastructure/config.py](../src/saunavuoro/infrastructure/config.py)
- System clock: [infrastructure/clock.py](../src/saunavuoro/infrastructure/clock.py)
- Web framework: FastAPI is used only in [api/](../src/saunavuoro/api/) and wired in [main.py](../src/saunavuoro/main.py)

The ORM models are separate from the domain entities; repositories convert between them, so no SQLAlchemy type reaches the domain.

---

## B. Quality of architecture and design principles

### B1. At least two SOLID principles (2 p)

| Principle | Where |
| --- | --- |
| **Single Responsibility** | One class per use case: [use_cases/apartments.py](../src/saunavuoro/application/use_cases/apartments.py) (`CreateApartment`, `GetApartment`, `UpdateApartment`…); one class per booking rule: [domain/booking_rules.py](../src/saunavuoro/domain/booking_rules.py#L40-L112) |
| **Open/Closed** | New booking rules are added as new classes to [`default_booking_rules()`](../src/saunavuoro/domain/booking_rules.py#L115-L124) without changing `CreateBooking`, which [loops over the rules](../src/saunavuoro/application/use_cases/bookings.py#L132-L133). See [ADR 0006](adr/0006-booking-rules-as-components.md). |
| **Liskov Substitution** | `InMemoryUnitOfWork` and `SqlAlchemyUnitOfWork` are interchangeable; the same repository tests run against both ([`any_uow` fixture](../tests/integration/test_repositories.py#L29)). `SystemClock` and `FixedClock` are interchangeable ([infrastructure/clock.py](../src/saunavuoro/infrastructure/clock.py)). |
| **Interface Segregation** | One small port per repository instead of one big data access interface ([application/ports.py](../src/saunavuoro/application/ports.py#L19-L68)); a booking rule only needs `check()` ([`BookingRule`](../src/saunavuoro/domain/booking_rules.py#L34-L37)). |
| **Dependency Inversion** | Use cases depend on the `UnitOfWork` and `Clock` abstractions ([ports.py](../src/saunavuoro/application/ports.py#L67-L92)), not on SQLAlchemy or the system time. |

Also summarised in [trade-offs.md §2](trade-offs.md#benefits-we-have-seen).

### B2. Dependency Injection decouples components (1 p)

- The composition root [main.py](../src/saunavuoro/main.py#L13-L19) is the only place where concrete classes are chosen (SQL unit of work, system clock, booking rules).
- [`create_app()`](../src/saunavuoro/api/app.py#L30-L43) receives them as parameters.
- Routers get them through FastAPI `Depends`: [api/dependencies.py](../src/saunavuoro/api/dependencies.py).
- Use cases receive them in the constructor: [`CreateBooking.__init__`](../src/saunavuoro/application/use_cases/bookings.py#L90-L93).
- Tests inject an in-memory unit of work and a fixed clock instead: [tests/integration/test_bookings_api.py](../tests/integration/test_bookings_api.py#L19-L29), [tests/conftest.py](../tests/conftest.py).

### B3. Maintainability and extension with minimal impact (3 p)

- **New business rule** = one new class + one line in `default_booking_rules()`; no change in the use case, API or database ([ADR 0006](adr/0006-booking-rules-as-components.md)).
- **New feature** follows a fixed recipe, layer by layer: [design.md: How to add a feature](design.md#how-to-add-a-feature-copy-the-apartment-example). Residents, saunas, weekly turns and bookings were built by different team members with the same structure.
- **Replaceable infrastructure**: the database, clock and framework are chosen only in `main.py`; the tests already swap PostgreSQL for SQLite or in-memory storage without changing application code.
- **Safety net**: 164 tests, strict typing and the dependency rule test catch regressions.
- Future extensions and risks: [trade-offs.md §4](trade-offs.md#4-risks-and-future-work).

### B4. Static typing is applied consistently (2 p)

- `mypy` runs in **strict** mode: [pyproject.toml](../pyproject.toml#L36-L37). Result on 2026-12-12: *Success: no issues found in 52 source files*.
- All functions have type hints; ports are typed `Protocol` classes ([ports.py](../src/saunavuoro/application/ports.py)); the API uses typed Pydantic models and `Annotated` dependencies ([dependencies.py](../src/saunavuoro/api/dependencies.py)).

---

## C. Domain-based design and code quality

### C1. Names follow the domain terminology (1 p)

Names come from the domain of Finnish building saunas: `Apartment`, `Resident`, `Sauna`, `WeeklyTurn` (fixed weekly *saunavuoro*), `Booking` (one-off turn), `turn_length_minutes`, `max_extra_bookings_per_week`, `cancellation_deadline_hours`. Use cases are named after what the user does: `CreateBooking`, `CancelBooking`, `CheckAvailability`, `AssignWeeklyTurn`, `GetSaunaSchedule`. Rules are named after the rule: [`StartsOnTurn`, `WithinBookingWindow`, `NoWeeklyTurnClash`, `TurnIsFree`, `WeeklyBookingLimit`](../src/saunavuoro/domain/booking_rules.py#L40-L112).

### C2. The domain layer contains entities, values, … (1 p)

| Kind | Where |
| --- | --- |
| Entities (with identity and own rules) | [Sauna](../src/saunavuoro/domain/sauna.py#L8-L34), [Booking](../src/saunavuoro/domain/booking.py#L9-L37), [WeeklyTurn](../src/saunavuoro/domain/weekly_turn.py), [Apartment](../src/saunavuoro/domain/apartment.py), [Resident](../src/saunavuoro/domain/resident.py) |
| Value objects (immutable, no identity) | [`ScheduledTurn`, `TurnStatus`](../src/saunavuoro/domain/schedule.py#L15-L26), [`BookingContext`](../src/saunavuoro/domain/booking_rules.py#L20-L31) |
| Domain rules / policies | [domain/booking_rules.py](../src/saunavuoro/domain/booking_rules.py), [`Booking.check_cancellation`](../src/saunavuoro/domain/booking.py#L27-L37), [`WeeklyTurn.check_fits`](../src/saunavuoro/domain/weekly_turn.py#L28) |
| Domain service | [`build_schedule`](../src/saunavuoro/domain/schedule.py#L28), [`week_of`](../src/saunavuoro/domain/local_time.py#L9-L15) |
| Domain errors | [domain/errors.py](../src/saunavuoro/domain/errors.py) |

Entities validate themselves when created, for example [`Sauna.__post_init__`](../src/saunavuoro/domain/sauna.py#L19-L34) rejects closing before opening.

---

## D. Interfaces and integrations

### D1. RESTful API best practices (2 p)

- **Resources as nouns, HTTP methods as verbs**: `POST/GET /apartments`, `GET/PUT/DELETE /apartments/{id}`, same for residents, saunas, weekly turns; full list in [README: API Access](../README.md#api-access).
- **Sub-resources**: `GET /saunas/{id}/schedule`, `GET /saunas/{id}/availability`, `GET /apartments/{id}/bookings`.
- **Versioned base path** `/api/v1` ([app.py](../src/saunavuoro/api/app.py#L51-L54)).
- **Status codes**: `201` on create, `204` on delete ([routers/bookings.py](../src/saunavuoro/api/routers/bookings.py#L45-L48)), `404` missing, `409` conflict, `403` another apartment's booking, `422` broken rule ([api/errors.py](../src/saunavuoro/api/errors.py#L16-L28)).
- **Consistent JSON errors** with a `detail` field that says which rule was broken ([schemas/errors.py](../src/saunavuoro/api/schemas/errors.py)).
- **Filtering with query parameters**: `GET /residents?apartment_id=`, `GET /weekly-turns?sauna_id=`.

Known limitation: there is no authentication, so `DELETE /bookings/{id}` takes the acting apartment as a query parameter (`?apartment_id=`). With authentication it would come from the logged-in user ([README: Limitations](../README.md#limitations)).

### D2. Interactive Swagger / OpenAPI documentation (2 p)

- Swagger UI at `/docs`, ReDoc at `/redoc`, specification at `/openapi.json` (generated by FastAPI, code-first: [ADR 0004](adr/0004-use-fastapi-and-postgresql.md)).
- Each endpoint has a summary, description, tags and documented error responses ([`error_responses()`](../src/saunavuoro/api/schemas/errors.py#L37); tag descriptions in [app.py](../src/saunavuoro/api/app.py#L21-L27)).
- Exported copy: [docs/openapi.json](openapi.json), updated with [scripts/export_openapi.py](../scripts/export_openapi.py).
- Tested: [tests/integration/test_openapi.py](../tests/integration/test_openapi.py).

---

## E. Documentation and trade-off analysis

### E1. Layer component diagram + two other architectural diagrams (3 p)

| Diagram | File |
| --- | --- |
| Layer component diagram | [diagrams/layer-component-diagram.svg](diagrams/layer-component-diagram.svg) |
| Deployment diagram | [diagrams/deployment-diagram.svg](diagrams/deployment-diagram.svg) |
| Data model (ER) | [diagrams/er-data-model.svg](diagrams/er-data-model.svg) |
| Sequence: create an apartment | [diagrams/sequence-create-apartment.svg](diagrams/sequence-create-apartment.svg) |
| Sequence: create a booking | [design.md: Request flow POST /bookings](design.md#request-flow-post-apiv1bookings) (Mermaid) |
| Booking rule components | [design.md: Booking components](design.md#booking-components) (Mermaid) |

### E2. Main architectural decisions are documented and justified (3 p)

Architecture Decision Records, each with *Context*, *Decision*, *Alternatives considered* and *Consequences*:

| ADR | Decision |
| --- | --- |
| [0001](adr/0001-use-clean-architecture.md) | Use Clean Architecture |
| [0002](adr/0002-prevent-double-bookings-with-database-constraints.md) | Prevent double bookings with database constraints and a unit of work |
| [0003](adr/0003-use-exceptions-for-errors.md) | Report errors with typed exceptions mapped to HTTP status codes |
| [0004](adr/0004-use-fastapi-and-postgresql.md) | FastAPI with code-first OpenAPI, PostgreSQL with SQLAlchemy |
| [0005](adr/0005-time-handling.md) | Injected clock, local time in the domain, UTC in the database |
| [0006](adr/0006-booking-rules-as-components.md) | Booking rules as separate rule components |

ADR 0002 in the code: the unique constraint [`uq_bookings_slot`](../src/saunavuoro/infrastructure/persistence/models.py#L81), and the unit of work turns a database conflict into `ConflictError` ([unit_of_work.py](../src/saunavuoro/infrastructure/persistence/unit_of_work.py#L48-L50)).

### E3. Alternatives and trade-offs are discussed (1 p)

- Every ADR has an *Alternatives considered* section, for example [ADR 0001](adr/0001-use-clean-architecture.md#alternatives-considered), [ADR 0003](adr/0003-use-exceptions-for-errors.md#alternatives-considered), [ADR 0006](adr/0006-booking-rules-as-components.md#alternatives-considered).
- [trade-offs.md §3](trade-offs.md#3-key-trade-offs-in-detail): where integrity is enforced, exceptions vs. result types, code-first vs. design-first API, testing strategy.
- Quality attributes that drive the design: [trade-offs.md §1](trade-offs.md#1-quality-attributes-that-drive-the-design).

### E4. Benefits and drawbacks of Clean Architecture (2 p)

[trade-offs.md §2](trade-offs.md#2-clean-architecture-benefits-and-drawbacks-for-this-project), based on our experience in this project:

- [Benefits](trade-offs.md#benefits-we-have-seen): rules tested without infrastructure, same tests against two implementations, a fixed recipe for features, replaceable infrastructure.
- [Drawbacks](trade-offs.md#drawbacks-we-have-seen): much more code for simple CRUD, data converted twice, two repository implementations, slower start, the dependency rule needs its own test.
- [Evaluation](trade-offs.md#evaluation): overhead for CRUD, pays off for the booking logic.

---

## F. Testing and QA

### F1. Unit and integration tests (1 p)

- **Unit tests** (114): domain entities and rules ([tests/unit/domain/](../tests/unit/domain/), e.g. [test_booking_rules.py](../tests/unit/domain/test_booking_rules.py)) and use cases ([tests/unit/application/](../tests/unit/application/), e.g. [test_booking_use_cases.py](../tests/unit/application/test_booking_use_cases.py)).
- **Integration tests** (50): the REST API through FastAPI's `TestClient` ([test_bookings_api.py](../tests/integration/test_bookings_api.py), [test_saunas_api.py](../tests/integration/test_saunas_api.py) …) and the SQL repositories against a real SQL database ([test_repositories.py](../tests/integration/test_repositories.py)).
- Run with `pytest` (no database or Docker needed).

### F2. Testing follows Clean Architecture (2 p)

- **Tests follow the layers**: domain tests use only domain classes; use case tests replace the database with [`InMemoryUnitOfWork`](../src/saunavuoro/infrastructure/persistence/in_memory.py) and the time with [`FixedClock`](../src/saunavuoro/infrastructure/clock.py#L11-L16), injected through the constructors ([test_booking_use_cases.py](../tests/unit/application/test_booking_use_cases.py#L31-L40)).
- **Same contract, two implementations**: [test_repositories.py](../tests/integration/test_repositories.py#L21-L30) runs every repository test against both the SQL and the in-memory unit of work, so the test double behaves like the real one.
- **The architecture itself is tested**: [test_dependency_rule.py](../tests/unit/test_dependency_rule.py).
- Strategy and its trade-offs: [trade-offs.md §3.4](trade-offs.md#34-testing-strategy), [design.md: Testing](design.md#testing).

Limitation: the integration tests use SQLite, not PostgreSQL, so PostgreSQL-specific behaviour (for example time zone storage) is checked only when running against the Docker database.

---

## Other required items

| Requirement | Where |
| --- | --- |
| Architecture documentation in the repository | [docs/design.md](design.md), [docs/adr/](adr/), [docs/trade-offs.md](trade-offs.md), [docs/diagrams/](diagrams/) |
| Documentation of AI use | [docs/ai-usage.md](ai-usage.md) |
| Approved topic | [docs/SaunaVuoro_Topic_Proposal.docx](SaunaVuoro_Topic_Proposal.docx) |
| Task list | [docs/tasks.md](tasks.md) |
