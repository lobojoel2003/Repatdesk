# Development

## Setup

Repatdesk needs Python 3.12 or 3.13 and PostgreSQL 16 (full-text search uses PostgreSQL features).

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
docker run -d --name repatdesk-db -p 5432:5432 \
  -e POSTGRES_USER=repatdesk -e POSTGRES_PASSWORD=repatdesk -e POSTGRES_DB=repatdesk postgres:16-alpine
export REPATDESK_DEBUG=1   # uses postgres://repatdesk:repatdesk@localhost:5432/repatdesk by default
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Sign in as `coordinator` / `repatdesk-demo-2026`.

## Checks

```bash
make check        # everything CI runs, except the Docker smoke test
make test         # pytest with coverage
make lint         # ruff check and ruff format --check
make format       # apply ruff formatting and fixes
```

Tests use `config/test_settings.py`, mock the Federal Register with `responses`, and never touch the
network. Coverage must stay at or above 85%.

## Project layout

```text
config/                 settings, URLs, WSGI/ASGI, test settings
repatdesk/
  core/                 office profile, watch terms, access protocols, audit log, roles,
                        dashboard, search, scheduler and admin commands
  notices/              Federal Register client, parsing, matching, sync, inbox views
  cases/                institutions, cases, deadline rules, letters (correspondence),
                        meetings, attendees, decisions, encrypted documents
  letters/              letter templates, sandboxed rendering, Word export
  feeds/                iCalendar feeds
templates/              server-rendered HTML (no inline scripts or styles: the CSP forbids them)
static/                 one stylesheet, one small script, the logo
tests/                  pytest suite and Federal Register fixtures
docker/entrypoint.sh    web / scheduler / manage entry points
```

## Conventions

- Keep culturally sensitive information out of code, fixtures, tests, screenshots and issues. The
  demo data is entirely invented and uses `DEMO-` document numbers.
- Any query that returns cases or their records must go through `.visible_to(user)`.
- New views must not add inline `<script>` or `style=""`; add to `static/` instead.
- Add migrations with `python manage.py makemigrations`; CI fails if one is missing.
- Update `CHANGELOG.md` under **Unreleased**.
