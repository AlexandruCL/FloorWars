# Week 6 summary (draft, in progress)

Scope, decided by Ionut 2026-12-06: only what makes the app work. The checklist is in
`Ionut/prompt_week6.md`; decisions are in the README (dated rows).

## Done

- **W6-0 preflight (2026-12-06):** `main` at `8103448`. Baseline: ruff and mypy clean, pytest
  884 passed and 1 failed (`test_owner_query_uses_the_partial_index`, an EXPLAIN plan check that
  fails only locally; CI on `main` is green with the same image), `alembic check` clean,
  tools 19 passed, app contract tests 3 passed. Production healthz 200, `current` `e479374`.
- **W6-2 tool:** `tools/e2e/e2e_check.py --export --delete` (#129, merged).
- **W6-1 code:** `.github/workflows/release.yml` and the env-driven release signing in
  `app/android/app/build.gradle` (#130). Reviewed by `privacy-security-reviewer`: 1 high, 2 medium
  and 1 low finding, all fixed (secrets in the `release` environment, a `v*` tag ruleset, the
  signature checked against the release key, all four secrets required). The verify step was run
  locally on real APKs (release-key signed: pass; debug-signed: fail).

- **W6-1 setup (Cristea, 2026-12-07):** keystore, the `release` environment (branch `main`, tags
  `v*`), its four secrets and the `release tags` ruleset. #130 merged. Dry run 47825261124 on
  `d30b98c` passed: first full release build, signed by `CN=FloorWars, O=FloorWars, C=RO`.
- **Production (2026-12-07):** Cristea deployed `f060ba2` (#134, migration `0011_segment_label`).
  healthz 200; season 4 active until 2026-12-21 00:00 UTC. The `server/` code on `main` is the same.
- **#139 and #140 merged (2026-12-07).** Dry runs on `49c6e52` (47891887987) and on `c6d4620`
  (47895150271, the candidate for `v1.0`) passed with the same release certificate, SHA-256
  `c945d6e0dc35c61368f386abbe299e8d03042e26d607d3957164022cda68a186`.
- **W6-2 export and delete on production (2026-12-07):** `--export --delete` on a test user, all
  steps OK (export 200, delete 204, old token 401). A `+` address was refused first (422, by design).
- **`v1.0` published (2026-12-07 20:25 UTC)** on `c6d4620`: https://github.com/AlexandruCL/FloorWars/releases/tag/v1.0.
  The downloaded APK has the release certificate, version 1.0, no location permission.
- **`v1.0` on a real phone (Ionut, 2026-12-07, Galaxy S20+ SM-G985F/DS, Android 13):** sign-in, team,
  Ranks, check-in, and a test climb that showed up in the app.
- **Threshold loop (2026-12-07):** `rules-2` activated, the phone's `GET /v1/config` 200 in the log
  afterwards, `rules-1` active again. The log proves the fetch, not that the phone applied it.
- **W6-4 freeze (2026-12-07 evening):** production on `c6d4620`, the `v1.0` commit (`last_good`
  `f060ba2`). Fresh differential backup, restore drill 60 s, rollback rehearsal
  22/21/18 s. No deploy until after the demo without Ionut's go.

## Open

- **Phones, on the `v1.0` APK (Cristea):** share cards and the rest of the list in
  `cristea/week_6/finish_week_6.md` sections 4 and 5.
- **W6-3 pilot:** no outside testers before the demo on 2026-12-10 (Cristea, 2026-12-07).
- **Asked by Cristea, waiting on Ionut:** after-merge review of #112, #113, #114 and #116; the stale
  comment in `0008_w5_admin.py`; whether a paused season should hold uploads instead of rejecting
  them.

## Documented, not built (Ionut decides later, 2026-12-06)

- Findings W6-a to W6-m in `Ionut/week5_review_findings.md` (backup SAS and soft delete, admin
  network, GDPR G1/G2, static landing stickers, admin OTP bucket, geofence trust, Celery on the
  migrator URL, `DELETE /me` and closed seasons, concurrency tests, migration `0011` index,
  Dependabot #120 to #123).
- Plan section 10, Week 6, Ionut items outside the scope: evaluation charts and tables, metrics
  queries for the report, report sections, the wall-screen data feed, battery runs (W5-9), demo
  rehearsal, tuning plausibility rules from fraud flags (unless a rule rejects honest climbs).

## Tester reports

None yet.
