# FloorWars server

FastAPI backend (plan sections 4.1, 6 and 7). Current state: `/healthz`, a stub `/metrics`,
settings, structured JSON logging, the database schema (Alembic `0001_baseline`, `0002_auth`) and
the `/v1/auth/*` sign-in endpoints (contract 0.4.0-draft).

## Code layout (for new features)

| Module | What it gives |
|---|---|
| `app/api/v1/__init__.py` | The `/v1` router. A feature adds `app/api/v1/<feature>.py` with its own `router` and lists it in `_FEATURE_ROUTERS`. |
| `app/api/deps.py` | `CurrentUser` (signed-in `User` from the Bearer access token, else 401 Problem), `DbSession` (sync SQLAlchemy session, no autocommit), `AppSettings`, `Tokens`, `Mail`, `Limiter`. |
| `app/api/problems.py` | RFC 9457 errors: raise `ProblemError(status, title, detail, type_=..., headers=..., **ext)` or `unauthorized`, `forbidden`, `not_found`, `conflict`, `too_many_requests`, `service_unavailable`; `problem_doc("...")` documents a problem response in OpenAPI (a `$ref` to the one shared `Problem` component). Validation errors are 422 problems with an `errors` list (no echoed input). |
| `app/auth/` | Sign-in: `tokens` (EdDSA JWTs), `otp`, `ratelimit` (Valkey token buckets), `repository` (all SQL), `service` (flows), `schemas`. |
| `app/constants.py` | `HOUR_S`, `DAY_S`, `OTP_MAX_ATTEMPTS` (no imports, safe for settings and models). |
| `app/mail.py` | `MailSender` with `acs`, `log` and `fake` backends. |
| `app/valkey.py` | Thin wrapper around `valkey-py` (pooled, 2 s timeouts, one retry on connection errors); every failure is `ValkeyError`, and the rate limiter fails closed on it. |

Handlers are plain `def` (FastAPI runs them in its thread pool) on the sync session; SQL lives in
small repository functions so a later move to async touches one layer.

Tests: `tests/conftest.py` has the shared fixtures `migrated` (test database at head), `clean`
(truncates every application table, flushes the test Valkey), `make_app(**settings_overrides)`
and `client` (started `TestClient`s). `tests/helpers.py` has `settings_for_tests`, `insert_user`,
`auth_headers(app, user_id)` (a valid access token), `new_email`, `sign_in` and `last_code`.
Modules can run in any order: `tests/test_migrations.py` always leaves the database at head.

## Run

From `server/`, with the project venv active (Python 3.13). `FLOORWARS_ENV` defaults to `prod`,
which needs the full configuration, so set `dev` locally:

```sh
export FLOORWARS_ENV=dev
uvicorn app.main:app --reload
curl -s localhost:8000/healthz   # {"status":"ok"}
```

## Test and lint

```sh
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

Dependencies are declared in `pyproject.toml` (`dev` dependency group for test and lint tools)
and pinned in `uv.lock`. After changing dependencies run `uv lock` and commit the lockfile;
CI and the image install with `--frozen` and fail if it is stale (`uv lock --check`).

## Docker and CI

Build and run the image from the repo root (plan 7.3):

```sh
docker build -t floorwars-api:local server
docker run --rm --read-only -p 8000:8000 floorwars-api:local
curl -s localhost:8000/healthz
```

The `Dockerfile` has two stages: a builder that installs the locked, non-dev dependencies
with uv (pinned version) into `/app/.venv`, and a `python:3.13-slim` runtime that runs as
uid 10001, writes nothing to disk (bytecode is precompiled, so `read_only: true` works), and has a
`HEALTHCHECK` on `/healthz`. `.dockerignore` keeps `.venv`, tests, caches and `.env*` out of the
build context. Secrets are never baked in; they are mounted at `/run/secrets` (plan 7.5).

`.github/workflows/server.yml` runs on pull requests and on pushes to `main` that touch
`server/`, `contracts/` or the workflow itself:

- `lint-test`: `uv sync --frozen`, OpenAPI validation of `contracts/openapi.yaml`,
  `ruff check`, `ruff format --check`, `mypy app` and `pytest -q`. `postgis/postgis:18-3.6` and
  `valkey/valkey:8` service containers are started and `FLOORWARS_TEST_DATABASE_URL` and
  `FLOORWARS_TEST_VALKEY_URL` are set, so database, migration and auth tests run in CI (they are
  skipped locally when the variables are unset).
- `image`: builds `linux/amd64` and `linux/arm64` with Buildx (GitHub Actions cache). Pull
  requests only build. Pushes to `main` publish `ghcr.io/<owner>/floorwars-api:<git sha>` and
  `:main` to GHCR using the workflow's `GITHUB_TOKEN`. Trivy scanning is added in Week 5.

`tests/test_migrations.py` is skipped unless `FLOORWARS_TEST_DATABASE_URL` points at a
PostgreSQL + PostGIS database. It migrates that database to head and back to base, so use a
throwaway one. `tests/auth` also needs `FLOORWARS_TEST_VALKEY_URL` (it truncates the auth tables
and flushes that Valkey database); the signature and token unit tests there run without either:

```sh
docker run -d --rm --name fw-db -e POSTGRES_PASSWORD=test -e POSTGRES_DB=floorwars \
  -p 55432:5432 postgis/postgis:18-3.6
docker run -d --rm --name fw-valkey -p 56379:6379 valkey/valkey:8
export FLOORWARS_TEST_DATABASE_URL=postgresql+psycopg://postgres:test@localhost:55432/floorwars
export FLOORWARS_TEST_VALKEY_URL=redis://localhost:56379/0
python -m pytest -q tests/test_migrations.py tests/auth
docker stop fw-db fw-valkey
```

## Database and migrations

Schema: `app/db/models.py` (SQLAlchemy 2.0, GeoAlchemy2), migrations in `migrations/versions/`.
The baseline `0001_baseline` creates `user`, `device`, `team`, `season`, `team_membership`,
`building` and `refresh_token`, and enables the `postgis` and `citext` extensions. `0002_auth`
adds `otp_challenge` (hashed sign-in codes, `attempts` CHECK 0..5, a unique partial index
`ix_otp_challenge_email` for one active challenge per e-mail, and `ix_otp_challenge_email_created_at`
for cleanup), the nullable `user.terms_accepted_at`, `user.age_confirmed_at` and
`refresh_token.rotated_at`, and gives `device` the composite primary key `(user_id, id)` (it was
never deployed, so this reshaping was done in place). `0003_checkin` (expand-only) enables
`btree_gist` and adds `checkin` (see [Check-in](#check-in)) and the functional GiST index
`ix_building_footprint_geog` on `building ((footprint::geography))`.

Retention: `app.auth.repository.purge_expired(db, now)` deletes challenges older than one day and
refresh-token families whose every token has expired (revoked tokens of live families stay for
reuse detection). **TODO (Week 5):** schedule it daily with Celery beat; nothing runs it yet. Review notes and schema decisions:
[`docs/er_review.md`](docs/er_review.md).

From `server/`, with `FLOORWARS_DATABASE_URL` set:

```sh
python -m alembic upgrade head        # apply all migrations
python -m alembic check               # fail if models and migrations differ (drift)
python -m alembic downgrade -1        # undo the last migration (base = empty schema)
python -m alembic revision --autogenerate -m "short message"   # then review by hand
```

Notes:

- `user` is a reserved word in PostgreSQL; quote it (`"user"`) in hand-written SQL.
- The migration connection pins `search_path=public`, because the `postgis/postgis` image adds
  the `tiger` and `topology` schemas to it and Alembic would otherwise report their tables.
- Downgrading drops tables only; the `postgis`, `citext` and `btree_gist` extensions stay. On the
  VM `btree_gist` is created by hand as `postgres` before `0003_checkin` runs (the migrator role
  cannot create extensions); the migration's `CREATE EXTENSION IF NOT EXISTS` is then a no-op.
- `app/db/session.py` builds the sync engine `create_app` uses (decision 2026-10-31: handlers are
  plain `def`; an async engine would need `greenlet`). Pool 10 + 10 overflow, `pool_pre_ping`,
  `hide_parameters`.

## Endpoints

| Path | Purpose |
|---|---|
| `GET /healthz` | Liveness probe, returns `{"status": "ok"}`. No auth, no database access. |
| `GET /metrics` | Prometheus text format. **Stub** (`floorwars_up 1`) until Week 5 (plan 7.8). |
| `POST /v1/auth/otp` | Sends a 6-digit code to an allow-listed e-mail (no `+` sub-addresses: 422). 202, no body. 403 wrong domain, 429 rate limit (`Retry-After`; IP bucket first, then e-mail), 503 mail or Valkey down (fails closed). |
| `POST /v1/auth/verify` | Code, device and (new accounts) `accept_terms` + `confirm_adult` for a token pair. 401 wrong/expired, 403 confirmations missing (challenge stays usable), 429 after 5 attempts or per-IP limit, 503 Valkey down. |
| `POST /v1/auth/refresh` | Rotates the refresh token. 401 unknown, expired or reused; reuse revokes the whole family. 429 per-IP limit, 503 Valkey down. |
| `POST /v1/auth/logout` | Body `{refresh_token}`. Revokes the token's whole family. 204 for any token (unknown or already revoked too), 422, 429 per-IP limit, 503 Valkey down. The access token lives until it expires (15 minutes by default); the client clears its own tokens whatever the answer, and may retry the revoke later. |
| `GET /v1/teams` | Public. All teams `{id, code, color_hex}` ordered by `code`. |
| `GET /v1/seasons/active` | Public. The running season `{id, starts_at, ends_at}`; 404 `no-active-season`. |
| `POST /v1/seasons/{id}/join` | Body `{team_id}`, 201 `{season_id, team_id}`. 404 `season-not-found`, 422 `team-not-found`, 409 `season-not-active` or `already-joined` (the primary key `(user_id, season_id)` decides, so concurrent joins give one 201). |
| `POST /v1/checkins` | Bearer. Check in by pick, entrance QR token or geofence. 201 `Checkin`, 401, 403 (see [Check-in](#check-in)), 422, 429 `Retry-After` after 30 check-ins per user per hour (`CHECKINS_PER_HOUR`; fails open when Valkey is down: check-in is the core flow), 503 no QR key. |

Week 4 paths (contract 0.9.0; all need a Bearer token, 401 without one):

| Path | Purpose |
|---|---|
| `GET /v1/seasons` | Every season, newest `starts_at` first (ties: id descending), same shape as `/seasons/active`. |
| `GET /v1/me/segments` | The caller's stored segments, newest `started_at` first. `limit` 1 to 100 (default 50), opaque `cursor` / `next_cursor` (keyset on `(started_at, id)` over the `(user_id, started_at DESC)` index; `null` on the last page; an upload between pages repeats or skips nothing). `status` is `verified` or `rejected`, `pending` is never returned (pending rows live only on the phone). `reason` is the reject reason, `null` otherwise. Rejected segments past the 200-per-hour cap are not stored, so History cannot show them. 422 bad `limit` or `cursor`. |
| `GET /v1/me/season-stats` | `season_id` query, default the active season. 404 `no-active-season` (none given, none active) or `season-not-found`; 422 bad id. `team_id` (null without a membership), `steps_verified`, `ascent_m` (verified segments only), `points` (segments plus landing scans), `rank` (competition rank: ties share a rank, so it can differ from the leaderboard row number; Valkey board with database fallback; null without points), `buildings_owned_by_team`, `landmarks` (Statue of Liberty 93 m, Big Ben 96 m, Eiffel Tower 330 m, Empire State Building 381 m to the roof, Burj Khalifa 828 m; `reached` when `ascent_m >= height_m`; scan points never add to steps or ascent). |
| `GET /v1/me/events` | Events with `id > since`, ascending, `limit` 1 to 100 (default 50), `last_event_id` (`since` when empty), `has_more`. Every event of every season the user has joined. 422 for `limit` 0 or 101, negative `since`, or `since` above 2^63-1. Events of seasons ended more than 30 days ago are deleted (W5-3). Every writer takes the feed advisory lock before its insert and holds it to commit, so ids become visible in id order and a poll never skips one. |
| `WS /v1/ws` | `Authorization: Bearer` or `?access_token=`, optional `?since=<event id>`. Auth is checked on the upgrade only: a missing, invalid or expired token, or a deleted user, gets HTTP 401 (Problem) on the upgrade, never 403 and never a close after accept; a malformed `since` gets 422 on the upgrade. A token that expires while the socket is open does not close it. The socket registers with the process hub, replays `events_after(since)` in pages of 100, then streams live events; live ids are deduped against the replayed set (a lower id committed after the replay still arrives). Delivery is at least once; the client dedupes by `event_id`; client messages are ignored. The user's joined seasons are read once at connect (the app restarts the socket after a join). One Valkey subscriber per process on `fw:events` fans out across replicas; the internal `season_id` is stripped, so the JSON is the contract's. Limits: at most 3 sockets per user per replica (a 4th closes the oldest with 1008), a queue of 256 events per socket (full: that socket closes with 1008), a send blocked more than 10 s drops that socket; the hub never waits on a socket. The server pings every 20 s (uvicorn default) and answers client pings. Only short thread-pool database sessions are used (connect, one per replay page); none is held while the socket is open. A publish that fails after the commit is missed by live sockets until they reconnect; the 15-minute poll catches it, no retry queue. Logging: the `access_token` value is replaced by `[redacted]` in every log record, and Caddy deletes the query parameter from its log. |
| `POST /v1/landing-scans` | Body `{qr_token, building_id, scanned_at?}`. 201 `LandingScan` `{id, building_id, points, flips}` (`points` = 20, `LANDING_SCAN_POINTS`, counted in `team_building_score` with 0 steps, the 7-day ownership window by `scanned_at`, the Valkey boards, the rebuild and the database fallback of `GET /leaderboards`). 403 problem types: `sticker-invalid`, `sticker-expired`, `sticker-wrong-building`, `no-checkin` (no check-in of the user at that building valid at the scan time), `season-inactive`, `no-team`. 422 body. 429 `Retry-After`: 6 attempts per user per hour (every attempt), 1 scored scan per user per building per 10 minutes and 12 scored scans per user per day (`SCANS_PER_DAY`, W5-10: stickers are static and a pick needs no presence; both counted only after token and check-in are valid). 503 when Valkey or the QR key is missing (fail closed). `scanned_at` missing, more than 10 minutes old or 5 minutes ahead: the server uses its own time. No idempotency key: a retry is a 429. Sticker token: `fwl1.<payload>.<signature>`, the entrance payload plus `"kind": "landing"`, same key `FLOORWARS_QR_HMAC_KEY`, at most 512 characters, validity at most 31 days; entrance and landing tokens are not interchangeable. Print with `python tools/qr/make_entrance_qr.py --landing ...`. Migration `0006_landing_scan` (expand-only; the downgrade drops all scans). |

Anti-cheat v2 (plan 3.4) only flags: a `fraud_flag` row with a rule name, at most one per segment and rule, written under the user lock for newly verified segments. The segment keeps `verified` and its points, no rejection reason is added, an admin reviews flags in Week 5. Constants are in `app/segments/rules.py`.

- `device_burst`: more than 60 batches per `device_id` in an hour (Valkey bucket `seg:device`; skipped when Valkey is down; in practice only shared devices reach it, as the per-user limit is also 60 per hour).
- `device_shared`: another user uploaded on the same `device_id` in the last 24 hours.
- `identical_segment`: same user, verified, within 7 days either side, same `steps`, `ascent_m` within 0.01 m, `duration_s` within 0.1 s; the later one is flagged.

Thresholds are guesses until pilot data exists.

Auth details (plan 7.9): codes are `sha256(salt || code)` with a 16-byte salt, compared in
constant time, attempts counted under a row lock before comparing; a new request supersedes the
previous unused code only once the mail backend accepted the new one (if sending fails, 503, and
the previous code keeps working). New accounts get a neutral display name `Player-xxxx`, never
derived from the e-mail. Access tokens are EdDSA JWTs (`kid` = first 16 hex of SHA-256 of the public
key, `aud` checked, 15 minutes). Refresh tokens are 256-bit random values stored as SHA-256, each
rotation renews the 30-day lifetime; a rotated token presented again within
`FLOORWARS_REFRESH_REUSE_GRACE_S` is a retry (401, family kept), later it revokes the family. Devices are keyed by `(user_id, id)`: the same device id
signed in by two users gives two rows, and sign-in never moves a device between users. Codes and
tokens are never logged; database errors are logged as class, SQLSTATE and constraint only
(PostgreSQL error details repeat row values), and the engine hides bound parameters.

Per-IP limits run before any database work on all four routes. The bucket is the client address
for IPv4 and its /64 network for IPv6. Client IP: `request.client.host`. Behind Caddy, uvicorn only
trusts `X-Forwarded-For` from `--forwarded-allow-ips` (default `127.0.0.1`), so the deployment must
set `FORWARDED_ALLOW_IPS` to Caddy's address, or every request counts against Caddy's IP.

## Check-in

`POST /v1/checkins` (plan 3.2) with `{"method": "qr", "qr_token": "fwq1...."}`,
`{"method": "pick", "building_id": ...}` or
`{"method": "geofence", "latitude": ..., "longitude": ..., "accuracy_m": ...}` (`accuracy_m`
optional). The answer is `201 {id, building_id, method, valid_from, valid_until,
switch_locked_until}`, a 24-hour range (`FLOORWARS_CHECKIN_TTL_S`). Code: `app/api/v1/checkins.py` (route and schemas),
`app/checkins/service.py` (flows), `geofence.py`, `repository.py`.

- QR: the token is verified with `app.qr_token.verify` against `FLOORWARS_QR_HMAC_KEY` at the
  server clock. Its building must exist.
- Pick: the user chooses a building of `GET /v1/buildings`; it must exist. No location.
  Migration `0010_checkin_pick` widens `ck_checkin_method` to `('qr', 'geofence', 'pick')`.
- Switch lock, every method: the switch time is the earliest `valid_from` of the user's check-ins
  in their latest building after their last check-in in any other building. A check-in to a
  different building within `FLOORWARS_BUILDING_SWITCH_COOLDOWN_S` of it is refused; the same
  building again is always allowed and renews the 24 hours. `switch_locked_until` is that switch
  time (now, for a switch or a first check-in) plus the cooldown.
- Geofence: a fix with `accuracy_m` above `FLOORWARS_GEOFENCE_MAX_ACCURACY_M` is refused; otherwise
  the nearest building whose footprint is within `FLOORWARS_GEOFENCE_RADIUS_M` metres
  (`ST_DWithin` on `footprint::geography`, served by `ix_building_footprint_geog`) is chosen.
- One transaction per check-in: `SELECT ... FROM "user" ... FOR UPDATE` serialises one user's
  check-ins, `clock_timestamp()` is read once after the lock, the active check-in (if any) ends at
  that instant and the new one is `[now, now + ttl)`. The exclusion constraint
  `excl_checkin_user_overlap` (`user_id WITH =, valid_during WITH &&`) guarantees one active
  check-in per user even without the lock.
- Privacy (plan 8): coordinates are used for the lookup only. They are never stored, logged or
  returned; neither is the QR token. Log records carry user id, building id and method.

Problem types (`urn:floorwars:problem:<slug>`):

| Status | Type | When |
|---|---|---|
| 403 | `qr-malformed` | Not a well-formed `fwq1` token (prefix, parts, base64url, JSON, claims, over 512 characters). |
| 403 | `qr-invalid` | Wrong key or bad signature (one type for both, no hint which). |
| 403 | `qr-expired` | Now is after the token's `exp`. |
| 403 | `qr-not-yet-valid` | Now is before the token's `nbf`. |
| 403 | `building-unknown` | Valid token, or a pick, for a building id that does not exist. |
| 403 | `building-locked` | A different building within the switch lock. The detail ends with the unlock time (ISO 8601, UTC). |
| 503 | `qr-unavailable` | `FLOORWARS_QR_HMAC_KEY` is not configured. |
| 403 | `location-inaccurate` | `accuracy_m` above `FLOORWARS_GEOFENCE_MAX_ACCURACY_M`. |
| 403 | `outside-geofence` | No building footprint within `FLOORWARS_GEOFENCE_RADIUS_M`. |

## Configuration

Settings are read from environment variables with the `FLOORWARS_` prefix (see `.env.example`).
When `/run/secrets` exists (deployed hosts, plan 7.5), a file named after the variable, lower-case
with the prefix, for example `/run/secrets/floorwars_database_url`, is read too (pydantic-settings
applies `env_prefix` to secret file names); secrets belong there, not in env files. Compose maps
the host files to these names, see `infra/secrets/README.md`.

| Variable | Default | Values / notes |
|---|---|---|
| `FLOORWARS_ENV` | `prod` | `dev`, `staging`, `prod`. Defaults to `prod` so a deployment that forgets it gets the strict startup checks; local runs and tests set `dev`. |
| `FLOORWARS_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `FLOORWARS_DATABASE_URL` | unset | PostgreSQL URL (`postgresql+psycopg://...`). Secret. Required by Alembic and the DB session. |
| `FLOORWARS_TEST_DATABASE_URL` | unset | Tests only: throwaway PostGIS database for the migration and auth tests. Not read by the app. |
| `FLOORWARS_VALKEY_URL` | unset | Valkey URL (`redis://[:password@]host:port/db`). Secret. Needed by `POST /v1/auth/otp` (rate limits). |
| `FLOORWARS_TEST_VALKEY_URL` | unset | Tests only: throwaway Valkey for `tests/auth` (flushed by the tests). Not read by the app. |
| `FLOORWARS_ALLOWED_EMAIL_DOMAINS` | `student.upt.ro` | Comma-separated e-mail domains that may sign in (case-insensitive, exact domain match). |
| `FLOORWARS_MAIL_BACKEND` | `log` | `acs` (Azure Communication Services, required in `prod`), `log` (dev: logs `otp mail sent to <address>`, never the code), `fake` (tests: in-memory outbox; refused in `staging`/`prod`). |
| `FLOORWARS_MAIL_FROM` | unset | Sender address of the ACS e-mail domain. Required with `acs`. |
| `FLOORWARS_ACS_ENDPOINT` | unset | `https://<resource>.communication.azure.com`. Required with `acs`. |
| `FLOORWARS_ACS_ACCESS_KEY` | unset | ACS access key (base64). Secret. Required with `acs`. |
| `FLOORWARS_JWT_SIGNING_KEY` | unset | Hex of a 32-byte Ed25519 seed (64 hex characters, one line, not a PEM). Secret. Required in `staging`/`prod`; in `dev` a random key per process is used. |
| `FLOORWARS_JWT_AUDIENCE` | `floorwars-api` | `aud` claim of access tokens; tokens with another audience are rejected. |
| `FLOORWARS_JWT_PREVIOUS_PUBLIC_KEYS` | empty | Key rotation: comma-separated raw Ed25519 public keys (64 hex each) of previous signing keys, still accepted for verification during the overlap. Not secret. Get one with `app.auth.tokens.public_key_hex(seed)`. |
| `FLOORWARS_ACCESS_TOKEN_TTL_S` | `900` | Access token lifetime (plan 7.9: 15 minutes). |
| `FLOORWARS_REFRESH_TOKEN_TTL_S` | `2592000` | Refresh token lifetime (30 days), renewed on every rotation. |
| `FLOORWARS_REFRESH_REUSE_GRACE_S` | `20` | A rotated refresh token presented again within this window is a retry: 401, family kept. Later it is reuse and revokes the family. |
| `FLOORWARS_OTP_TTL_S` | `600` | Sign-in code lifetime (plan 7.9: 10 minutes). |
| `FLOORWARS_OTP_MAX_ATTEMPTS` | `5` | Wrong codes allowed per challenge, 1 to 5 (the database CHECK caps it at 5). |
| `FLOORWARS_OTP_RATE_PER_EMAIL_PER_HOUR` | `5` | Token bucket size and hourly refill for code requests per e-mail. |
| `FLOORWARS_OTP_RATE_PER_IP_PER_HOUR` | `60` | Same, per client IP (IPv6 per /64). Students behind the campus NAT share one IP, so keep it generous. |
| `FLOORWARS_VERIFY_RATE_PER_IP_PER_HOUR` | `300` | Token bucket per client IP for `POST /v1/auth/verify`. |
| `FLOORWARS_REFRESH_RATE_PER_IP_PER_HOUR` | `1200` | Token bucket per client IP for `POST /v1/auth/refresh` and `POST /v1/auth/logout`, one bucket each (every signed-in phone refreshes about 4 times an hour). |
| `FLOORWARS_QR_HMAC_KEY` | unset | 32-byte HMAC key for entrance QR codes, hex. Secret. Without it QR check-ins answer 503 `qr-unavailable`. |
| `FLOORWARS_CHECKIN_TTL_S` | `86400` | Check-in validity (plan 3.2: 24 hours), 60 s to 1 day. |
| `FLOORWARS_BUILDING_SWITCH_COOLDOWN_S` | `86400` | Switching to another building is refused this long after the last switch (403 `building-locked`), 60 s to 1 day. |
| `FLOORWARS_GEOFENCE_RADIUS_M` | `30` | Geofence check-in: maximum distance in metres from a building footprint, 1 to 1000. |
| `FLOORWARS_GEOFENCE_MAX_ACCURACY_M` | `50` | Geofence check-in: largest accepted `accuracy_m` of the fix, 1 to 1000. |

All settings except `FLOORWARS_DATABASE_URL` are optional when `Settings` loads, because the
migration container receives only the database URL. Given values are format-checked (hex keys,
base64 ACS key, https endpoint). The API checks the rest at startup (`check_api_settings` in
`app/config.py`, called by `create_app`) and refuses to start when `FLOORWARS_ENV=prod` and the
mail backend is not `acs`, when `acs` lacks one of its three settings, when `staging`/`prod` lack
`FLOORWARS_JWT_SIGNING_KEY`, `FLOORWARS_DATABASE_URL` or `FLOORWARS_VALKEY_URL`, or when
`staging`/`prod` use the `fake` mail backend. Errors name the variable, never the value.
`app.main:app` is built lazily on first access, so importing `create_app` never runs the checks
against the process environment.

## Logging

Logs go to stdout as one JSON object per line (`timestamp`, `level`, `logger`, `message`, plus
any `extra` fields); uvicorn's access and error logs use the same format. Never log tokens,
passwords or connection strings.

## Admin panel and classifier config (Week 5, branch `feat/w5-admin`)

- Service `admin` in `infra/docker-compose.yml`: same image as `api`, command `uvicorn app.admin.main:app`, SQLAdmin at `/admin`, plus `/healthz`. Secrets: `database_url`, `valkey_url`, `acs_access_key` and the new `admin_session_key` (64 hex, env `FLOORWARS_ADMIN_SESSION_KEY`, signs the cookie). `FLOORWARS_ADMIN_SESSION_TTL_S` defaults to 1800.
- Admin identity is `user.is_admin` (migration `0008_w5_admin`), set only by SQL. Sign-in is the e-mail then the e-mailed code (same OTP rate limits); a code is sent only to admins and the page looks the same either way. A non-admin's code fails like a wrong one and stays usable in the app. Cookie `fw_admin_session`: Secure, HttpOnly, SameSite=Strict, 30 minutes idle. `is_admin` is re-read on every request. No admin claim in the API token.
- Views: Buildings (footprint as a GeoJSON Polygon, [lon,lat] WGS84; refused when not JSON, not a Polygon, with a `crs` member, open ring, under 4 positions, outside lon 20-30 / lat 43.5-48.5, or invalid per `ST_IsValid`), Seasons (UTC `[start,end)`, overlap refused, actions Pause and Resume), Teams (unique code, colour `#RRGGBB`), Team memberships (edit moves to another team), Fraud flags (unresolved first, filter by rule, resolve once with an optional note of at most 500 characters in `fraud_flag.resolution_note`), Users (read-only), Classifier config (new version prefilled from the active one, rows never edited, action Activate). Nothing can be deleted from the panel.
- Audit: one JSON line per write, logger `floorwars.admin.audit`, message `admin write`, fields `admin` (sha256 hash prefix of the e-mail), `table`, `row`, `action` (create, update, pause, resume, activate). Never field values; notes are not logged.
- Pause: `app/seasons/state.py` `set_paused` is the one writer of `season_state` events (a closed season is never paused or resumed, and the panel refuses to edit it) (payload `paused`, `ends_at`, published on `fw:events` with `season_id`). While paused: uploads rejected `season_inactive` (receipt only, so a resend after resume stays rejected), landing scans 403 `urn:floorwars:problem:season-inactive`, joins and check-ins work, ownership freezes. `GET /seasons` and `/seasons/active` always carry `paused`.
- `GET /v1/config` (`getClassifierConfig`): the active `classifier_config` row `{version, thresholds}` with 8 named thresholds, 401 without a token, `Cache-Control: max-age=300`. Table `classifier_config`: `version` unique, `thresholds` JSONB, `active` (partial unique index, at most one active), `created_at`, `created_by_hash`. Seeded `rules-1` from plan 3.3 (the contract examples match it). Optional `min_ascent_m` and `max_ascent_m` (contract 0.11.0), 2-120 m, min below max; left out when the form field is empty. Admin sanity bounds: speeds 0.01-5 m/s, steps/m 0.1-20, windows 1-600 s, each min below its max. The server's own plausibility checks do not read this table.
- Migration `0008_w5_admin` is expand-only: `user.is_admin`, `season.paused`, `fraud_flag.resolution_note` (CHECK at most 500 characters), `classifier_config`. Its downgrade drops all of them (threshold versions, admin flags and notes are lost; a paused season runs again).

## Security pass (Week 5, branch `feat/w5-ops-security`)

- Caddy rate limit: 120 requests per minute per IP per path (three zones) on `/v1/auth/otp`, `/v1/auth/verify` and `/v1/auth/refresh`; 429 with `Retry-After`. The faculty NAT counts as one client.
- No CORS middleware: a test asserts no `Access-Control-*` header (plan 7.11).
- Every request input is bounded; `tests/test_security.py` walks the OpenAPI to check it. Segment numbers are unbounded on purpose (the server rules reject them per item); the `/me/segments` cursor is at most 256 characters.
- CI: the API image runs `apt-get upgrade` and drops pip in the runtime stage (Trivy findings; the Trivy run is green on that branch); the Trivy gate fails on HIGH or CRITICAL findings that have a fix; `.trivyignore` holds the rest, each with a reason and a date. Dependabot runs weekly for uv, npm, github-actions and docker.
- Migration `0006_landing_scan`: downgrading drops `landing_scan` but leaves the scan effects (points in `team_building_score`, `building_claim` owners, `game_event` rows); restore from backup if a downgrade is ever needed.

## Monitoring (Week 5, branch `feat/w5-monitoring`)

- Metrics (`/metrics`, internal only: 404 through Caddy; each of the 2 replicas is scraped separately): `floorwars_http_requests_total{route,method,status}` and `floorwars_http_request_duration_seconds{route,method}` (`route` is the route template, or `unmatched`), `floorwars_segments_accepted_total`, `floorwars_segments_rejected_total{reason}`, `floorwars_detection_latency_seconds`, `floorwars_fraud_flags_total{rule}`, `floorwars_websocket_connections`, and `floorwars_active_users` (distinct users with an upload receipt in the last 15 minutes, read from the database at scrape time; use the max across replicas).
- Counters are counted before commit, so a rolled-back batch is counted too, and they reset when a replica restarts.
- Stack: Prometheus, Alertmanager, Grafana, node-exporter, cAdvisor, postgres-exporter, Loki and Alloy, 7-day retention. Memory limits sum to about 1.6 GiB; measured use was about 0.8 GiB under light load.
- Grafana sits behind the Caddy Grafana block (team IPs plus basic auth). Caddy strips `Authorization` before proxying, and the block does not import `security_headers`, because the CSP blanks Grafana.
- Alerts: error rate above 2% for 5 minutes, p95 above 500 ms, disk above 80%, backup older than 26 h (also fires when the metric is missing, so expect Discord noise until the first backup), certificate expiring within 14 days. Alertmanager sends to Discord through `webhook_url_file`.

## Season close, Celery jobs and retention (Week 5, branch `feat/w5-jobs`)

- `GET /v1/seasons/{id}/results`: JWT required; 200 `SeasonResults` read from `season_result` only; 404 for an unknown or not-closed season; 401; 422 for an id below 1 or above 2^31-1. `teams` lists every team; points come from verified segments plus landing scans, `buildings_owned` from `building_claim` at close. `rank` is the competition rank by points, ties going to more buildings, then team code. `buildings` lists every building with `owner_team_id` or null.
- `close_season` locks the season `FOR UPDATE`, then the `building_claim` rows in `building_id` order. It is idempotent, writes no `season_state` event and runs at `ends_at`.
- Worker: `celery -A app.jobs.worker worker -B --concurrency 1`. Broker and result backend are `valkey_url` with the DB index `FLOORWARS_CELERY_VALKEY_DB` (default 1). JSON logs with counts only. Memory limit 384m (137 MiB measured), data network only, read-only with a `/tmp` tmpfs. It uses the `migration_database_url` secret (DDL for partitions), starts after the migrations, and needs no new secret.
- Schedule (UTC): `close-seasons` every 60 s, `ensure-partitions` daily at 03:00 (the CLI stays for deploys), `retention` daily at 03:30.
- Retention: drops `climb_segment_YYYYMM` partitions once their month ended at least 12 months ago; runs `purge_rejected`; deletes `game_event` rows of seasons that ended more than 30 days ago (exactly 30 days is kept).
- Migration `0009_w5_jobs` is expand-only; adding `txid` rewrites `game_event` once. Its downgrade drops `season_result`, `season.closed_at` and `game_event.txid`.
- Feed: `/me/events` and the WS replay hold back events whose transaction is newer than the oldest running one; they arrive later.

## Data export and account deletion (Week 5, branch `feat/w5-gdpr`)

- `GET /v1/me/export` (`exportMyData`): 3 per user per hour (Valkey bucket `me:export`), 429 with `Retry-After`, 503 when the limiter is unavailable (fails closed), 401 without a token. Sections: `exported_at`, `user`, `devices`, `memberships`, `checkins`, `segments`, `landing_scans`, `fraud_flags`, `sessions`, `receipts`. Each row has its stored columns except `user_id`; timestamps are UTC ISO 8601; a check-in's range is split into `valid_from` and `valid_to`. `sessions` are `refresh_token` rows without `token_hash`; `receipts` are `segment_receipt` rows. `user` includes `is_admin`; `fraud_flags` include `resolution_note` once `0008_w5_admin` is merged. Never exported: token hashes, `otp_challenge`, other users' data.
- `DELETE /v1/me` (`deleteMe`), one transaction: lock the user row (503 with `Retry-After` if not taken in time, 401 if already gone); subtract the user's points and steps from `team_building_score`; delete the user (ON DELETE CASCADE removes `device`, `team_membership`, `refresh_token`, `checkin`, `climb_segment` in every partition, `segment_receipt`, `fraud_flag`, `landing_scan`); delete the user's `otp_challenge` rows by e-mail (no foreign key); recompute the owner of each affected building (a flip only when another team has points in the 7-day window, written as a `game_event` and published like a claim). In a paused season the subtraction and owner recompute still happen at once (the one exception to the pause freeze). Closed seasons keep their scores and owners, but the user still leaves that season's boards (they rebuild from the database) (applies once `feat/w5-jobs` is merged into that branch).
- After the commit, best effort (the 204 does not depend on it): flips are published; the user leaves `fw:lb:s{season}:users` and the season's built marker is dropped, so team and building boards rebuild from the database on the next read. If Valkey is down then, the user can stay on the boards up to 1 h (`BUILT_TTL_S`). Open sockets close with 1008 through one `PUBLISH` on `fw:close-user`. REST access tokens answer 401 at once.
- Log: one line `account deleted` with `user` (first 32 hex characters of sha256 of the id), `rows` per table and `flips`; never the e-mail or the raw id.

## Feed order and closed seasons (Week 5, branch `feat/w5-jobs`)

- Every `game_event` writer takes the feed lock (`app.events.feed.lock_feed`, a transaction advisory lock on `FEED_LOCK_KEY`) right before its first event insert and takes no other lock after it. The writers are `recompute_owner` in the claim path (uploads and landing scans) and `set_paused`. The lock is held until commit, so event ids are assigned in commit order and a client polling `/me/events` with `since=N` never misses a lower id that commits later.
- An upload that recomputes several buildings first locks all their `building_claim` rows in ascending order (`claim.lock_claims`), so a flip never waits for a claim row while holding the feed lock. Lock order everywhere: user, season, `building_claim`, feed lock.
- The 2026-11-20 `xid8` filter was removed in W5-10 (2026-12-06): it could skip an event for good when an unrelated transaction with an xid between two writers' xids was open. The feed lock alone orders ids by commit; `game_event.txid` stays (expand-only). Cost: flips and pauses commit one at a time from the event insert to the commit (milliseconds); uploads without a flip never take the lock.
- Closed seasons: close runs once `ends_at` has passed (the worker checks every minute). A late upload whose `started_at` falls in a closed season is rejected `season_inactive` (receipt only, no fraud flag); a landing scan into it answers 403 `season-inactive`. It is the same check as the pause (`seasons.state.blocked_seasons` returns paused or closed seasons). A climb from the last days of a season that is uploaded after the season ends does not count.
- Migration chain on the Week 5 branches: `0006_landing_scan`, `0008_w5_admin`, `0009_w5_jobs`; Cristea's `0007` is not merged yet and the lead re-chains at merge.
