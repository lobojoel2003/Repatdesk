# Configuration

Repatdesk reads all settings from environment variables, normally set in `.env` next to
`docker-compose.yml`.

## Required

| Variable | Description |
| --- | --- |
| `REPATDESK_SECRET_KEY` | Long random string used to sign sessions. Keep it secret. |
| `REPATDESK_ENCRYPTION_KEYS` | Comma-separated Fernet keys for uploaded documents. The first encrypts; all decrypt. |
| `POSTGRES_PASSWORD` | Database password (compose builds `DATABASE_URL` from it). |
| `REPATDESK_ALLOWED_HOSTS` | Comma-separated host names that may serve Repatdesk. |

## Web and security

| Variable | Default | Description |
| --- | --- | --- |
| `REPATDESK_CSRF_TRUSTED_ORIGINS` | | Full origins such as `https://repatdesk.example.org`. |
| `REPATDESK_BEHIND_PROXY` | `false` | Trust `X-Forwarded-Proto` and `X-Forwarded-Host` from a reverse proxy. |
| `REPATDESK_SECURE_COOKIES` | `true` (unless debug) | Send cookies only over HTTPS. |
| `REPATDESK_SSL_REDIRECT` | `false` | Redirect HTTP to HTTPS in the app (usually the proxy does this). |
| `REPATDESK_HSTS_SECONDS` | `0` | Strict-Transport-Security max-age. |
| `REPATDESK_HSTS_INCLUDE_SUBDOMAINS` | `false` | Add `includeSubDomains` to HSTS. |
| `REPATDESK_HSTS_PRELOAD` | `false` | Add `preload` to HSTS. |
| `REPATDESK_SESSION_AGE` | `36000` | Session length in seconds (sessions also end when the browser closes). |
| `REPATDESK_TIME_ZONE` | `America/Denver` | Office time zone, used for dates and the daily sync. |
| `REPATDESK_MAX_UPLOAD_MB` | `50` | Largest document upload. |
| `REPATDESK_LOG_LEVEL` | `INFO` | Log level. |
| `REPATDESK_DEBUG` | `false` | Development only. Never enable on a real server. |
| `DATABASE_URL` | | Set by compose. Must point at PostgreSQL. |
| `REPATDESK_DATA_DIR` | `/data` in the image | Where encrypted documents are stored. |
| `GUNICORN_WORKERS` | `3` | gunicorn worker processes. |
| `GUNICORN_TIMEOUT` | `60` | gunicorn request timeout in seconds. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Proxy addresses gunicorn trusts for forwarded headers. |

## Federal Register sync

| Variable | Default | Description |
| --- | --- | --- |
| `REPATDESK_SYNC_HOUR` | `6` | Local hour (0–23) of the daily sync. |
| `REPATDESK_FR_INITIAL_LOOKBACK_DAYS` | `365` | How far back the very first sync reaches. |
| `REPATDESK_FR_FETCH_FULL_TEXT` | `true` | Download each notice's full text for matching and search. |
| `REPATDESK_FR_AGENCY` | `national-park-service` | Federal Register agency slug that publishes NAGPRA notices. |
| `REPATDESK_FR_API_URL` | `https://www.federalregister.gov/api/v1` | API base URL. |
| `REPATDESK_FR_TIMEOUT` | `30` | Request timeout in seconds. |
| `REPATDESK_USER_AGENT` | `Repatdesk (+https://github.com/lobojoel2003/Repatdesk)` | User agent sent to the API. |

Office-level choices, such as whether to open cases automatically for notices that name the tribe,
are made in the app under **Settings**.

## Email digest

| Variable | Default | Description |
| --- | --- | --- |
| `REPATDESK_DIGEST_ENABLED` | `false` | Email staff and coordinators a daily list of dates after the sync. |
| `REPATDESK_DIGEST_DAYS` | `14` | How many days ahead the digest looks. |
| `REPATDESK_EMAIL_BACKEND` | console | Use `django.core.mail.backends.smtp.EmailBackend` to send real mail. |
| `REPATDESK_EMAIL_HOST`, `REPATDESK_EMAIL_PORT` | `localhost`, `587` | SMTP server. |
| `REPATDESK_EMAIL_HOST_USER`, `REPATDESK_EMAIL_HOST_PASSWORD` | | SMTP credentials. |
| `REPATDESK_EMAIL_USE_TLS` | `true` | Use STARTTLS. |
| `REPATDESK_DEFAULT_FROM_EMAIL` | `repatdesk@localhost` | Sender address. |

## Build metadata (set by the image)

| Variable | Description |
| --- | --- |
| `REPATDESK_BUILD_NUMBER` | CI run number the image was built in. |
| `REPATDESK_GIT_SHA` | Commit the image was built from. |
| `REPATDESK_BUILD_DATE` | UTC build time. |
