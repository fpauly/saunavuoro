# SaunaVuoro

A backend application for booking sauna turns in a Finnish apartment building, built for the Software Architecture course (autumn 2026).

> **Status:** Complete for the course presentation (14 December 2026). Administration of apartments, residents and saunas, weekly fixed turns, one-off bookings with business rules, and the sauna schedule are implemented and documented.

## Project Overview

Many Finnish apartment buildings have a shared sauna that residents use in turns (_saunavuoro_). Each apartment can have a weekly fixed turn, and free hours can be booked separately.

SaunaVuoro provides a REST API for managing apartments, residents, saunas, weekly turns and one-off bookings. The application enforces the building's booking rules, such as preventing overlapping turns and limiting the number of bookings per week.

The project follows **Clean Architecture**, with the code split into four layers:

| Layer          | Folder                          | Responsibility                              |
| -------------- | ------------------------------- | ------------------------------------------- |
| Domain         | `src/saunavuoro/domain`         | Entities, value objects and business rules  |
| Application    | `src/saunavuoro/application`    | Use cases and interfaces (ports)            |
| API            | `src/saunavuoro/api`            | REST endpoints and request/response models  |
| Infrastructure | `src/saunavuoro/infrastructure` | Database access and other external concerns |

## Technology

- Python 3.12, FastAPI
- PostgreSQL, SQLAlchemy, Alembic
- pytest, mypy (strict), ruff
- Docker Compose (database)

## Repository Structure

```text
saunavuoro/
├── src/saunavuoro/
│   ├── domain/           # entities, business rules, errors
│   ├── application/      # use cases and ports (interfaces)
│   ├── api/              # FastAPI app, routers, schemas, error mapping
│   ├── infrastructure/   # database models, repositories, config
│   └── main.py           # composition root
├── migrations/           # Alembic migrations
├── scripts/              # utility scripts (OpenAPI export, demo seed)
├── demo-client/          # optional demo page for the presentation (not part of the backend)
├── tests/
│   ├── unit/
│   └── integration/
├── docs/
│   ├── adr/            # Architecture Decision Records
│   ├── diagrams/
│   ├── openapi.json    # exported API specification
│   └── ai-usage.md     # AI usage log
└── README.md
```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Setup

```bash
# On Powershell, use `Copy-Item .env.example .env` instead of `cp`.
cp .env.example .env              # adjust DB_PORT / DATABASE_URL if port 5432 is taken
docker compose up -d              # start PostgreSQL
alembic upgrade head              # create the tables
python scripts/seed.py            # optional: add demo data
```

## Seed Data

`python scripts/seed.py` fills the database with demo saunas, apartments, residents, weekly fixed turns and upcoming one-off bookings. It uses the normal application use cases, so all booking rules are applied.

The seed is idempotent: running it again keeps existing records and only adds missing ones. Use `DATABASE_URL` or `--database-url` to target another database:

```bash
python scripts/seed.py --database-url postgresql+psycopg://user:password@localhost:5432/saunavuoro
```

## Running the Application

```bash
uvicorn saunavuoro.main:app --reload
```

## API Access

Once running:

| URL                                   | Content                                  |
| ------------------------------------- | ---------------------------------------- |
| `http://localhost:8000/docs`          | Swagger UI – try the API in the browser  |
| `http://localhost:8000/redoc`         | ReDoc – read-only API documentation      |
| `http://localhost:8000/openapi.json`  | OpenAPI 3.1 specification                |

All endpoints are under `/api/v1`.

| Resource   | Endpoints                                                                 |
| ---------- | ------------------------------------------------------------------------- |
| Apartments | `POST/GET /apartments`, `GET/PUT/DELETE /apartments/{id}`                 |
| Residents  | `POST/GET /residents` (`?apartment_id=` filter), `GET/PUT/DELETE /residents/{id}` |
| Saunas     | `POST/GET /saunas`, `GET/PUT/DELETE /saunas/{id}`, `GET /saunas/{id}/schedule?start_date=&days=`, `GET /saunas/{id}/availability?booking_date=` |
| Weekly turns | `POST/GET /weekly-turns` (`?sauna_id=`, `?apartment_id=` filters), `GET/PUT/DELETE /weekly-turns/{id}` |
| Bookings   | `POST /bookings`, `DELETE /bookings/{id}?apartment_id=`, `GET /apartments/{id}/bookings` |

Rules:

- Apartment numbers are unique.
- A resident must belong to an existing apartment.
- An apartment can have at most one weekly turn, and a weekly turn slot (sauna, weekday, start time) belongs to at most one apartment.
- A weekly turn must start at one of the sauna's turn start times.
- A one-off booking is exactly one turn of the sauna, not in the past and at most `max_days_ahead` days ahead.
- A one-off booking cannot take a turn that is already booked or belongs to a weekly turn.
- An apartment can have at most `max_extra_bookings_per_week` one-off bookings per sauna in one calendar week (Monday–Sunday).
- A booking can be cancelled only by its own apartment, until `cancellation_deadline_hours` before it starts.
- A sauna's opening hours or turn length cannot be changed while a weekly turn or a future booking would no longer fit them.
- Missing resources return `404`; invalid input returns `422`; conflicting data returns `409`; changing another apartment's booking returns `403`.

A copy of the specification is stored in `docs/openapi.json`. Update it after changing the API:

```bash
python scripts/export_openapi.py
```

## Demo Client (optional)

A small web page that uses the API, for the presentation. One command starts the database, migrations, seed data, the API and the page:

```bash
python demo-client/run.py   # http://localhost:8000/ (page), http://localhost:8000/docs (Swagger)
```

See [`demo-client/README.md`](demo-client/README.md).

## Running Tests

```bash
pytest          # unit + integration tests (no database needed)
mypy            # strict type checking
```

## Documentation

- Architecture and design: `docs/design.md`
- Architecture decisions: `docs/adr/`
- Trade-off analysis: `docs/trade-offs.md`
- Assessment criteria and where each is shown: [`docs/assessment.md`](docs/assessment.md)
- AI usage: `docs/ai-usage.md`

## Assumptions

- The system serves a single apartment building with one or more saunas.
- Each sauna has its own turn length (60 minutes by default); turns follow each other from the opening time.
- All times are in the Europe/Helsinki time zone.

## Limitations

- Backend only. Swagger UI is used for testing and demonstration. `demo-client/` is a small optional page used in the presentation; it contains no business rules and is not part of the architecture.
- No authentication or authorisation.
- No payments or notifications.

## Team

- [fpauly](https://github.com/fpauly) (F. Y.)
- [danylosh](https://github.com/danylosh) (D. S.)
- [ronjaojala](https://github.com/ronjaojala) (R. O.)
- [kiiaaas](https://github.com/kiiaaas) (K. S.)
