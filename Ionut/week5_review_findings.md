# Week 5 review findings (W5-10)

Reviewed on 2026-12-06 against `main` at `5246982` (the deployed Week 5 release), plus the W5-8 load
test. Four reviews: claim and jobs, privacy and security, contract (contract-guardian), and
Cristea's PR #113 (remote check-in). Every finding has an outcome: fixed in PR #126, documented,
moved to Week 6 with an owner, or won't fix with the reason.

Fixed items reach production with the next deploy of PR #126 (Ionut, steps in
`Ionut/week5_summary.md`).

## Fixed in PR #126 (`fix/w5-review`)

| # | Severity | Source | Finding | Fix |
|---|---|---|---|---|
| 1 | HIGH | k6 (W5-8) | Under load an api replica stalled for minutes. `current_user` held a pooled connection while the endpoint waited for a threadpool thread; 40 threads waited for the 20 connections, `QueuePool ... timeout 30.00` and even `/healthz` timed out | `current_user` commits right after the lookup (`expire_on_commit=False` keeps the user), so a connection is held only by a running thread. Test `tests/test_deps.py`; k6 re-run in `docs/evaluation.md` |
| 2 | HIGH | claim/jobs | The event feed could skip an event for good: the `txid < xmin` filter hid id N while returning N+1 when an unrelated transaction with an xid between the two writers was open | Filter removed; `lock_feed` alone hands out ids in commit order. `game_event.txid` kept (expand-only). Three-transaction test added |
| 3 | HIGH | privacy/security | Remote point farming: a photo of a landing sticker plus a pick check-in scored 6 scans/hour all day | At most 12 credited landing scans per user per day (`SCANS_PER_DAY`), counted only after every check passes. Root cause (static stickers, no proof of presence) is a Week 6 item |
| 4 | MEDIUM | privacy/security, #113 | `POST /v1/checkins` had no rate limit and every renewal inserts a row | 30 per user per hour (`checkin:user`), 429 with `Retry-After`. Fails **open** when Valkey is down: check-in is the core flow, and the user row lock still serialises one user's calls |
| 5 | MEDIUM | contract | `min_ascent_m` / `max_ascent_m` (contract 0.11.0) could never be served: the config store accepted exactly 8 keys | Optional keys in the store and the panel form, bounds 2-120 m, min below max; contract bounds added |
| 6 | MEDIUM | claim/jobs | The partition `DROP` takes ACCESS EXCLUSIVE on `climb_segment` with no `lock_timeout`: a long reader would queue every upload behind it | `SET LOCAL lock_timeout = '5s'`; on timeout the worker logs and the next nightly run retries |
| 7 | LOW | privacy/security | Admin panel CSRF: SQLAdmin actions are GETs and `SameSite=Strict` does not stop sibling subdomains (api., grafana.) | `authenticate` refuses a `Sec-Fetch-Site` other than `same-origin`/`none` |
| 8 | LOW | privacy/security | The restore drill mounted every secret (JWT key, DB URLs) into a root container with internet | Mounts only `pgbackrest_azure_key` and `pgbackrest_cipher_pass` |
| 9 | LOW (GDPR G3) | privacy/security | Admin user search `?search=<e-mail>` reached Loki via the Caddy log and the uvicorn access log | Caddy `query { delete search }` on the admin site (checked with `caddy adapt`); admin uvicorn `--no-access-log` |
| 10 | LOW | claim/jobs | A closed season could be paused/resumed (event with a past `ends_at`) or have its dates edited in the panel | `set_paused` is a no-op on a closed season; the panel refuses to edit one |
| 11 | LOW | claim/jobs | Resolved flags were purged 30 days after creation, not after resolution | Purged by `resolved_at` |
| 12 | LOW | claim/jobs | One failing season stopped the whole close run | Per-season `try`, logged, retried next minute |
| 13 | LOW | contract | `/healthz` answered 405 to HEAD (UptimeRobot) | GET and HEAD |
| 14 | LOW | contract | `/checkins` lacked its 503 and 5 of 7 403 types; export descriptions named wrong fields (`device`, `reason`, missing `is_admin`); "never retry 4xx" contradicted the plan's 429 rule | Contract 0.11.1-draft (additive or wording only), `schema.ts` regenerated |
| 15 | LOW | contract, #113 | Plan section 6 had no results row; plan lines 186/510 still said QR stops remote reuse; `server/README.md` classifier note stale; `infra/secrets/README.md` table missed the Week 5 secrets and described the old `REQUIRED_SECRETS` | Docs updated in #126 |
| 16 | LOW | contract | `README.md:172` listed `accuracy_m` and the `/config` example as open | Fixed on `docs/w5-exit` |
| 17 | MEDIUM, ops | #113 | A rollback to the Week 4 image breaks the new app's pick check-in (422) | Runbook note on `docs/w5-exit`: during a rollback the app can check in only by QR |

## Moved to Week 6

| # | Severity | Finding | Owner | Why not now |
|---|---|---|---|---|
| W6-a | MEDIUM | pgBackRest holds the storage account's full access key and the `backup` network allows any egress; no blob soft delete | Ionut (Azure portal, VM) | Needs Azure work: container-scoped SAS (`repo1-azure-key-type=sas`), blob soft delete, an egress rule for the Storage service tag on 443 **Documented, Ionut decides later (2026-12-06).** |
| W6-b | MEDIUM | `admin` shares the `app` network with api, prometheus and alloy, so the Caddy IP allow-list covers only traffic through Caddy; `FORWARDED_ALLOW_IPS` trusts the whole subnet | Ionut | Matters only after another container is compromised; needs a separate network and a fixed Caddy IP, tested on the local stack **Documented, Ionut decides later (2026-12-06).** |
| W6-c | MEDIUM (GDPR G1) | Deleted users come back if a backup older than the deletion is restored; the hashed deletion log line lives 7 days in Loki | Ionut | Keep hashed deletion ids longer than backup retention and re-apply them after a restore; meanwhile the runbook restore section says to re-run deletions **Documented, Ionut decides later (2026-12-06).** |
| W6-d | MEDIUM (GDPR G2) | `checkin` and `landing_scan` rows are never purged | Ionut | Add a 12-month delete to the daily job after the partition drop (`climb_segment.checkin_id` references `checkin`); the privacy notice retention table gets a row **Documented, Ionut decides later (2026-12-06).** |
| W6-e | LOW | Landing stickers are static: no proof of presence with pick check-ins | Ionut, Cristea | Design decision (rotating stickers or QR-only landing scans); the daily cap limits the damage now **Documented, Ionut decides later (2026-12-06).** |
| W6-f | LOW | Panel sign-in uses the public `otp:email` bucket: 5 public OTP requests an hour lock an admin out, shown as "Invalid credentials" | Ionut | Separate bucket name and a visible 429 **Documented, Ionut decides later (2026-12-06).** |
| W6-g | LOW | Geofence check-in trusts the client and `accuracy_m` is optional | Ionut, Cristea | Removing the branch or making `accuracy_m` required is a breaking contract change; the app does not use geofence **Documented, Ionut decides later (2026-12-06).** |
| W6-h | LOW | All Celery jobs run on the migrator (DDL) URL | Ionut | Second engine on the app URL for close and the row deletes **Documented, Ionut decides later (2026-12-06).** |
| W6-i | LOW | `DELETE /me` keeps closed seasons' `team_building_score` rows while their source rows are deleted (breaks plan 7.7 rebuildability; nothing reads it today) | Ionut | Subtract for closed seasons too, skip only the owner recompute **Documented, Ionut decides later (2026-12-06).** |
| W6-j | LOW | Missing concurrency tests: close vs an in-flight upload or scan, pause vs upload, `DELETE /me` vs a teammate's upload | Ionut | Test-only work **Documented, Ionut decides later (2026-12-06).** |
| W6-k | LOW | `last_switch` has no btree `(user_id, lower(valid_during))`; `NOT VALID` + VALIDATE in one transaction gains nothing (0008, 0010); 0009 rewrote `game_event` once | Ionut | Needs a new migration `0011`; harmless at pilot volume. Rule for future migrations: `SET LOCAL lock_timeout`, VALIDATE in its own transaction. 0010 is applied in production and is never edited **Documented, Ionut decides later (2026-12-06).** |
| W6-l | - | Dependabot #120-#123 are under 14 days old (#123 also fails CI) | Ionut, Cristea | Mergeable from 2026-12-17/18; comments on each PR **Documented, Ionut decides later (2026-12-06).** |
| W6-m | LOW (GDPR) | `segment_label` rows (#134) are never purged: they outlive the 12-month `climb_segment` partitions until the account is deleted | Ionut | With W6-d: delete labels older than 12 months in the daily job, then change the privacy notice (#140 says "until you delete your account") **Found 2026-12-07; documented, Ionut decides later.** |

## Won't fix

| Finding | Reason |
|---|---|
| #113 finding 5: a building deleted between the pick check and the insert gives a 500 (IntegrityError) | Not reachable: `BuildingView` has `can_delete = False`; only SQL deletes a building |
| Export leaves out `otp_challenge` rows | Kept at most 1 day, not tied to the account; judgment call recorded here |

## Checked and clean (summary)

Lock order and deadlocks in the claim path, double counting at close, boundaries and time zones,
Celery idempotency, retention cut-offs, `/metrics` labels, no CORS, auth rate limits, login codes,
admin session re-check, panel without deletes, account deletion cascade and socket close, export
coverage, secrets on tmpfs with 0400 and per-service owners.
