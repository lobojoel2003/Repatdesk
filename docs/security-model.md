# Security model

Repatdesk holds information a tribe may consider sacred or confidential. Its design starts from
one rule: **that information stays on the tribe's own server, and only the people the tribe's
protocols allow can see it.**

## What leaves the server

| Data | Leaves? | Notes |
| --- | --- | --- |
| Requests to the Federal Register API | Yes | Only a search for public NAGPRA notices by date. No office data is sent. |
| Case notes, summaries, letters, meeting notes, decisions, documents | No | Stored in PostgreSQL and the encrypted documents volume. |
| Calendar feed | Only if a person subscribes | Case reference, date label, institution name, meeting title, time and place. Restricted records show only "restricted case date" or "restricted meeting". |
| Email digest | Only if enabled | Case reference, date, label and institution name. Restricted cases show by reference only. |
| Browser assets | No | No CDNs, fonts, analytics or trackers. The CSP allows only the server's own origin. |

## Access protocols

- A protocol is a named group, such as "Elders Council" or "Cultural Committee", managed by
  coordinators.
- Cases, letters, meetings, decisions and documents can carry any number of protocols.
- A record is visible only to people who hold **every** protocol on it. Letters, meetings, decisions,
  dates and documents also require the protocols of their case (and documents those of their letter
  or meeting).
- Protocols apply to everyone, administrators included, in the app, in the admin, in search, in the
  calendar feed and in the digest.
- Someone without access gets a "not found" page; Repatdesk does not reveal that a restricted record
  exists.
- When editing a record you can only apply protocols you hold yourself, so nobody can lock
  themselves or others out by accident.
- Viewing a restricted case, letter or meeting is written to the audit log.

## Roles

Django permissions back three roles (Coordinators, Staff, Viewers); see
[deployment.md](deployment.md#users-and-roles). Roles decide what a person may *do*; protocols decide
what they may *see*.

## Documents

- Encrypted with [Fernet](https://cryptography.io/en/latest/fernet/) (AES-128-CBC with an
  HMAC-SHA256 tag) from the `cryptography` library before they are written to disk.
- Stored under random 128-bit names with mode `0600`; the original filename is kept only in the
  database.
- Never served by the web server. Downloads go through a view that checks the user's role and
  protocols, decrypts in memory, sets `Content-Disposition: attachment` and `nosniff`, and writes an
  audit entry.
- Keys are rotated with `manage.py rotate_encryption_keys` (see [deployment.md](deployment.md)).
- The server refuses to start in production without valid keys.

## Web application hardening

- Strict Content Security Policy (`default-src 'self'`, no inline scripts or styles), `X-Frame-Options:
  DENY`, `Referrer-Policy: same-origin`, a restrictive `Permissions-Policy`, and `Cache-Control:
  no-store` on signed-in pages.
- CSRF protection on every form; `HttpOnly`, `SameSite=Lax`, and (behind HTTPS) `Secure` cookies;
  sessions end when the browser closes.
- Passwords need at least 12 characters and are checked against common passwords.
- Letter templates edited in the browser run in an isolated template engine with no loaders and an
  allow-list of tags (`if`, `for`, `with`, `firstof`, `comment`, `now`, `spaceless`), and only ever see
  plain strings.
- Redirect targets (`next`) are checked to stay on the same host.
- The container runs as an unprivileged user, the application code is read-only to it, and only
  `/data` is writable.

## Audit log

Every create, update and delete of office records, sign-ins, failed sign-ins, sign-outs, restricted
views, document downloads, letter exports and syncs are recorded with the user, time and client
address. Entries cannot be edited or deleted in the app or the admin.

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).
