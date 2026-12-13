# Demo client

A small web page used in the presentation. It is a thin client for the REST API and is **not part of the backend architecture**: it contains no business rules, and every booking rule is checked by the backend. The page only shows what the API returns, including its error messages.

## Run

From the repository root, with the virtual environment activated (see the main README for installation and `.env`):

```bash
python demo-client/run.py
```

The script starts the database (`docker compose`), runs the migrations, adds the seed data and serves the API and this page from one server:

| URL | Content |
| --- | --- |
| `http://localhost:8000/` | Demo page |
| `http://localhost:8000/docs` | Swagger UI |

## What the page shows

- **Weekly schedule** of a sauna as seen by one apartment: click a free turn to book it (`POST /api/v1/bookings`), click your own booking to cancel it (`DELETE /api/v1/bookings/{id}`). On a phone the week is shown one day at a time.
- **My apartment**: weekly turn, one-off bookings and residents of the selected apartment.
- **API calls from this page**: every request the page sends, with its status code and time; failed requests show the error message from the API. Each line links to the same endpoint in Swagger UI (the links are built from `/openapi.json`).

## Files

| File | Purpose |
| --- | --- |
| `index.html` | The page (plain HTML, CSS and JavaScript, no build step) |
| `serve.py` | Mounts the page next to the unchanged application from `saunavuoro.main` |
| `run.py` | One-command start for the demo |
| `demo.sql` | Queries for the presentation (DBeaver or psql): bookings in Helsinki time, the weekly limit, all constraints, and a direct double booking that the database refuses |
