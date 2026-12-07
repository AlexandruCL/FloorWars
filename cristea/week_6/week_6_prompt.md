# Prompt: Cristea's Week 6 implementation (FloorWars)

**Status: prompt completed and checked against `IMPLEMENTATION_PLAN.md` on 2026-12-07. Implementation not started.**

You are implementing Cristea's part of Week 6 in `D:\FloorWars`. Work in one session, on feature branches from `main`. Follow the checklist in section 3 in order, except where a step says it can run in parallel. Tick each box only after its verification command has run and passed.

Goal from the plan: *real data from real users; numbers for the report; frozen release.*

Exit from the plan: *signed APK on GitHub Releases; evaluation report with precision and recall; live dashboard; demo rehearsed.*

Deadlines (Cristea's decision, 2026-12-07): every PR merged by **Wednesday 2026-12-09 12:00**; the demo is **Thursday 2026-12-10**. There is no pilot with outside testers before the demo: only Cristea and Ionut use the app.

## 0. Ground rules

- **Cristea takes every decision. You may not guess.** If this prompt, the plan, the contract, a recorded answer from Cristea or the existing code does not settle a choice, stop that item and ask Cristea with `Skill("grilling")` (the grill-me skill). Your recommendation goes with the question, and nothing uses it until Cristea answers. Look up facts yourself. Carry on with items that do not depend on the answer.
- **This prompt follows `IMPLEMENTATION_PLAN.md`.** If you find a difference between them, or between the plan and the contract, stop that item and ask Cristea. An answer that changes the plan goes into the plan in the same PR (docs rule, section 9.3).
- **Read only the docs in section 2.** Do not read the rest of `IMPLEMENTATION_PLAN.md`, or the plan for later weeks. Server code: only the files section 2 names for W6-1. If you need something outside the list, say which file and why before opening it.
- Codebase questions: `graphify-out/` exists, so run `graphify query "<question>" --budget 1500` (or `graphify path`, `graphify explain`) before reading files. Read files only for the lines you need.
- Contract first. The only contract change this week is 0.12.0-draft in W6-1 (Cristea's decision, 2026-12-07), written by `w6-truth` as the first commit of `feat/w6-truth`. No other edit to `contracts/openapi.yaml`.
- Do not edit `app/src/api/schema.ts` by hand. Regenerate it with `npm run generate:api` in `app/`.
- Do not install a new dependency without Cristea's approval. Name the candidates, their licence and last release date, and wait for the answer. Approved by Cristea: none.
- Do not commit real sensor recordings. Read the header of each CSV before any commit (`docs/trace_format.md`).
- Do not log or store coordinates, and do not send anything beyond what the contract asks for (plan section 8, data minimisation).
- Branches, one PR each into `main`, merge commits (Cristea's decision, 2026-12-07): `docs/w6-prompt` (this prompt, the plan update) from `main`; `feat/w6-truth` (W6-1), `feat/w6-wall` (W6-2), `fix/w6-polish` (W6-3), all from `main` after `docs/w6-prompt` merges; `docs/w6-finish` (W6-4, W6-5 records) last. No Ionut review this week (Cristea's decision, 2026-12-07): a PR merges on green CI. Do not run `git checkout` on `main` in a way that loses uncommitted work.
- **Deploys and the tag are Cristea's.** Cristea has full VM access and deploys the server himself this week (Cristea's decision, 2026-12-07). This session writes the steps; Cristea runs them. The release keystore and its passwords never enter the repo, a log line, a PR or this session's output.
- **Server state, checked 2026-12-07:** `https://api.floorwars.me/healthz` 200 (after the VM was started; it answered 000 earlier the same day). Production runs release `e479374`, contract 0.11.1-draft, migrations up to `0010_checkin_pick`. `PUT /v1/me/segments/{segment_id}/label` and `SegmentRecord.is_stairs` do not exist yet (W6-1 adds them). The admin panel is at `https://admin.floorwars.me/admin/` (the bare domain answers 404 by design). All W6-1 app work is built against the Prism mock (`npm run mock:api`, port 4010) and Jest fakes; the server half against local PostGIS and Valkey (`server/README.md`). The switch to the real server is W6-5, after Cristea deploys.
- Before you claim any item done, run its verification command and paste the summary line into your report. No claim without output.
- If a root cause is unclear for a failing test, find the cause first, then fix. Do not patch around a symptom.

## 1. Current state (checked 2026-12-07)

- **Week 5, Cristea:** code merged (#111 to #116, `02d130e`). Every box in `cristea/week_5/finish_week_5.md` is still open; that file is untracked until W6-4 commits it. No README "App, week 5" row and no `cristea/week_5/week_5_summary.md` exist.
- **Week 5 and 6, Ionut:** Week 5 deployed (release `e479374`). Week 6 scope: only what makes the app work (`Ionut/prompt_week6.md`, `Ionut/week6_summary.md`). `tools/e2e/e2e_check.py --export --delete` merged (#129). The release workflow merged (#130).
- **Release APK (W6-1 of Ionut's prompt):** `.github/workflows/release.yml` builds, verifies and, on a `v*` tag, publishes. Done 2026-12-07: the GitHub Environment `release` (deployment policy: branch `main`, tag `v*`), the tag ruleset `release tags` (create, update, delete of `v*` restricted to repo admins), Cristea's keystore `C:\fw-release\floorwars-release.jks` (alias `floorwars`, RSA 4096, 10000 days) and its four secrets in `release`. The first dry run (`gh workflow run release.yml --ref main`, run 47825261124) was started 2026-12-07; its result goes in W6-5. `versionCode 1`, `versionName "1.0"`.
- **CI on `main`:** green at `05dd2df` (#132 fixed a test fixture that used the real season 3 end date, 2026-12-07). Workflows that must stay green: `.github/workflows/app.yml` (ktlint, Android unit tests with the trace-replay gate, lint, typecheck, Jest, the generated client matches the contract) and `.github/workflows/server.yml` (OpenAPI validation, ruff, mypy, pytest with PostGIS and Valkey).
- **What exists that this week builds on:**
  - `GET /me/segments` returns `SegmentPage` of `SegmentRecord` (`contracts/openapi.yaml`); `unevaluatedProperties: false`, so a new optional field is allowed. Server: `server/app/me/segments.py`, route in `server/app/api/v1/me.py`.
  - `climb_segment` is range-partitioned on `started_at`; its primary key includes the partition key. `fraud_flag` keeps a `segment_id` with no FK so a partition drop never blocks; `segment_label` follows the same rule.
  - GDPR: `export_user` and `delete_user` in `server/app/me/gdpr.py`. A new user table must appear in the export and go with the user.
  - Latest migration `0010_checkin_pick`. Ionut's finding W6-k sets the rule for new migrations: `SET LOCAL lock_timeout`.
  - App: History screen `app/src/screens/HistoryScreen.tsx` with rows from `app/src/history/ClimbStatus.tsx`; Building screen `app/src/screens/BuildingScreen.tsx` with `app/src/standings/BuildingDrawing.tsx`, `facade.ts`, `fight.ts`; live events from `app/src/realtime/useGameEvents.ts` (one Kotlin-owned socket, do not open a second); flip banner `app/src/realtime/FlipBanner.tsx`; native module spec `app/src/native/NativeFloorSensors.ts`, Kotlin `FloorSensorsModule.kt`; routes in `app/src/navigation/RootNavigator.tsx` and `types.ts`.
  - The activity has no `screenOrientation` lock in `AndroidManifest.xml`.
- **Known small bugs (seen on the emulator before Week 5):** the recent-climb time wraps ("5:15 P / M") on You; "1 steps" (`app/src/history/ClimbStatus.tsx`, line 17); the status bar overlaps scrolled content on You; the debug-only `FloorSensorsDebug` strip (`AuthScreens.tsx` line 186) covers the bottom of sign-in.
- **Dependabot:** ESLint 10 breaks `npm ci` (`@react-native/eslint-config` 0.88.1); #109 was closed. `.github/dependabot.yml` has no `ignore` rule. Open: #120 to #122 (Ionut's).
- **Untracked:** `app/android/gradle/gradle-daemon-jvm.properties` (generated by Android Studio).
- **Traces:** 22 real traces in `traces/`, 25 synthetic in `fixtures/synthetic/`. Results so far in `docs/evaluation.md` (confusion matrix, tuning passes 1 and 2, baseline, validation log).
- **Test devices:** SM-S918B (Galaxy S23 Ultra) and SM-G985F (Galaxy S20), `docs/devices.md`.
- **Production seed:** buildings "Facultatea de Automatica si Calculatoare" and "Facultatea de Mecanica"; teams AC, ETC, MEC, CHIM and one more (`tools/seed/seed.py`). Season 3 ended 2026-12-07 00:00 UTC; season 4 was created in the admin panel; every player joins a team again.
- **Agents:** `.claude/agents/` holds `w4-*` (5) and `w5-*` (5) files; they are deleted after the `w6-*` set exists (Cristea's decision, 2026-12-07).

## 2. Documents to read (and only these)

| Doc | Which part | Needed for |
|---|---|---|
| `IMPLEMENTATION_PLAN.md` | Section 10, "Week 6" (Cristea, Both and exit lines) | All |
| `IMPLEMENTATION_PLAN.md` | Section 9.2 (working rules) and 9.3 (Weeks 5 and 6 row) | W6-5 |
| `.github/workflows/app.yml`, `.github/workflows/server.yml` | Whole files | All (CI must stay green) |
| `contracts/openapi.yaml` | `/me/segments`, `SegmentRecord`, `SegmentFields`, `MyDataExport`, `/me` (delete), `/buildings/{id}/standings`, `/ws` and the event schemas | W6-1, W6-2 |
| `server/README.md` | Local test setup | W6-1 |
| `server/app/me/segments.py`, `server/app/api/v1/me.py`, `server/app/me/gdpr.py`, `server/app/db/models.py` (`ClimbSegment`, `FraudFlag`, `User`), `server/migrations/versions/0010_checkin_pick.py` | Whole files, as the pattern | W6-1 |
| `Ionut/week5_review_findings.md` | Row W6-k only (migration rule) | W6-1 |
| `app/src/screens/HistoryScreen.tsx`, `app/src/history/*` | Whole files | W6-1, W6-3 |
| `app/src/screens/BuildingScreen.tsx`, `app/src/standings/*`, `app/src/realtime/*`, `app/src/native/NativeFloorSensors.ts`, `FloorSensorsModule.kt`, `app/src/navigation/*` | Whole files | W6-2 |
| `app/src/screens/YouScreen.tsx`, `app/src/screens/AuthScreens.tsx`, `app/src/native/FloorSensorsDebug.tsx`, `.github/dependabot.yml`, `.gitignore` | Whole files | W6-3 |
| `DESIGN.md` | Sections 5 to 13 (UI work loads `impeccable:impeccable` and `taste-skill:taste-skill` first; copy rules in section 12, English only; decided 2026-11-26) | W6-1, W6-2, W6-3 |
| `docs/evaluation.md`, `docs/devices.md`, `docs/trace_format.md` | Whole files | W6-1, W6-4 |
| `docs/runbook.md` | Sections 7 (first deploy), 16 (ops log), 18 (release APK) | W6-5 |
| `cristea/week_5/finish_week_5.md` | Whole file | W6-4, W6-5 |
| `cristea/week_5/week_5_prompt.md` | Section 4, "Decisions" | W6-4 |

Do not read earlier weeks' files in `cristea/` in full beyond the rows above.

## 3. Checklist

### Plan coverage

| Plan line (section 10, Week 6; section 9.3) | Item |
|---|---|
| Both: pilot with 15 to 30 students, APK through GitHub Releases, onboarding session, chat group, mini-season | Not this week: no outside testers before the demo (Cristea's decision, 2026-12-07). The APK goes to GitHub Releases in W6-5 |
| Both: daily triage (crashes, fraud flags, gaps, battery kills) | W6-5 (crash-free check on both phones); the rest waits for a pilot |
| Both: bug-fix freeze at mid-week; signed release build tagged `v1.0` | W6-5 (merge deadline 2026-12-09 12:00, then `v1.0`) |
| Both: final report and presentation (section 14) | Not covered by this prompt; listed under Blocked for Cristea |
| Cristea: pilot ground truth, in-app "was this a stair climb?" prompt on a sample, labelled walks with volunteers | W6-1 |
| Cristea: evaluation analysis in `/docs/evaluation.md` | W6-4 |
| Cristea: final threshold tuning with Ionut through the config table; re-run all traces in CI | W6-5 (threshold loop on production; the CI trace-replay gate stays); no tuning pass 3 (Cristea's decision, 2026-12-07) |
| Cristea: crash-free check, UX polish, release candidate APK for Ionut's release workflow | W6-3 (polish), W6-5 (crash-free check, `v1.0` from `release.yml`) |
| Cristea: demo script | W6-4 |
| Ionut's line: Cristea builds the wall-screen view from the standings component | W6-2 |
| 9.3 Weeks 5 and 6: new thresholds live through `GET /v1/config` without a deploy | W6-5 |
| Exit: signed APK on GitHub Releases; evaluation report with precision and recall; live dashboard; demo rehearsed | W6-5 (APK), W6-4 (report), W6-2 (wall view as the live standings), W6-5 (demo dry run with Cristea) |

Not built this week (Cristea's decisions, 2026-12-07): the battery-run service toggle; the threshold-version `Log.i` from `finish_week_5.md` section 2 (Ionut decided the server log is enough); the private privacy contact (the notice keeps GitHub issues; an e-mail may come later).

Dependencies: W6-0 first. W6-1, W6-2 and W6-3 run in parallel, each in its own worktree. W6-4 runs in this session meanwhile. Merge order: `feat/w6-truth` (carries the contract), then `fix/w6-polish`, then `feat/w6-wall`, each rebased on `main` after the previous one merges. W6-5 last.

### 3.1 Subagents and worktrees

The work is delegated to project subagents in `.claude/agents/`. Each one owns the checklist items below. This session coordinates: it starts the agents with the Agent tool, puts their questions to Cristea, runs the checks, and does W6-4 and W6-5. It does not implement the delegated items itself.

| Agent | Items | Worktree | Model, effort |
|---|---|---|---|
| `w6-preflight` | W6-0 | main checkout | Opus 5.5, high |
| `w6-truth` | W6-1 | `D:/FloorWars-w6/truth` | Opus 5.5, high |
| `w6-wall` | W6-2 | `D:/FloorWars-w6/wall` | Opus 5.5, high |
| `w6-polish` | W6-3 | `D:/FloorWars-w6/polish` | Opus 5.5, high |

Order:

1. Start `w6-preflight` first. Wait for its report.
2. No seam commit: only `w6-truth` uses the new contract.
3. `w6-truth`, `w6-wall` and `w6-polish` run in parallel, each in its own worktree. This session writes W6-4 meanwhile.
4. W6-5 and the phone checks are done in this session, after all agents report.

Rules for this session:

- Start each agent with the Agent tool. Give it the item IDs and its worktree path in the prompt. Its own `.claude/agents/<name>.md` holds its scope, documents and rules.
- Re-run each item's verify command yourself, forced and not cached, before you tick its box, and check that the tests fail when the rule they guard is broken. Agent reports are evidence, not proof.
- Agents cannot ask Cristea. When an agent lists a Blocked question, ask Cristea with `Skill("grilling")`, record the answer in section 4, and send it back to the agent. The other items carry on meanwhile.
- Worktrees need the project skills and agents copied in, because `.claude/` is gitignored. They also need `npm ci` in `app/`, because `node_modules` is not shared and the Android build reads it too.
- UI items must use the impeccable skills (`impeccable:*`, from the plugin enabled in `.claude/settings.json`). Their agent files require it, and a UI agent that cannot load them stops the screen work and reports.
- Files two agents both edit: `app/src/history/ClimbStatus.tsx` (`w6-truth` adds the label line, `w6-polish` fixes "1 steps"; truth merges first, polish rebases); `app/src/screens/BuildingScreen.tsx` is `w6-wall`'s only.
- If the Agent tool does not list these agents, restart the session. Project agents load when a session starts.
- Section 2 applies to the agents too. They read only the documents their agent file names.

Commands (also the reference for the paths):

```
git worktree add D:/FloorWars-w6/<name> -b <branch> main
# for each worktree:
mkdir -p <worktree>/.claude && cp -r D:/FloorWars/.claude/skills D:/FloorWars/.claude/agents D:/FloorWars/.claude/settings.json <worktree>/.claude/
cd <worktree>/app && npm ci
```

Do not run `git checkout` in `D:\FloorWars`. Check `git worktree list` after each addition.

### W6-0 Preflight (first)

*Delegate: `w6-preflight`.*

- [ ] `git status` and `git branch --show-current`. Confirm `main` is up to date with `origin/main` and includes `docs/w6-prompt`. List any local changes; do not touch them.
- [ ] Baseline, before any change, and record the summary lines: `cd app/android && ./gradlew test ktlintCheck`, `cd app && npm run lint && npm run typecheck && npm test`, and `cd server && python -m pytest -q && python -m ruff check . && python -m mypy app` with `FLOORWARS_TEST_DATABASE_URL` and `FLOORWARS_TEST_VALKEY_URL` set to local containers (`server/README.md`).
- [ ] `curl.exe -i https://api.floorwars.me/healthz` and `GET /openapi.json`: record the deployed contract version, and that `/v1/me/segments/{segment_id}/label` is absent.
- [ ] Create the worktrees `truth` (`feat/w6-truth`), `wall` (`feat/w6-wall`), `polish` (`fix/w6-polish`), copy `.claude` into each, and run `npm ci` (commands in section 3.1).
- Done when: the three baselines are recorded, the server state is known, and all worktrees exist. Pre-existing failures are listed, not fixed silently.

### W6-1 Ground truth: "Was this a stair climb?" (contract, server Python, app TypeScript)

*Delegate: `w6-truth` (worktree `D:/FloorWars-w6/truth`).*

- [ ] First commit, contract **0.12.0-draft** (Cristea's decision, 2026-12-07): `PUT /me/segments/{segment_id}/label`, `operationId: labelMySegment`, tag `me`, bearer auth; path `segment_id` is the segment's `SegmentFields.segment_id` (uuid); body `SegmentLabel` `{is_stairs: boolean}`, required, no other properties; responses 204, 401, 404 (no segment with that id belongs to the caller), 422. `SegmentRecord` gains optional `is_stairs: boolean | null` (absent or null = not answered). `MyDataExport` gains the user's labels. `info.version: 0.12.0-draft`. Then `npm run generate:api` in `app/`.
- [ ] Migration `0011_segment_label` with `SET LOCAL lock_timeout` (rule from W6-k): table `segment_label` (`user_id` uuid FK to `user` ON DELETE CASCADE, `segment_id` uuid, `is_stairs` boolean not null, `labelled_at` timestamptz not null default now()), primary key `(user_id, segment_id)`, no FK to `climb_segment` (it is partitioned; same rule as `fraud_flag`). Model `SegmentLabel` in `server/app/db/models.py`.
- [ ] Route in `server/app/api/v1/me.py`, logic in `server/app/me/segments.py`: 404 unless a `climb_segment` row with that `segment_id` and the caller's `user_id` exists, in any status; upsert, so a second PUT changes the answer and updates `labelled_at`. `GET /me/segments` returns `is_stairs` from `segment_label` (null when none). `export_user` includes the labels; `delete_user` removes them through the cascade.
- [ ] Server tests in `server/tests/me/`: label then read back through `GET /me/segments`; change the answer; another user's segment → 404; unknown id → 404; no token → 401; body without `is_stairs` or with an extra field → 422; the export contains the label; after `DELETE /me` no `segment_label` row is left; migration up and down in `tests/test_migrations.py`.
- [ ] App: under each climb row in History (`HistoryScreen.tsx`, `ClimbStatus.tsx`), the line "Was this a stair climb?" with **Yes** and **No** (Cristea's decision, 2026-12-07: History rows only, no pop-up). An answered row shows "You said: stairs" or "You said: not stairs" and a "Change" control that brings back Yes/No. Saving: the buttons are disabled while the PUT runs; on success the row shows the answer; offline or a 5xx shows "Couldn't save your answer. Try again." and keeps the buttons; 404 shows "This climb is no longer on the server." Labels are not queued in the outbox.
- [ ] RNTL tests: unanswered row shows Yes/No; Yes → PUT with `{is_stairs: true}` and the row shows "You said: stairs"; Change → No; failure keeps the buttons and shows the error line; a row loaded with `is_stairs: false` shows "You said: not stairs".
- [ ] Labelled walks: no new code. Cristea records labelled walks with the existing debug logger (`SensorLoggerScreen`) and its labels (`docs/trace_format.md`); W6-4 counts any new trace in the evaluation. Recorded traces are committed only after their header is read.
- Verify: `cd server && python -m pytest -q && python -m ruff check . && python -m ruff format --check . && python -m mypy app && python -m alembic upgrade head && python -m alembic check`; `cd app && npm run lint && npm run typecheck && npm test`; `npm run generate:api` then `git diff --exit-code app/src/api/schema.ts`. Paste the summary lines.
- Done when: the tests above pass and fail if the ownership check in the route is removed (break it once, check, revert); History clicked through on the emulator against the Prism mock, recorded element by element in the PR description.

### W6-2 Wall view (app TypeScript, Kotlin)

*Delegate: `w6-wall` (worktree `D:/FloorWars-w6/wall`).*

- [ ] A **Wall view** button on the Building screen opens a new route `Wall` with the building id (Cristea's decision, 2026-12-07). One building per screen.
- [ ] Layout for landscape full screen, built from the existing standings component (`BuildingDrawing.tsx`, `facade.ts`, `fight.ts`): the building name, the stacked team bar, each team's total, and the last flip ("{team} took it at {time}"). No tab bar, no header except a close control; the status bar is hidden while the route is open.
- [ ] Data: `GET /buildings/{id}/standings` on open, then live through `useGameEvents` (the existing socket; no second socket, no polling loop beyond what `useGameEvents` already does). Reuses the 600 ms colour animation from the Building screen for a flip.
- [ ] Kotlin: one method `setWallMode(on: Boolean)` on `FloorSensorsModule` (spec in `NativeFloorSensors.ts`) that, on the current activity's UI thread, adds or clears `FLAG_KEEP_SCREEN_ON` and sets `SCREEN_ORIENTATION_SENSOR_LANDSCAPE` or back to `SCREEN_ORIENTATION_UNSPECIFIED`. The screen calls it with `true` on focus and `false` on blur and unmount. No new dependency.
- [ ] States: loading (the bar's outline, no numbers); error or offline ("Standings unavailable. Check your connection." with **Retry**); socket down (the last numbers stay, with "Live updates paused" until it reconnects); no score yet ("No climbs here yet this season.").
- [ ] Tests: RNTL for the button and route, the four states, a `building_flipped` event updating the bar and the last-flip line, and `setWallMode(true)` on focus, `false` on blur; JUnit for `setWallMode` with a Robolectric activity (flag and orientation set and cleared).
- Verify: `cd app/android && ./gradlew test ktlintCheck`; `cd app && npm run lint && npm run typecheck && npm test`. Paste the summary lines.
- Done when: the tests pass and fail if the blur call is removed (break it once, check, revert); clicked through on the emulator against the Prism mock, in landscape, recorded element by element in the PR description.

### W6-3 Polish (app TypeScript, repo config)

*Delegate: `w6-polish` (worktree `D:/FloorWars-w6/polish`).*

- [ ] You: the recent-climb time stays on one line ("5:15 PM").
- [ ] `ClimbStatus.tsx`: "1 step", "2 steps" (singular for exactly 1).
- [ ] You: scrolled content no longer runs under the status bar.
- [ ] Sign-in: the debug-only `FloorSensorsDebug` strip no longer covers the bottom of the form (debug builds only; release builds never show it).
- [ ] `.github/dependabot.yml`: an `ignore` rule on the npm entry for `eslint` versions `>= 10`, with a one-line comment naming `@react-native/eslint-config` 0.88.1.
- [ ] `.gitignore`: `app/android/gradle/gradle-daemon-jvm.properties`.
- [ ] RNTL tests: "1 step" and "2 steps"; the time text has `numberOfLines={1}`.
- Verify: `cd app && npm run lint && npm run typecheck && npm test`; `git status` shows the daemon file ignored. Paste the summary lines.
- Done when: the tests pass; You and sign-in clicked through on the emulator against the Prism mock, before and after screenshots described in the PR description.

### W6-4 Evaluation write-up, demo script, Week 5 docs (docs)

*Done in this session, on `docs/w6-finish`.*

- [ ] `docs/evaluation.md`, new section "Evaluation (Week 6)": precision, recall and F1 per class (STAIRS, ELEVATOR, OTHER), per device model (SM-S918B, SM-G985F, from each trace's `# device_model` header) and per placement (from the trace header), on the 21 real and 24 synthetic traces (the folders hold 22 and 25 files with `labels.csv`) plus any labelled walk Cristea records in W6-1, from one `./gradlew test` run whose output is pasted. Barometer coverage and the sessions-with-gaps rate from the same traces. A short interpretation. No tuning pass (Cristea's decision, 2026-12-07). Labels from the History prompt are counted only if any exist by 2026-12-09 12:00.
- [ ] `docs/demo.md` (Cristea's decision, 2026-12-07): two phones. The rival account (team MEC) on SM-G985F holds "Facultatea de Automatica si Calculatoare" first; Cristea (team AC) on SM-S918B checks in there, climbs, the building flips to AC, the SM-G985F gets the loss notification and opens the building from it; the Wall view shows the flip. Failure plan: a pre-recorded video of the same run; then the emulator (AVD `floorwars_api35`) on the AC building with a synthetic climb uploaded by `tools/e2e/e2e_check.py --upload`, said to be synthetic; then the `TraceReplayTest` output (changed 2026-12-07: the emulator has no step detector, so a trace cannot be played into the running app).
- [ ] Week 5 docs (`finish_week_5.md` section 5): README "App, week 5" row; the 2026-11-26 and 2026-11-29 decisions in "Decisions taken", dated; `cristea/week_5/week_5_summary.md`; `IMPLEMENTATION_PLAN.md` for contract 0.11.0-draft on 0.10.0, the 1 to 200 s window bound, the paused-notice wording, the export file deleted through `deleteCacheFile`; tick the verified boxes in `week_5_prompt.md` section 3 from the PR descriptions of #112 to #116; commit `cristea/week_5/finish_week_5.md` with the boxes done this week ticked.
- Verify: every path and number in the new text exists (`git ls-files`, the pasted test output).
- Done when: the PR's CI is green and every number in the evaluation section matches the pasted run.

### W6-5 Integration, release and exit (last)

*Done in this session, not delegated. Runs after all tracks report.*

- [ ] Merge all branches into a local throwaway branch and run `cd app/android && ./gradlew test ktlintCheck`, `cd app && npm run lint && npm run typecheck && npm test` and the server verify commands on it, so the tracks are proven together before any PR.
- [ ] Open one PR per branch into `main`, in this order: `feat/w6-truth`, `fix/w6-polish`, `feat/w6-wall`, `docs/w6-finish`. Rebase each on `main` after the previous one merges. Each PR says "tested against the Prism mock only" until the production checks below pass. CI must be green; merge on green, no Ionut review (Cristea's decision, 2026-12-07). All merged by 2026-12-09 12:00.
- [ ] Deploy (Cristea runs it): after the server workflow on the merge commit has pushed the image, `ssh -i ~/.ssh/floorwars_deploy deploy@<VM_IP> <full 40-hex SHA>` (runbook section 7; a short SHA fails). Then `curl.exe -i https://api.floorwars.me/healthz` 200 and `/openapi.json` lists `/v1/me/segments/{segment_id}/label` (changed 2026-12-07: the served `info.version` is the server's own `0.1.0`, not the contract version). Record in the runbook ops log (section 16).
- [ ] Dry run: the result of run 47825261124 (2026-12-07) and a new `gh workflow run release.yml --ref main` on the release commit; `Verify the APK is signed with the release key` passes. Compare the logged SHA-256 with Cristea's keystore fingerprint.
- [ ] Release (Cristea runs it): `git tag v1.0 <sha>` and `git push origin v1.0` on the deployed commit; the workflow publishes `v1.0` with the APK on GitHub Releases.
- [ ] Both phones uninstall the debug build, install `v1.0` from GitHub Releases, sign in with real university e-mails (rival account on team MEC on SM-G985F, Cristea on AC on SM-S918B), join season 4, check in.
- [ ] Production checks (Cristea's checks, with Ionut where named):
  - threshold loop (plan 9.3): Ionut activates `rules-2` in the admin panel; Cristea restarts the app; the server log shows the phone's `GET /v1/config` 200 after the activation; Ionut re-activates `rules-1`;
  - the label round trip: answer one climb in History, reinstall, the answer is still shown;
  - one share card of each kind exports through the share sheet and opens as an image in another app;
  - `python tools/e2e/e2e_check.py --export --delete` once with a fresh test e-mail (never Cristea's or Ionut's): export 200 with the label section, delete 204, the old token 401;
  - remote check-in, the 24 h lock line and the 403 switch message (`finish_week_5.md` section 4);
  - `aapt dump permissions` on the `v1.0` APK: no location permission;
  - crash-free (Cristea's decision, 2026-12-07): the full `docs/demo.md` run on both phones with `adb logcat` open; no `FATAL EXCEPTION` or `ANR` for `com.floorwars`. Record the result in `docs/devices.md`.
- [ ] Demo dry run with Cristea on 2026-12-09, following `docs/demo.md`, before the demo on 2026-12-10.
- [ ] Delete the ten `w4-*` and `w5-*` files from `.claude/agents/` (Cristea's decision, 2026-12-07; not recoverable).
- [ ] Update the README status row "App, week 6", add this week's decisions to "Decisions taken", dated, and update `IMPLEMENTATION_PLAN.md` for anything that changed from it this week (docs rule, section 9.3).
- Done when: each PR's CI is green, `v1.0` is on GitHub Releases, every box above is ticked or listed as Cristea's or Ionut's, and the report lists the phone checks as Cristea's.

## 4. Report format

After each checklist item, post one line: `W6-n done | verify: <command> → <summary line> | commit: <sha>`. Agents post the same line in their reports. Copy them here after you have re-run the verify command. Keep these sections up to date in your final report:

- **Blocked:** items waiting on Cristea or Ionut, one line each: the question and your recommendation. Nothing uses a recommendation until Cristea answers. Expect at least:
  - Ionut's after-merge review of #112 (contract 0.11.0-draft), #113 (remote check-in server half, `0010_checkin_pick`, `impossible_sequence` removed) and #114 (the `/config` use; notes in `docs/evaluation.md`, "Tuning pass 2").
  - Ionut confirms the accessible-mode rules and the app's use of `DELETE /me` and `/me/export` (#116).
  - Ionut deletes the stale comment in `server/migrations/versions/0008_w5_admin.py` ("re-chains this onto 0007").
  - Question for Ionut: should a paused season hold uploads (409 or 503 with `Retry-After`) instead of storing them as rejected `season_inactive`?
  - Final report and presentation (plan section 14, a Both line): not covered by this prompt. Question for Cristea: which sections are his, and whether this session drafts them.
  - Ionut learns that Cristea deploys this week and that contract 0.12.0-draft and migration `0011_segment_label` merge without his review.
- **Decisions:** Cristea's answers only, one line each, with the date and the reason. You make no entries of your own here. Already decided (2026-12-07):
  - Scope: every Cristea line of plan Week 6 is built except the tuning pass 3; the pilot with outside testers does not happen before the demo (only Cristea and Ionut use the app).
  - Demo Thursday 2026-12-10; every PR merged by Wednesday 2026-12-09 12:00.
  - Ground truth: Cristea's session builds contract 0.12.0-draft, the server endpoint and migration, and the app; Cristea deploys. API `PUT /me/segments/{segment_id}/label` `{is_stairs}`, 204, 404 for a segment not the caller's, the answer can be changed; table `segment_label` with a cascade from the user, in the export; `SegmentRecord.is_stairs` optional, nullable. Reason: History shows the answer after a reinstall, and the partitioned `climb_segment` stays untouched.
  - The prompt is a Yes/No line on History rows, no pop-up. Labelled walks use the existing logger.
  - Evaluation write-up on the current traces (22 real, 25 synthetic); no tuning pass 3; the CI trace-replay gate stays.
  - Wall view: a button on Building, one building, landscape full screen, existing standings API and socket, screen kept on through `setWallMode`; no new dependency; Ionut's data feed not used.
  - Demo: AC building; rival on MEC with the SM-G985F; Cristea on AC with the SM-S918B; failure plan a pre-recorded video and an emulator trace replay; `docs/demo.md` written by this session.
  - Release order: merge, deploy with the full SHA, dry run, Cristea tags `v1.0`, both phones install it, production checks, demo.
  - Week 5 leftovers: the four UI bugs fixed, ESLint kept below 10 by a Dependabot `ignore` rule, the threshold-version `Log.i` not built; Week 5 docs done in W6-4; `gradle-daemon-jvm.properties` ignored.
  - Not built: the battery-run service toggle; the private privacy contact (the notice keeps GitHub issues for now).
  - Process: four `w6-*` agents (Opus 5.5, high) in worktrees under `D:/FloorWars-w6/`; this session does the docs, checks and integration; the `w4-*` and `w5-*` agent files are deleted once the `w6-*` set exists.
  - No Ionut review this week: a PR merges on green CI.
  - Crash-free check: `adb logcat` on both phones through the demo run; no crash-reporting service.
  - 2026-12-07, demo failure plan: first the pre-recorded video, then the emulator with a synthetic climb from `tools/e2e/e2e_check.py --upload` (said to be synthetic on stage), then the `TraceReplayTest` output. Reason: the emulator has no step detector, so a trace cannot be replayed into the running app.
  - 2026-12-07, deploy check: the deploy is confirmed by `healthz` 200 and the label route in `/openapi.json`, not by `info.version`. Reason: production serves the server's own version `0.1.0`; making it serve the contract version is Ionut's code and out of scope.
  - 2026-12-07, evaluation: `TraceReplayTest` prints F1 and the scores per device model and per placement, a test-only change on `docs/w6-finish`. Reason: every number in the section then comes from one pasted run.
  - 2026-12-07, W6-3: the debug-only `FloorSensorsDebug` strip is removed from sign-in and the file deleted (the sensor logger under You replaces it); "1 step" also in Home's "Verified today" and "verified steps" lines. Reason: the strip was meant to last only until the logger existed; same plural rule everywhere.
  - 2026-12-07, W6-2: the Wall shows the building drawing, each team's total and the last flip, with no separate points bar; the flip time uses the check-in format ("14:20 today", "14:20 yesterday"); "Live updates paused" shows only after the socket was open and dropped. Reason: one standings component; no stale-looking times; no false warning while the first connection opens.
  - 2026-12-07, W6-1: after a 404 the Yes/No buttons stay on the row; the export section is `segment_labels`, required like the other sections.
  - 2026-12-07, W6-3: the History row time gets the same one-line fix as You (seen on the emulator). Reason: same bug, and the demo shows History.
  - 2026-12-07, W6-5: this session pushes each branch and opens its PR in the merge order; Cristea merges each one on green CI.
  - 2026-12-07, final report: this session drafts Cristea's sections (detection algorithm, app architecture, evaluation, demo) after W6-4 and W6-5; Ionut's sections stay his.
- **Phone checks for Cristea:** only items you could not run here.
- **Surprises from the integration check:** field names, time zones, auth edges.

If the Android build or the Node tests cannot run on this machine, say so and list what you verified by reading the code.

## 5. Exit for Week 6

- `v1.0` is on GitHub Releases, signed with the release key by `release.yml`, and it signs in and checks in against production on both phones.
- `docs/evaluation.md` has the Week 6 section with precision, recall and F1 per class, device and placement, matching a pasted run.
- The Wall view shows a building's standings live and is part of the demo.
- The ground-truth label round trip works on production.
- `docs/demo.md` exists and was run once with Cristea before 2026-12-10.
- Every row of "Plan coverage" is done, or listed as waiting with its reason.
- Blocked items are listed, each with its question for Cristea.
- The phone checks are listed for Cristea to run. They are not claimed.
