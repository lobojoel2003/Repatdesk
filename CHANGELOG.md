# Changelog

All notable changes to Repatdesk are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- Release workflow: release notes no longer include the changelog's link definitions, name the
  `env.example` asset correctly, and a release drafted on GitHub before its tag is pushed now gets
  its title set.

## [1.0.0] - 2026-12-16

First public release.

### Added

- **Federal Register watch.** Daily sync of NAGPRA notices from the Federal Register public API,
  with full text, retries and back-off, sync history and a manual "check now".
- **Matching.** Watch terms for tribe names, states, counties and places, with exclusion phrases.
  Notices are flagged as naming the tribe or mentioning a claimed area, with highlighted passages.
- **Notice inbox.** Triage notices: open a case, link to an existing case, dismiss with a reason or
  return to the inbox. Weighted PostgreSQL full-text search across every notice.
- **Cases with computed dates.** Editable deadline rules anchored to publication, the date
  repatriation or disposition may occur (parsed from the notice), the institution's submission to
  National NAGPRA, and repatriation or consultation requests. Milestones, office targets, custom
  dates, and optional automatic case opening for notices that name the tribe.
- **Institutions.** One page per institution with cases, contacts, people met, documents and a single
  timeline of letters, meetings and decisions.
- **Letters.** Seven built-in templates (consultation, repatriation of ancestors, repatriation of
  cultural items, information request, notice comment or objection, duty of care, meeting follow-up),
  a sandboxed template engine, editing before saving, and Word export on office letterhead.
- **Meetings and decisions** with attendees, agenda, notes and outcomes.
- **Encrypted documents** (Fernet) with key rotation and protocol-checked, audited downloads.
- **Access protocols** that restrict cases and their records to people holding every protocol,
  administrators included.
- **Roles** (Coordinators, Staff, Viewers), an append-only **audit log**, a private **iCalendar
  feed** and an optional **email digest**, both limited to references, labels and dates.
- **Self-hosting.** Docker image with build metadata, Compose file with PostgreSQL and a built-in
  scheduler, health check endpoint, and management commands (`add_user`, `seed_demo`,
  `sync_notices`, `generate_encryption_key`, `rotate_encryption_keys`, `recompute_deadlines`,
  `buildinfo` and more).
- **CI/CD.** Lint, tests on Python 3.12 and 3.13 against PostgreSQL, Django deployment checks and a
  Docker smoke test on every push; tag-driven releases that publish multi-architecture images with
  SBOM and provenance to GitHub Container Registry and create the GitHub Release; CodeQL and
  Dependabot.

[Unreleased]: https://github.com/lobojoel2003/Repatdesk/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/lobojoel2003/Repatdesk/releases/tag/v1.0.0
