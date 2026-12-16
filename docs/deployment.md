# Deploying Repatdesk

Repatdesk is designed to run on the tribe's own hardware or a server the tribe controls. The bundled
`docker-compose.yml` runs three containers:

| Service | What it does |
| --- | --- |
| `db` | PostgreSQL 16. Data in the `db` volume. |
| `web` | The Django app under gunicorn on port 8000. Applies database migrations on start. |
| `scheduler` | Pulls new NAGPRA notices from the Federal Register once a day and sends the optional digest. |

Encrypted documents live in the `documents` volume, mounted at `/data`.

## Requirements

- Linux with Docker Engine and the Compose plugin (amd64 or arm64; a small office server or a
  Raspberry Pi 5 class machine is enough for one office).
- Outbound HTTPS to `www.federalregister.gov` for the daily sync. Nothing else is needed outbound.
- A host name and TLS certificate if people connect from outside the office network.

## Install

1. Download the compose file and the example settings from the
   [latest release](https://github.com/lobojoel2003/Repatdesk/releases/latest):

   ```bash
   mkdir repatdesk && cd repatdesk
   curl -fsSLO https://github.com/lobojoel2003/Repatdesk/releases/latest/download/docker-compose.yml
   curl -fsSL -o .env https://github.com/lobojoel2003/Repatdesk/releases/latest/download/env.example
   ```

2. Generate secrets and paste the three printed lines into `.env`:

   ```bash
   docker run --rm --entrypoint python ghcr.io/lobojoel2003/repatdesk:latest -c "import secrets; from cryptography.fernet import Fernet; print('REPATDESK_SECRET_KEY=' + secrets.token_urlsafe(50)); print('REPATDESK_ENCRYPTION_KEYS=' + Fernet.generate_key().decode()); print('POSTGRES_PASSWORD=' + secrets.token_urlsafe(24))"
   ```

   Store a copy of the encryption key offline (for example printed and kept with other vital
   records). Without it, uploaded documents cannot be recovered.

3. Set `REPATDESK_ALLOWED_HOSTS`, `REPATDESK_CSRF_TRUSTED_ORIGINS` and `REPATDESK_TIME_ZONE` in
   `.env`. See [configuration.md](configuration.md) for everything else.

4. Start it and create the first coordinator:

   ```bash
   docker compose up -d
   docker compose exec web python manage.py add_user yourname --role coordinator --email you@example.org
   ```

5. Sign in, fill in **Settings** (tribe name, office, signatory) and **Watch terms**. The scheduler
   fetches the last `REPATDESK_FR_INITIAL_LOOKBACK_DAYS` days of notices on first start; you can also
   press **Check now** on the sync history page.

## Users and roles

| Role | Can |
| --- | --- |
| Coordinators | Everything, including settings, watch terms, access protocols, deadline rules, letter templates, deleting records and the audit log. Have access to the admin. |
| Staff | Read, record and edit cases, letters, meetings, decisions and documents; triage notices; run a sync. |
| Viewers | Read only. |

Add people with `manage.py add_user NAME --role coordinator|staff|viewer`, or in the admin under
**Users** (put them in one of the three groups). Grant access protocols under **Access protocols**.

## HTTPS

Put a reverse proxy in front of the `web` container. With [Caddy](https://caddyserver.com), which
gets certificates automatically:

```caddyfile
repatdesk.example.org {
    reverse_proxy 127.0.0.1:8000
}
```

Then set in `.env`:

```dotenv
REPATDESK_BEHIND_PROXY=true
REPATDESK_SECURE_COOKIES=true
REPATDESK_HSTS_SECONDS=31536000
REPATDESK_CSRF_TRUSTED_ORIGINS=https://repatdesk.example.org
```

Bind the app port to localhost only so it is reachable only through the proxy, for example
`REPATDESK_PORT=127.0.0.1:8000`.

## Backups

Back up three things, and test restoring them:

1. **The database**

   ```bash
   docker compose exec -T db pg_dump -U repatdesk -Fc repatdesk > repatdesk-$(date +%F).dump
   ```

2. **The documents volume** (already encrypted)

   ```bash
   docker run --rm -v repatdesk_documents:/data -v "$PWD":/backup alpine tar czf /backup/documents-$(date +%F).tgz -C /data .
   ```

   The volume name is prefixed with the compose project name, usually the directory name.

3. **`.env`**, above all `REPATDESK_ENCRYPTION_KEYS` and `REPATDESK_SECRET_KEY`. Keep this copy
   separate from the document backups.

### Restore

```bash
docker compose up -d db
docker compose exec -T db pg_restore -U repatdesk -d repatdesk --clean --if-exists < repatdesk-2026-12-01.dump
docker run --rm -v repatdesk_documents:/data -v "$PWD":/backup alpine sh -c "cd /data && tar xzf /backup/documents-2026-12-01.tgz"
docker compose up -d
```

## Upgrades

Pin a version in `.env` (`REPATDESK_IMAGE=ghcr.io/lobojoel2003/repatdesk:1.0.0`). To upgrade, read
the [changelog](../CHANGELOG.md), back up, change the version and run:

```bash
docker compose pull && docker compose up -d
```

Migrations run automatically when the `web` container starts. Patch releases (`1.0.x`) never need
manual steps; anything else that does is called out in the changelog.

## Rotating the encryption key

1. Generate a new key: `docker compose exec web python manage.py generate_encryption_key`.
2. Put it **first** in `REPATDESK_ENCRYPTION_KEYS`, keeping the old key after it, comma separated.
3. `docker compose up -d`, then `docker compose exec web python manage.py rotate_encryption_keys`.
4. Once that finishes, remove the old key from `.env` and restart.

## Health and logs

- `GET /healthz` returns the status, database reachability, version, build number and commit.
  Docker uses it as the container health check.
- `docker compose logs -f web scheduler` shows request and sync logs.
- The **Sync history** page shows every Federal Register sync and any error.
