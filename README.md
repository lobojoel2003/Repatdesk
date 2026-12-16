<p align="center">
  <img src="docs/images/banner.png" alt="Repatdesk: NAGPRA notices, consultations and deadlines for tribal offices, on the tribe's own server." width="100%">
</p>

<p align="center">
  <a href="https://github.com/lobojoel2003/Repatdesk/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/lobojoel2003/Repatdesk/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/lobojoel2003/Repatdesk/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://github.com/lobojoel2003/Repatdesk/actions/workflows/codeql.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/lobojoel2003/Repatdesk/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/lobojoel2003/Repatdesk?sort=semver&color=1d5c57"></a>
  <a href="https://github.com/lobojoel2003/Repatdesk/pkgs/container/repatdesk"><img alt="Container image" src="https://img.shields.io/badge/image-ghcr.io%2Flobojoel2003%2Frepatdesk-1d5c57?logo=docker&logoColor=white"></a>
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-b0602a"></a>
  <img alt="Python 3.12 | 3.13" src="https://img.shields.io/badge/python-3.12%20%7C%203.13-3776ab?logo=python&logoColor=white">
  <img alt="Django 5.2 LTS" src="https://img.shields.io/badge/django-5.2%20LTS-0c4b33?logo=django&logoColor=white">
</p>

**Repatdesk** is a self-hosted case desk for the tribal side of NAGPRA repatriation. Every day it
pulls new NAGPRA notices from the Federal Register, flags the ones that name the tribe or the areas
it claims, and turns each into a case with its dates already computed. Each museum or agency gets one
page with every letter, meeting, attendee and decision. Letter templates for consultation and
repatriation requests are built in. Sensitive cultural information never leaves the tribe's own
server, and access follows the tribe's own protocols.

<p align="center"><img src="docs/images/dashboard.png" alt="The Repatdesk overview: new notices to triage, open cases, overdue dates and the dates that need attention in the next three weeks." width="100%"></p>

---

## Contents

- [Why Repatdesk](#why-repatdesk)
- [What it does](#what-it-does)
- [How dates are computed](#how-dates-are-computed)
- [Quick start](#quick-start)
- [Try it with demo data](#try-it-with-demo-data)
- [Sovereignty, privacy and security](#sovereignty-privacy-and-security)
- [Architecture](#architecture)
- [Development](#development)
- [Versions, builds and releases](#versions-builds-and-releases)
- [Documentation](#documentation)
- [License](#license)

## Why Repatdesk

Under the Native American Graves Protection and Repatriation Act (NAGPRA), museums and federal
agencies must consult tribes and return ancestors and cultural items. Every step produces Federal
Register notices with waiting periods and deadlines, and a small tribal office may deal with dozens of
institutions at once. Staff track notices, letters, meetings and dates in email and spreadsheets, so
a deadline or a notice naming the tribe can be missed.

- At least 90,000 ancestral remains reported under NAGPRA have still not been returned, and when
  institutions faced the January 2025 inventory deadline under the revised rules they sent roughly
  1,000 new notices to Interior
  ([ProPublica](https://www.propublica.org/article/native-american-remains-returned-repatriation-nagpra)).
- The [National Park Service timelines](https://www.nps.gov/orgs/1335/upload/Notices-under-NAGPRA.pdf)
  stack dates on every case: a 21-day review of each notice, repatriation no earlier than 30 days
  after publication, and a 90-day limit to answer requests for objects.
- A 2025 paper argues the 2024 revisions' new duty-of-care consultation may be "another unfunded
  burden on Tribes"
  ([Krupa, SAA 2025](https://core.tdar.org/document/510408/duty-of-care-challenges-facing-tribal-historic-preservation-offices-following-the-2024-revisions-to-the-nagpra-implementing-regulations)).

Software exists for the museum side, such as the
[CollectionSpace NAGPRA extension](https://github.com/collectionspace/cspace-ui-plugin-ext-nagpra.js),
and ProPublica's [Repatriation Project database](https://projects.propublica.org/repatriation-nagpra-database)
shows what each institution holds. Repatdesk is for the other side of the table: a tribe's own
caseload, on a server the tribe controls.

## What it does

### Watches the Federal Register every day

A scheduler pulls new NAGPRA notices from the Federal Register's
[public API](https://www.federalregister.gov/developers/documentation/api/v1), downloads their full
text and matches them against the office's **watch terms**: the tribe's current and former names,
and the states, counties, rivers and sites it claims. Matching respects whole words, ignores case and
line breaks, and supports exclusion phrases (watch "Cheyenne" but ignore "Northern Cheyenne").

<table>
  <tr>
    <td width="50%"><img src="docs/images/notices.png" alt="The notice inbox, with notices flagged as naming the tribe or mentioning a claimed area."></td>
    <td width="50%"><img src="docs/images/notice-detail.png" alt="A notice with the passages that matched highlighted, its dates, and buttons to open a case, link it to a case or dismiss it."></td>
  </tr>
  <tr>
    <td><b>Inbox.</b> Notices that name the tribe are flagged apart from those that only mention a claimed area. Full-text search covers every notice.</td>
    <td><b>Why it was flagged.</b> The matched passages are quoted and highlighted. One click opens a case, links the notice to an existing case, or dismisses it with a reason.</td>
  </tr>
</table>

### Turns each notice into a case with its dates computed

Opening a case from a notice files it under the right institution and computes every date that
follows: when repatriation may occur (read from the notice's own DATES section when present), an
office target for sending a request or objection before then, and an internal review target. Sending
a repatriation or consultation request adds the dates that follow from it, such as the institution's
90-day response deadline for cultural items. Offices can set Repatdesk to open cases automatically
for notices that name the tribe.

<p align="center"><img src="docs/images/case.png" alt="A case page: computed dates with their basis and citation, the notices behind it, and a timeline of letters, meetings and decisions." width="100%"></p>

### One page per institution

Every museum, university and agency gets a single page with its cases, contacts, the people met in
consultation, and one timeline of every letter, meeting, attendee and decision.

<table>
  <tr>
    <td width="50%"><img src="docs/images/institution.png" alt="An institution page with cases, the timeline of letters, meetings and decisions, contacts and people met."></td>
    <td width="50%"><img src="docs/images/dates.png" alt="The dates page grouping open dates into overdue, the next 7 days, the next 30 days and later."></td>
  </tr>
  <tr>
    <td><b>Institution page.</b> Cases, contacts, people met and the full history in one place.</td>
    <td><b>Dates.</b> Every open date across cases, grouped by urgency. Milestones such as "repatriation may occur" pass without counting as overdue.</td>
  </tr>
</table>

### Drafts letters

Built-in templates cover requests to begin consultation, repatriation requests for ancestors and for
cultural items, requests for inventories and records, comments or objections on a notice, duty-of-care
consultation and meeting follow-ups. A letter is filled in from the case, its notice and the office's
letterhead, edited in the browser, saved to the case, and downloaded as a Word document. Coordinators
can adapt every template to the office's own voice.

<p align="center"><img src="docs/images/letter.png" alt="Drafting a repatriation request: the template is filled in from the case and notice and can be edited before saving." width="100%"></p>

### And also

- **Meetings** with attendees, agenda and notes; **decisions** with who decided and the outcome.
- **Encrypted documents** attached to cases, letters, meetings or institutions.
- **Calendar feed** (iCalendar) for Outlook, Google Calendar or Apple Calendar, carrying only what is
  needed to plan.
- **Optional email digest** of overdue and upcoming dates.
- **Global search** across notices, cases, institutions, letters, meetings and decisions.
- **Roles**: Coordinators, Staff and Viewers, plus an append-only **audit log**.

## How dates are computed

Dates come from editable rules, each anchored to an event on the case. The defaults are:

| Date | Anchor | Offset | Kind | Basis |
| --- | --- | --- | --- | --- |
| Review the notice and decide on a response | Notice published | +10 days | Office target | Office practice |
| Aim to send any request, comment or objection | Repatriation may occur | −7 days | Office target | Office practice |
| Repatriation may occur on or after this date | Stated in the notice, else publication +30 days | 0 | Regulatory milestone | Notice DATES section; 43 CFR 10.9 and 10.10 |
| Disposition may occur on or after this date | Stated in the notice, else publication +30 days | 0 | Regulatory milestone | Notice DATES section; 43 CFR 10.7 |
| National NAGPRA review of the submitted notice ends | Institution submitted its notice | +21 days | Regulatory milestone | National NAGPRA Program |
| Institution's written response to the request is due (cultural items) | Repatriation request sent | +90 days | Regulatory | 43 CFR 10.9; National NAGPRA Program |
| Follow up if the institution has not answered | Repatriation request sent | +30 days | Office target | Office practice |
| Follow up if consultation has not been scheduled | Consultation request sent | +30 days | Office target | Office practice |

Coordinators can change any offset, switch rules off or add new ones; every open case is recomputed
when a rule changes. Recomputing keeps dates already marked done. See [docs/deadlines.md](docs/deadlines.md).

> [!IMPORTANT]
> Repatdesk helps an office keep track of dates. It is not legal advice. Always read the notice itself
> and the regulations at 43 CFR part 10, and check important dates with the office's counsel.

## Quick start

Repatdesk runs with Docker on any Linux server, including a small office machine. You need Docker
with the Compose plugin.

```bash
mkdir repatdesk && cd repatdesk
curl -fsSLO https://github.com/lobojoel2003/Repatdesk/releases/latest/download/docker-compose.yml
curl -fsSL -o .env https://github.com/lobojoel2003/Repatdesk/releases/latest/download/env.example
```

Generate the secrets. This prints three lines; paste them into `.env`, and set
`REPATDESK_ALLOWED_HOSTS` and `REPATDESK_CSRF_TRUSTED_ORIGINS` to the address people will use:

```bash
docker run --rm --entrypoint python ghcr.io/lobojoel2003/repatdesk:latest -c "import secrets; from cryptography.fernet import Fernet; print('REPATDESK_SECRET_KEY=' + secrets.token_urlsafe(50)); print('REPATDESK_ENCRYPTION_KEYS=' + Fernet.generate_key().decode()); print('POSTGRES_PASSWORD=' + secrets.token_urlsafe(24))"
```

> [!WARNING]
> Keep a copy of `REPATDESK_ENCRYPTION_KEYS` somewhere safe and offline. Uploaded documents cannot be
> decrypted without it.

Start Repatdesk and create the first coordinator:

```bash
docker compose up -d
```

```bash
docker compose exec web python manage.py add_user yourname --role coordinator --email you@example.org
```

Open `http://your-server:8000`, sign in, add the tribe's name and letterhead under **Settings**, and
add names and places under **Watch terms**. The scheduler fetches the last year of notices on first
start and then checks once a day. For HTTPS, backups and upgrades see
[docs/deployment.md](docs/deployment.md).

## Try it with demo data

The demo uses an invented tribe, invented institutions and invented notices numbered `DEMO-…`, so it
can never be mistaken for real records.

```bash
docker compose exec web python manage.py seed_demo
```

Sign in as `coordinator`, `staff` or `viewer` with the password `repatdesk-demo-2026`. Delete these
accounts before real use.

## Sovereignty, privacy and security

Repatdesk is built so a tribe keeps control of its own information.

- **Self-hosted.** Each tribe runs its own server. The only outbound connection the app makes is to
  the Federal Register's public API, to download public notices.
- **Nothing loaded from third parties.** No CDNs, web fonts, analytics or trackers. A strict Content
  Security Policy allows only the server's own origin.
- **Access protocols.** Cases, letters, meetings, decisions and documents can carry the tribe's own
  protocols, such as "Elders Council" or "Cultural Committee". A record is visible only to people who
  hold every one of its protocols, administrators included; anyone else gets a "not found" page, and
  records inherit the protocols of their case.

  <img src="docs/images/protocols.png" alt="The access protocols page listing each protocol with its members." width="100%">

- **Encrypted documents.** Files are encrypted with Fernet (AES with an HMAC) before they reach disk,
  stored under random names, and served only through a signed-in, protocol-checked download. Keys
  can be rotated with `manage.py rotate_encryption_keys`.
- **Minimal calendar feed and digest.** What leaves the server for calendar apps or email is only
  case references, date labels, institution names and meeting times. Restricted cases appear only as
  "restricted case date".
- **Audit log.** Every change, sign-in, failed sign-in, restricted view, download and export is
  recorded and cannot be edited.

Read more in [docs/security-model.md](docs/security-model.md). To report a vulnerability, see
[SECURITY.md](SECURITY.md).

## Architecture

```mermaid
flowchart LR
    FR[(Federal Register<br>public API)] -->|daily, HTTPS| SCH
    subgraph Server["The tribe's server (Docker Compose)"]
        SCH[scheduler<br>run_scheduler] -->|match + open cases| DB
        WEB[web<br>Django + gunicorn] --> DB[(PostgreSQL<br>full-text search)]
        WEB --> DOCS[(Encrypted<br>documents)]
    end
    Staff((Office staff)) -->|HTTPS| WEB
    WEB -.->|iCalendar feed: references and dates only| CAL[Calendar apps]
```

| App | Responsibility |
| --- | --- |
| `repatdesk.notices` | Federal Register client, notice parsing, tribe and area matching, daily sync, inbox |
| `repatdesk.cases` | Institutions, contacts, cases, deadline rules and computed dates, letters, meetings, attendees, decisions, encrypted documents |
| `repatdesk.letters` | Letter templates, a sandboxed template engine, Word export |
| `repatdesk.feeds` | Private iCalendar feeds |
| `repatdesk.core` | Office profile, watch terms, access protocols, roles, audit log, dashboard, search, scheduler |

Stack: Python 3.13, Django 5.2 LTS, PostgreSQL 16 (with a generated, weighted `tsvector` column and a
GIN index for notice search), gunicorn, WhiteNoise, `cryptography`, `icalendar` and `python-docx`.

## Development

```bash
git clone https://github.com/lobojoel2003/Repatdesk.git && cd Repatdesk
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
docker run -d --name repatdesk-db -p 5432:5432 -e POSTGRES_USER=repatdesk -e POSTGRES_PASSWORD=repatdesk -e POSTGRES_DB=repatdesk postgres:16-alpine
```

```bash
export REPATDESK_DEBUG=1
python manage.py migrate && python manage.py seed_demo && python manage.py runserver
```

Run the checks that CI runs:

```bash
make check
```

That is `ruff check`, `ruff format --check`, the migration check and the test suite (148 tests,
about 90% coverage) against PostgreSQL. See [docs/development.md](docs/development.md) and
[CONTRIBUTING.md](CONTRIBUTING.md).

## Versions, builds and releases

- **Semantic versioning.** The version lives in `repatdesk/__init__.py`; releases are tagged
  `vMAJOR.MINOR.PATCH` and described in [CHANGELOG.md](CHANGELOG.md).
- **Build numbers.** Every image is stamped with its version, build number (the CI run number),
  commit and build date. They show in the sidebar, at `/healthz` and with `manage.py buildinfo`:

  ```console
  $ docker compose exec web python manage.py buildinfo
  Repatdesk 1.0.0 (build 12, 1a2b3c4)
  ```

- **Images.** Each release publishes `ghcr.io/lobojoel2003/repatdesk` for `linux/amd64` and
  `linux/arm64`, tagged `1.0.0`, `1.0`, `1`, `latest` and `build-N`, with SBOM and build provenance
  attestations. Pin an exact version in production.
- **CI/CD.** [`ci.yml`](.github/workflows/ci.yml) runs lint, tests on Python 3.12 and 3.13 against
  PostgreSQL, Django's deployment checks and a Docker smoke test on every push and pull request.
  [`release.yml`](.github/workflows/release.yml) runs on a version tag: it checks the tag against the
  package version and changelog, reruns CI, publishes the image and creates the GitHub Release with
  `docker-compose.yml`, `env.example`, a source archive and checksums.
  [`codeql.yml`](.github/workflows/codeql.yml) scans the code weekly, and Dependabot keeps
  dependencies current.

How to cut a release: [docs/releasing.md](docs/releasing.md).

## Documentation

| Guide | What it covers |
| --- | --- |
| [Deployment](docs/deployment.md) | Installing, HTTPS, backups, restores, upgrades, key rotation |
| [Configuration](docs/configuration.md) | Every environment variable |
| [Deadlines](docs/deadlines.md) | How dates are computed and how to change the rules |
| [Security model](docs/security-model.md) | Protocols, encryption, what leaves the server |
| [Development](docs/development.md) | Local setup, tests, project layout |
| [Releasing](docs/releasing.md) | Versioning, build numbers, publishing a release |

## License

Repatdesk is free software under the [GNU Affero General Public License v3.0](LICENSE). If you run a
modified version for others over a network, you must offer them its source.
