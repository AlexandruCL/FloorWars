# Prompt: Ionut's Week 6 implementation (FloorWars, server and ops side)

**Status (2026-12-06): draft. Facts checked against `main` at `8103448`. Scope decided by Ionut on 2026-12-06: only what is needed for the app to work. Launch questions answered 2026-12-06 (section 4, Decisions). Implementation started 2026-12-06: W6-0 done, #129 merged, W6-1 code in #130, W6-5 docs draft in #131; the rest blocked (see section 4).**

You are coordinating Ionut's part of Week 6 in `C:\Users\Ionut\Desktop\sem1_an4\msa\FloorWars`. Work on feature branches from `main`. Follow the checklist in section 3 in order. Tick each box only after its verification command has run and passed.

Goal (Ionut, 2026-12-06): *the app works for real users.* Testers install a signed APK from GitHub Releases, sign in, check in, climb, and see scores and flips, against a production server that stays up.

Exit (this prompt): *a signed APK tagged `v1.0` on GitHub Releases; the Week 5 app checks done on production with Cristea; production frozen with a verified backup and a rehearsed rollback.*

No dates are fixed. Ionut decides when the pilot, the freeze and the demo happen (2026-12-06). Items that wait for a date say so; do not invent one.

## 0. Ground rules

- **Ionut takes every decision. You may not guess.** If this prompt, the plan, the contract, a recorded answer from Ionut or the existing code does not settle a choice, stop that item and ask Ionut with `Skill("grilling")`. Your recommendation goes with the question, and nothing uses it until Ionut answers. Look up facts yourself. Carry on with items that do not depend on the answer.
- **Scope is small on purpose.** Build only what section 3 lists. The review findings moved to Week 6 (W6-a to W6-l) and the plan's other Week 6 items (section 1, "Not this week") are documented, not built. Ionut decides later whether to pick any of them up. If a tester hits a bug, fixing it is in scope (W6-3); hardening is not.
- **This prompt follows `IMPLEMENTATION_PLAN.md` and `contracts/openapi.yaml`.** If you find a difference between them, stop that item and ask Ionut. An answer that changes the plan goes into the plan in the same PR (docs rule, plan 9.3).
- **Read only the docs in section 2.** Do not read Cristea's app code beyond the lines section 2 names. If you need something outside the list, say which file and why before opening it.
- Load `token-saver` first, then `backend-conventions`. Targeted search before reading; files over 300 lines in ranges only; never print full logs or test output (`-q`, `tail`, `grep`).
- **No contract change this week.** Nothing in section 3 needs one. A bug fix that would change the contract is a question for Ionut.
- **Do not break the app.** Every field name, status code and enum value the app reads is fixed by the contract.
- **No new dependency, container image, CI action or external service without Ionut's approval.** The release workflow uses only actions already pinned in `.github/workflows/app.yml` and the `gh` CLI that GitHub runners ship with. Those actions are pinned by version tag (`actions/checkout@v7`, `actions/setup-java@v6`, `actions/setup-node@v7`), not by commit SHA; `release.yml` uses the same pins.
- **Secrets:** the release keystore and its passwords never enter the repo, a log line, a PR, or this session's output. Cristea creates them, stores them as GitHub encrypted secrets and keeps an offline copy (decided 2026-12-06). A lost keystore means no app update can ever install over `v1.0`.
- Branch per task, push it, one PR per branch into `main`; no direct push to `main`; merge commits, not squash; no Co-Authored-By or any other trailer. Ionut or Cristea merge.
- **VM, Azure, DNS and Discord actions are Ionut's only; the keystore and its GitHub secrets are Cristea's.** This session writes the steps; they run them.
- Before you claim any item done, run its verification command and paste the summary line into your report. No claim without output. If a root cause is unclear for a failing test, find it first, then fix.

## 1. Current state (checked 2026-12-06, `main` at `8103448`)

- **Production:** release `e479374` since 2026-12-06 16:43 (`last_good` `5246982`), contract 0.11.1-draft, migrations up to `0010_checkin_pick`. healthz GET and HEAD 200, restore drill 58 s, rollback rehearsal 29/23/23 s (Week 5). Admin panel, Grafana, Alertmanager to Discord, UptimeRobot, pgBackRest to Azure Blob all live. Ops log: `docs/runbook.md` section 16.
- **Deploy gotchas (Week 5):** `deploy.sh` needs the full 40-hex SHA, and the API image exists only after the server workflow on `main` has finished; deploying earlier fails with `not found` and re-pins itself.
- **App release build:** `app/android/app/build.gradle` signs `release` with `signingConfigs.debug` (lines 89 to 109); `applicationId "com.floorwars"`, `versionCode 1`, `versionName "1.0"`. `DEV_SKIP_SIGN_IN = false` (`app/src/config/devFlags.ts`), `API_BASE_URL` is production (`app/src/api/client.ts`). No release workflow exists: `.github/workflows/` has `app.yml` (lint, tests, trace replay; no APK build) and `server.yml`. No GitHub Release and no tag exist. The app fetches `GET /v1/config` at start and in the 15-minute job (`app/src/sync/syncWorker.ts`, `refreshClassifierConfig`) and shows nothing about the version it applied.
- **Week 5 exit checks moved to Week 6** (`Ionut/week5_summary.md`, `Ionut/week5_vm_steps.md` section D.5):
  - a share card exported from a real session (Cristea's phone, production server);
  - Cristea's app picks up a threshold version that Ionut activates in the admin panel, through `GET /v1/config`, without a new build (plan 9.3, Weeks 5 and 6);
  - `GET /v1/me/export` and `DELETE /v1/me` on a **test user** against production. `Ionut/week5_summary.md` names `w5_check.py --delete`, but no such script exists in the repo; `tools/e2e/e2e_check.py` has no export or delete flag (it has `--upload`; its test is `tools/e2e/test_e2e_upload.py`).
- **Open PRs:** Dependabot #120 to #123, under 14 days old, mergeable from 2026-12-17/18; #123 fails CI (W6-l, documented only).
- **Agent files:** six `w5-*` files in `.claude/agents/` (`w5-admin`, `w5-docs`, `w5-gdpr`, `w5-jobs`, `w5-ops-monitor`, `w5-ops-sec`). Week 6 runs as one session with no `w6-*` agents (decided 2026-12-06).
- **Plaintext secrets on Ionut's PC:** `C:\Users\Ionut\fw-secrets` deleted by Ionut (2026-12-06).
- **Documented, not built this week** (Ionut decides later, 2026-12-06):
  - The "Moved to Week 6" findings W6-a to W6-l in `Ionut/week5_review_findings.md` (backup SAS and soft delete, admin network, GDPR G1/G2, static landing stickers, admin OTP bucket, geofence trust, Celery on the migrator URL, `DELETE /me` and closed seasons, concurrency tests, migration `0011` index, Dependabot).
  - Plan section 10, Week 6, Ionut items outside the scope: evaluation charts and tables, metrics queries for the report, report sections, the wall-screen data feed, battery runs (W5-9), demo rehearsal, tuning plausibility rules from fraud flags (unless a rule rejects honest climbs, which is a W6-3 bug).

## 2. Documents to read (and only these)

| Doc | Which part | Needed for |
|---|---|---|
| `IMPLEMENTATION_PLAN.md` | Section 10, "Week 6"; 7.6 (mobile builds, rollback); 9.3 (Weeks 5 and 6 row) | All |
| `Ionut/week5_summary.md`, `Ionut/week5_review_findings.md` ("Moved to Week 6") | Whole files | W6-0, W6-4 |
| `Ionut/week5_vm_steps.md` | Sections C.3 and D | W6-2, W6-4 |
| `docs/runbook.md` | Sections 14 to 17 (deploy, backups, rollback, ops log) | W6-2 to W6-4 |
| `infra/deploy.sh`, `infra/backup/README.md` | Whole files | W6-4 |
| `.github/workflows/app.yml` | Whole file (pinned action SHAs, Java and Node versions) | W6-1 |
| `app/android/app/build.gradle` | Lines 80 to 115 (`defaultConfig`, `signingConfigs`, `buildTypes`) | W6-1 |
| `tools/e2e/e2e_check.py`, `tools/e2e/test_e2e_upload.py`, `tools/e2e/README.md` | Argument parser, `call`, `main`, the upload test as the pattern | W6-2 |
| `contracts/openapi.yaml` | `/me/export`, `/me` (delete), `/config` | W6-2 |
| Server code | Only the lines a W6-3 bug report points at | W6-3 |

## 3. Checklist

### Plan coverage

| Plan line (section 10, Week 6, Ionut; 7.6; 9.3) | Item |
|---|---|
| Signed release APK workflow: keystore as an encrypted secret, build, attach to GitHub Releases, tag `v1.0` | W6-1 |
| 9.3 Weeks 5 and 6: new thresholds live through `GET /v1/config` without a deploy; Week 5 exit leftovers (share card, export and delete on a test user) | W6-2 |
| Pilot operations: watch Grafana and Alertmanager, fix server issues | W6-3 |
| Freeze production, verify backups, rehearse `deploy.sh rollback` | W6-4 |
| Everything else in Week 6 | Documented only (section 1), W6-5 |

Dependencies: W6-0 first. W6-1 and W6-2 in either order. W6-3 runs whenever testers use the app (Ionut decides when). W6-4 when Ionut declares the freeze. W6-5 last.

### Verify commands

Server, through the repo venv (`PY` is `C:/Users/Ionut/Desktop/sem1_an4/msa/FloorWars/.venv/Scripts/python.exe`), from `server/`, with a local Postgres and Valkey up (only for W6-3 fixes):

```
$PY -m ruff check . && $PY -m ruff format --check .
$PY -m mypy app
$PY -m pytest -q
$PY -m alembic upgrade head && $PY -m alembic check && $PY -m pytest -q ../tools/qr ../tools/seed
```

No local `uv`; CI is the final lint and test gate. Before pushing Python, check line length (100) and blank lines by hand (Week 5 lesson).

App: `cd app && npx jest __tests__/apiContract`. Workflows: `gh workflow view` and the run's summary line.

### W6-0 Preflight (first)

- [x] `git status`, `git branch --show-current`; `main` level with `origin/main`. List local changes; do not touch them.
- [x] Baseline on `main`: the server verify commands and the app contract test. Record the summary lines.
- [x] Production still answers: `curl.exe -sI https://api.floorwars.me/healthz` 200, and Ionut confirms the deployed commit is `e479374` (`cat /srv/floorwars/current`, the file `infra/deploy.sh` writes).
- Done when: the baseline is recorded and production answers.

### W6-1 Signed release APK (`feat/w6-release`)

- [ ] Cristea, on Cristea's PC (steps written by this session, nothing printed back): generate the release keystore with `keytool` (RSA 4096, validity 10000 days, alias `floorwars`), base64 it, and store four GitHub encrypted secrets in `AlexandruCL/FloorWars`: `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`. Cristea keeps one offline copy of the keystore and its passwords outside the repo.
- [ ] `app/android/app/build.gradle`: a `release` signing config that reads the keystore path and passwords from Gradle properties or environment variables, used only when they are set; without them the release build keeps the debug signing so local `assembleRelease` still works. No secret value in the file. Cristea reviews this PR (Cristea's file).
- [ ] `.github/workflows/release.yml`: triggered by pushing a `v*` tag (and `workflow_dispatch` for a dry run that builds but does not publish). Steps: checkout, Java 17 and Node 22 with the same pinned actions as `app.yml`, `npm ci`, decode the keystore into `$RUNNER_TEMP` (never the workspace), `./gradlew assembleRelease`, verify the signature with `apksigner verify --print-certs` (not on `PATH` on `ubuntu-latest`: call it from `$ANDROID_HOME/build-tools/<version>/`; the certificate must not be the debug one), `gh release create <tag> app-release.apk --notes ...` with `permissions: contents: write` for this job only, delete the keystore file in an `always()` step.
- [ ] Version: `versionCode 1`, `versionName "1.0"`, unchanged (decided 2026-12-06).
- [ ] Review: `privacy-security-reviewer` on the workflow and the Gradle change (secret handling, permissions, the keystore never in logs or artifacts). Findings fixed or documented.
- [ ] Stop point (decided 2026-12-06): build everything above that needs no keystore (the Gradle change, `release.yml`, the review) and the W6-2 e2e flags, then list W6-1 under Blocked until Cristea has stored the four secrets.
- [ ] Dry run with `workflow_dispatch` on the branch; then, after merge and once the W6-2 checks pass, Ionut picks the `main` commit and pushes the `v1.0` tag; the workflow publishes.
- Verify: the dry-run summary line; `apksigner verify --print-certs` shows the release certificate; the APK installs on one of Cristea's phones over a debug install only after uninstalling it (signatures differ, expected), signs in against production and checks in.
- Done when: `v1.0` exists on GitHub Releases with a signed APK, and that APK signs in and checks in on a real phone.

### W6-2 Week 5 app checks on production (Ionut with Cristea)

- [ ] Threshold loop (plan 9.3): Ionut creates and activates `rules-2` in the admin panel (one value changed, inside the bounds); Cristea restarts the app; Grafana/Loki shows the phone's `GET /v1/config` 200 after the activation time, without a new build (decided 2026-12-06: the server log is enough; it proves the fetch, not that the phone applied it). Ionut then re-activates `rules-1`.
- [ ] Share card exported from a real session on Cristea's phone against production.
- [ ] `--export` and `--delete` flags on `tools/e2e/e2e_check.py` (branch `feat/w6-e2e-gdpr`, decided 2026-12-06), reusing its sign-in and `call`; one test in the style of `tools/e2e/test_e2e_upload.py`; `tools/e2e/README.md` updated. Fix `Ionut/week5_summary.md`, which names a `w5_check.py` that does not exist.
- [ ] Ionut runs it once against production with a fresh **test e-mail, never Ionut's or Cristea's account**. Expected: export 200 with the `MyDataExport` sections; delete 204; the same token afterwards 401; the user's team scores and boards still match a rebuild (Week 5 tests cover it; on production check that the leaderboard still loads).
- Verify: each check's output line or screenshot note, dated, in the runbook ops log (section 16).
- Done when: all three are recorded, or listed with what blocks them (Cristea's phone).

### W6-3 Pilot operations (whenever testers use the app; Ionut decides when)

- [ ] Before the first tester: an active season exists with the pilot buildings and teams (admin panel, no SQL), landing stickers printed if used, the Discord alert channel watched.
- [ ] During: Ionut checks the Grafana dashboard and Discord at least once a day while testers play; this session reads logs (`log-miner` agent on a pasted excerpt, never the full log) only when Ionut reports a problem.
- [ ] Bugs that stop the app working (sign-in, check-in, upload, scores, socket, crashes caused by the server) are fixed on `fix/w6-<short-name>` branches: find the root cause, a test that fails before the fix, the verify commands, PR, Ionut merges and deploys with the full SHA after the server workflow has pushed the image. A fraud rule that rejects honest climbs counts as such a bug.
- [ ] Anything else a tester reports (wishes, polish, hardening) goes on a list for Ionut; not built.
- Done when: the pilot ends with no open bug that stops the app working, or each open one is listed with its cause.

### W6-4 Freeze (when Ionut declares it)

- [ ] From the freeze on: no deploy without Ionut's explicit go; only W6-3 bug fixes qualify. Dependabot PRs wait until after the freeze.
- [ ] Backups: `pgbackrest info` shows a full backup less than 7 days old and a differential less than 26 hours old; no "backup too old" alert in Discord.
- [ ] Restore drill once more on the frozen release: `time sudo /srv/floorwars/repo/infra/backup/restore-drill.sh`, under 3600 s.
- [ ] Rollback rehearsal on the frozen release (`infra/backup/README.md`): deploy, `rollback`, deploy again, each with `time`, `/healthz` and the e2e script after each step. Note the Week 5 runbook warning: on a rollback past `0010` the app can check in only by QR.
- Verify: the drill output and the three times in the runbook ops log, dated, with the commit.
- Done when: both are recorded on the frozen release.

### W6-5 Docs and summary (last, `docs/w6-exit`)

- [ ] README: a "Backend, week 6" row (release, checks, freeze) and dated decisions for every launch answer.
- [ ] `docs/runbook.md`: a short "Release APK" section (how to tag, where the keystore lives, what to do if a release build fails) and the ops log lines.
- [ ] `Ionut/week5_review_findings.md`: each W6-a to W6-l row marked "documented, Ionut decides later (2026-12-06)" unless a W6-3 fix closed it.
- [ ] `Ionut/week6_summary.md`: done, what is left (the documented-only list in section 1), and anything a tester reported.
- [x] The six `w5-*` agent files removed (decided 2026-12-06; deleted from Ionut's PC 2026-12-06, `.claude/` is git-ignored so they were never in the repo); the four reviewer agents stay.
- Done when: the PR's CI is green and Ionut or Cristea merges it.

## 4. Report format

After each item, one line: `W6-n done | verify: <command> → <summary line> | commit: <sha>`. Keep these sections up to date:

- **Report lines:**
  - W6-0 done | verify: ruff → All checks passed / 176 files already formatted; mypy → Success, 77 files; pytest → 1 failed, 884 passed (`tests/segments/test_claim.py::test_owner_query_uses_the_partial_index`, an EXPLAIN plan check; fails on a fresh local DB too, CI on `main` 8103448 green with the same image, so local planner only, not chased); alembic upgrade + check → No new upgrade operations detected; tools/qr + tools/seed → 19 passed; app `npx jest __tests__/apiContract` → after `npm ci` (approved by Ionut 2026-12-06): Tests: 3 passed, 3 total; healthz → HTTP/1.1 200 OK | commit: 8103448. Deployed commit confirmed by Ionut 2026-12-06: `/srv/floorwars/current` = e47937432a71a31c58ff267aacf303c0671c8bdd.
  - W6-2 e2e flags done (code) | verify: `python -m pytest -q tools/e2e` → 11 passed; ruff check/format (server config) on tools/e2e → clean | commit: 5033b55, PR #129.
  - W6-1 code done | verify: `gradlew :app:signingReport` release variant → debug.keystore without env, throwaway store/alias with env; `keytool -exportcert -storepass:env | sha256sum` → matches the keystore SHA-256; privacy-security-reviewer → 1 high, 2 medium, 1 low, all fixed | commits: 87eb673, 82e6890, fc7de66, PR #130.
  - W6-1 local release build (2026-12-06, after `npm ci`): `gradlew assembleRelease` with a throwaway key → BUILD FAILED before signing, in the native CMake builds of `react-native-nitro-image` and `react-native-vision-camera` (`ninja: manifest 'build.ninja' still dirty after 100 tries`; `ninja -d explain`: the prefab `react-native-nitro-modulesConfig.cmake` sits one folder above the path CMake recorded, so it re-configures forever). Windows-local native toolchain issue, not the signing change; the first full release build is the CI dry run. The workflow's verify step, extracted from `release.yml` and run on real APKs: throwaway-signed → exit 0 (digest matches the key); debug-signed → exit 1, `::error::the APK is not signed with the release key`.
  - W6-2 export and delete done 2026-12-07 | verify: `e2e_check.py --export --delete` on production, test user → every step [OK], export with `segment_labels`, `DELETE /me: HTTP 204`, old token `HTTP 401` | commit: c6d4620 (script), f060ba2 (server).
  - W6-1 `v1.0` published 2026-12-07 20:25 UTC | verify: release run 47905548608 → success; downloaded APK: `apksigner verify --print-certs` → `CN=FloorWars`, SHA-256 `c945d6e0...a186`; `aapt dump badging` → versionCode 1, versionName 1.0, not debuggable; `aapt dump permissions` → no location permission | commit: c6d4620.
  - W6-1 done 2026-12-07 | verify: Ionut on a Galaxy S20+ (SM-G985F/DS, Android 13) with the published `v1.0` → signed in, Ranks loads, checked in, test climb shown | commit: c6d4620.
  - W6-2 threshold loop done 2026-12-07 | verify: API log → `GET /v1/config HTTP/1.1" 200` at 21:23:36 UTC, after `rules-2` was activated; `rules-1` active again | commit: f060ba2 (server), c6d4620 (app).
  - W6-4 done 2026-12-07 | verify: `pgbackrest info` → status ok, full 2026-12-06 14:15, diff 2026-12-07 21:36 UTC; `restore-drill.sh` → drill total: 60 s; rollback rehearsal (`deploy.log`) → deploy 22 s, rollback 21 s, deploy 18 s, healthz 200, Ranks loads, `current` c6d4620, `last_good` f060ba2 | commit: c6d4620.
- **Blocked:** one line each, the question and the recommendation.
  - W6-2: the share cards on the `v1.0` APK (Cristea's phone).
- **Decisions:** Ionut's answers only, one line each, dated, with the reason. You make no entries of your own.
  - 2026-12-06: Week 6 scope is only what makes the app work: the signed release APK, the Week 5 app checks on production, pilot operations and the freeze. The W6-a to W6-l findings and the other plan Week 6 items are documented, not built; Ionut decides later.
  - 2026-12-06: no fixed dates; Ionut decides when the pilot, the freeze and the demo happen.
  - 2026-12-06: one session, no `w6-*` agents (the remaining work is small). Reviewer agents still run on the release workflow.
  - 2026-12-06: Cristea generates the release keystore, stores its four GitHub secrets and keeps the offline copy. Reason: Cristea owns the Android project.
  - 2026-12-06: `versionCode 1`, `versionName "1.0"`, set by hand; read from the tag only if a second release happens.
  - 2026-12-06: separate `.github/workflows/release.yml`; a `v*` tag publishes, `workflow_dispatch` is a dry run without publishing. Reason: pull requests never see the keystore secrets.
  - 2026-12-06: Ionut picks the release commit on `main` and pushes the `v1.0` tag, after the W6-2 checks pass.
  - 2026-12-06: export and delete on production are tested with new `--export` and `--delete` flags on `tools/e2e/e2e_check.py`, run once with a fresh test e-mail.
  - 2026-12-06: the threshold loop is proven by the phone's `GET /v1/config` in the server log after activation; no app change.
  - 2026-12-06: the six `w5-*` agent files are deleted in the W6-5 docs PR.
  - 2026-12-06: the four keystore secrets live in a GitHub Environment `release` (deployment rule: tags `v*` and branch `main`), not at repo level; the release job uses `environment: release`. Reason: repo-level secrets are readable from any branch by anyone with write access (security review).
  - 2026-12-06: a tag ruleset restricts creating, moving and deleting `v*` tags to repo admins. Reason: otherwise any pushed `v*` tag on unreviewed code publishes a release (security review).
  - 2026-12-06: Ionut picks the release commit on `main`; Cristea pushes the `v1.0` tag (replaces "Ionut pushes the tag"). Reason: the repo is Cristea's personal repo, so only Cristea is admin and can pass the tag ruleset.
  - 2026-12-07: `v1.0` is tagged before the phone checks (replaces "after the W6-2 checks pass"): after the dry run on `main` and the `--export --delete` run. Reason: the phone checks should run on the published APK.
  - 2026-12-07: the privacy notice names the "Was this a stair climb?" answers before `v1.0`; their 12-month deletion is documented only (W6-m).
  - 2026-12-07: the production freeze starts on Wednesday 2026-12-09 at 12:00. Moved the same evening to 2026-12-07: no server change was waiting.
- **Tester reports:** one line each (date, phone model, what happened, bug or wish, branch if fixed).
- **Surprises from production:** field names, time zones, auth edges, memory.

## 5. Exit for Week 6 (server side)

- `v1.0` is on GitHub Releases with an APK signed by the release key, built by the workflow, and it signs in and checks in against production on a real phone.
- The threshold loop, the share card and export/delete on a test user are done on production, or listed with what blocks them.
- Every bug that stopped the app working during the pilot is fixed and deployed, or listed with its cause.
- Production is frozen; the restore drill and the rollback rehearsal on the frozen release are recorded with real times.
- The documented-only items are listed in `Ionut/week6_summary.md` for Ionut to decide later.
