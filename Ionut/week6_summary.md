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

## Open

- **W6-1:** Cristea creates the keystore, the `release` environment and its secrets, and the tag
  ruleset (steps in #130), and reviews #130. Then the dry run, and after the W6-2 checks
  Cristea pushes `v1.0` on the commit Ionut picks. A full local `assembleRelease` failed on
  Ionut's Windows PC in native CMake builds (`build.ninja still dirty`), before signing; the
  first full release build will be the CI dry run.
- **W6-2:** Ionut runs `--export --delete` on production with a fresh test e-mail. The threshold
  loop and the share card need Cristea's phone.
- **W6-3 pilot** and **W6-4 freeze:** wait for Ionut's dates. Season 4 (created in the admin panel)
  follows season 3, which ends 2026-12-07 00:00 UTC. Every player joins a team again in the new
  season.

## Documented, not built (Ionut decides later, 2026-12-06)

- Findings W6-a to W6-l in `Ionut/week5_review_findings.md` (backup SAS and soft delete, admin
  network, GDPR G1/G2, static landing stickers, admin OTP bucket, geofence trust, Celery on the
  migrator URL, `DELETE /me` and closed seasons, concurrency tests, migration `0011` index,
  Dependabot #120 to #123).
- Plan section 10, Week 6, Ionut items outside the scope: evaluation charts and tables, metrics
  queries for the report, report sections, the wall-screen data feed, battery runs (W5-9), demo
  rehearsal, tuning plausibility rules from fraud flags (unless a rule rejects honest climbs).

## Tester reports

None yet.
