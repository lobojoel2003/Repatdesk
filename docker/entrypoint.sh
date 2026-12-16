#!/bin/sh
# Container entry point.
#   web        run migrations, then serve with gunicorn (default)
#   scheduler  run the daily Federal Register sync and digest
#   manage ... run any manage.py command
set -eu

wait_for_db() {
  python - <<'PY'
import sys, time
import django
django.setup()
from django.db import connection
for attempt in range(60):
    try:
        connection.ensure_connection()
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001
        print(f"Waiting for the database ({exc.__class__.__name__})...", flush=True)
        time.sleep(2)
print("Database did not become available", file=sys.stderr)
sys.exit(1)
PY
}

wait_for_migrations() {
  # The web container applies migrations; other containers wait for it.
  for _ in $(seq 1 90); do
    if python manage.py migrate --check >/dev/null 2>&1; then
      return 0
    fi
    echo "Waiting for database migrations..."
    sleep 2
  done
  echo "Migrations were not applied in time" >&2
  return 1
}

case "${1:-web}" in
  web)
    wait_for_db
    python manage.py migrate --noinput
    python manage.py check --deploy --fail-level ERROR
    exec gunicorn config.wsgi:application \
      --bind "0.0.0.0:${PORT:-8000}" \
      --workers "${GUNICORN_WORKERS:-3}" \
      --timeout "${GUNICORN_TIMEOUT:-60}" \
      --access-logfile - \
      --no-control-socket \
      --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}"
    ;;
  scheduler)
    wait_for_db
    wait_for_migrations
    exec python manage.py run_scheduler
    ;;
  manage)
    shift
    exec python manage.py "$@"
    ;;
  *)
    exec "$@"
    ;;
esac
