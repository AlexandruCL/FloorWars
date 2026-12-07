# Prompt: Cristea's Week 5 implementation (FloorWars)

**Status: prompt completed and checked against `IMPLEMENTATION_PLAN.md` on 2026-11-26. Implementation not started.**

You are implementing Cristea's part of Week 5 in `D:\FloorWars`. Work in one session, on feature branches from `main`. Follow the checklist in section 3 in order, except where a step says it can run in parallel. Tick each box only after its verification command has run and passed.

Goal from the plan: *feature complete and operable.*

Exit from the plan: *an admin can create a season and a building from the panel without SQL; Grafana shows live metrics; a share card exports from a real session; one backup restore proven.*

## 0. Ground rules

- **Cristea takes every decision. You may not guess.** If this prompt, the plan, the contract, a recorded answer from Cristea or the existing code does not settle a choice, stop that item and ask Cristea with `Skill("grilling")` (the grill-me skill). Your recommendation goes with the question, and nothing uses it until Cristea answers. Look up facts yourself. Carry on with items that do not depend on the answer.
- **This prompt follows `IMPLEMENTATION_PLAN.md`.** If you find a difference between them, or between the plan and the contract, stop that item and ask Cristea. An answer that changes the plan goes into the plan in the same PR (docs rule, section 9.3).
- **Read only the docs in section 2.** Do not read the rest of `IMPLEMENTATION_PLAN.md`, Ionut's `/server` source code, or the plan for later weeks. The server is described by the contract and `server/README.md`; that is enough. One exception: `w5-checkin` reads and edits the server files that `cristea/week_5/remote_checkin.md` names, and only those (Cristea's decision, 2026-11-26). If you need something outside the list, say which file and why before opening it.
- Codebase questions: `graphify-out/` exists, so run `graphify query "<question>" --budget 1500` (or `graphify path`, `graphify explain`) before reading files. Read files only for the lines you need.
- Contract first. Do not edit `contracts/openapi.yaml`, except in W5-0's contract commit (0.11.0-draft on top of Ionut's 0.10.0-draft, changed 2026-11-29), which Cristea decided and Ionut reviews. Any other contract change is a PR reviewed by Ionut. If the contract blocks you, write the question under "Blocked" in section 4 and go on with other items.
- Do not edit `app/src/api/schema.ts` by hand. Regenerate it with `npm run generate:api` in `app/` (the `api-client-regen` skill).
- Do not install a new dependency without Cristea's approval. Name the candidates, their licence and last release date, and wait for the answer. Approved by Cristea (2026-11-26):
  - `react-native-view-shot` 6.2.1, runtime, W5-4 (MIT, released 2026-10-24, peer `react-native >= 0.80`). Not 6.3.0 (released 2026-11-24, younger than 14 days).
  - The share sheet uses the installed `react-native-share` 12.3.1. Nothing else is added.
  - Removed by Cristea's decision (2026-11-26), W5-2: `@react-native-community/geolocation` 3.4.0.
- Do not commit real sensor recordings. Read the header of each CSV before any commit (`docs/trace_format.md`).
- Do not log or store coordinates, and do not send anything beyond what the contract asks for (plan section 8, data minimisation). After W5-2 the app uses no location at all. Share cards carry no e-mail, user id or device id.
- Branches, one PR each into `main`, merged with "Create a merge commit" (not squash, not rebase), in this order (Cristea's decision, 2026-11-26):
  1. `docs/w5-prompt` (this prompt, the plan updates), from `main`.
  2. `feat/w5-contract` (W5-0 contract commit, 0.11.0-draft), from `main` after Ionut's Week 5 PRs #97 to #102 merged (changed 2026-11-29). Ionut reviews.
  3. `feat/remote-checkin` (W5-2, server and app), from `feat/w5-contract`. Ionut reviews.
  4. `feat/w5-tuning` (W5-3), from `feat/w5-contract`. Ionut reviews the `/config` use.
  5. `feat/w5-share` (W5-4, W5-5), from `feat/w5-contract`.
  6. `feat/w5-account` (W5-6, W5-7, W5-8), from `feat/w5-contract`.
  7. `docs/w5-finish` (W5-9 docs), from `main` after the others merge.
  Each later branch rebases on the earlier ones as they merge and resolves conflicts. Do not run `git checkout` on `main` in a way that loses uncommitted work. Push and open PRs only when Cristea says.
- **Server state, checked 2026-11-26:** `https://api.floorwars.me` did not answer from this laptop: `/healthz`, `/openapi.json`, `/v1/seasons`, `/v1/config` and `/v1/me/export` each timed out after 10 s. The VM firewall allows team IPs only, so this may be the laptop's network. On `origin/main`, Ionut's Week 4 server work is merged (#82 to #92, 2026-11-20); whether it is deployed is unknown. Not on `main` at all: `GET /v1/config`, `GET /v1/me/export`, `DELETE /v1/me` (in the contract since 0.1.0, no route in `server/app/api/v1/`), the season pause switch, season results, the `pick` check-in. All Week 5 app work is built and tested against the Prism mock (`npm run mock:api`, port 4010), Jest fakes and JUnit. The remote check-in server half is tested with `pytest` against local PostGIS and Valkey containers (`server/README.md`). The switch to the real server is W5-1, after Ionut deploys.
- UI work loads the impeccable skills (`impeccable:*`, enabled in `.claude/settings.json`) **and** the taste skill (`taste-skill:taste-skill`) before any screen code, and follows `DESIGN.md` (Cristea's decision, 2026-11-26). Copy rules: `DESIGN.md` section 12, English only.
- Before you claim any item done, run its verification command and paste the summary line into your report. No claim without output.
- If a root cause is unclear for a failing test, find the cause first, then fix. Do not patch around a symptom.

## 1. Current state (checked 2026-11-26)

- **Git:** `main` at `8a58995` ("Merge pull request #95 from AlexandruCL/feat/redesign"), clean, level with `origin/main`. No open PRs. No worktrees besides `D:/FloorWars`. The Week 4 worktrees are gone.
- **Week 4, Cristea:** all eight PRs merged (#73 to #80, 2026-11-18). Still open in `cristea/week_4/finish_week_4.md`: step 2 (`DEV_SKIP_SIGN_IN` is still `true`), step 3 (real-server switch), step 4 (release APK), step 5 (phone checks), step 7 (tester guide). W5-1 and W5-8 carry these.
- **Week 4, Ionut:** merged on `main` 2026-11-20: contract 0.9.0-draft (#82), `GET /seasons`, `/me/segments`, `/me/season-stats` with landmarks (#83), `POST /landing-scans` (#84), anti-cheat v2 flags (#86), `GET /me/events` and `WS /ws` with Valkey fan-out (#88), landing-scan points in season stats (#91). README row "Backend, week 4" still says "not merged or deployed" (out of date for the merge).
- **Redesign:** `DESIGN.md` merged and built in #93 to #95 (2026-11-26). Bottom tabs Climb (`HomeScreen.tsx`), Buildings, Ranks, You; stack screens Building, History, Check-in, How it works (`OnboardingScreen.tsx`), Landing scan, Sensor logger. `DESIGN.md` section 10 "Check-in" already describes the Week 5 pick and confirm sheets and the locked lines; "Before Week 5 ships" lists what the redesign kept from the old rules (90 minutes, no lock, the location button). Not yet seen on a device: lit windows with real points, the flip replay, flip banner and standings reorder.
- **Contract:** `contracts/openapi.yaml` is 0.9.0-draft. This week touches: `POST /checkins` (`CheckinRequest` = `QrCheckinRequest` | `GeofenceCheckinRequest`, `Checkin.method` enum `qr, geofence`, "valid for 90 minutes", one generic 403), `GET /seasons`, `GET /seasons/active` (`Season`: `id`, `starts_at`, `ends_at`), `GET /config` (`ClassifierConfig`, 8 required threshold fields, `additionalProperties: true`), `GET /me/export` (opaque object, "Shape to be agreed"), `DELETE /me` (204), `WS /ws` (`SeasonStateEvent` with `paused`, `ends_at`).
- **Contract gaps found 2026-11-26** (W5-0 fixes them in 0.10.0-draft): no `pick` method or 403 `building-locked`; no switch-lock time on `Checkin`; no paused state on `Season` (only the WS event carries it, so the app does not know it at start); no season results endpoint; `ClassifierConfig` examples differ from the Kotlin values (`elevator_vert_speed_min_mps` 1.0 against Kotlin 0.5, `stairs_steps_per_m_max` 8 against Kotlin and server 10) and lack the ascent bounds.
- **What exists that this week builds on (reuse, do not duplicate):**
  - `app/src/ui/parts.tsx`: `colors`, `fonts`, `type`, `Screen`, `Heading`, `Body`, `ErrorText`, `Button`, `Row`, `RowGroup`, `TeamTag`, `Segmented`, `Sheet` (an RN `Modal`), `Notice`. `app/src/ui/tone.ts`, `Pictogram.tsx`.
  - `app/src/data/useRead.tsx`: `useRead`, `ReadState` (loading, failure, stale copy), `failureOf`, `MESSAGES.offline` and `MESSAGES.error`, `pullToRefresh`, `clock`, `clearReadCache`.
  - `app/src/standings/BuildingDrawing.tsx`, `facade.ts`, `fight.ts`: the building drawing and the fight line. Share cards reuse them.
  - `app/src/realtime/useGameEvents.ts`, `FlipBanner.tsx`, `realtime.ts`: game events, including `season_state`.
  - `app/src/checkin/state.ts` (`Method`, `ErrorKind`), `active.ts`, `deps.ts`, `deviceLibs.tsx` (camera and location libraries), `qr.ts`. `app/src/screens/CheckinScreen.tsx`.
  - `app/src/auth/session.ts`: `endSession`, `setOnSessionEnded`, the token store. `app/src/auth/logout.ts`, `errors.ts`.
  - `app/src/api/client.ts`: generated client, token refresh, `HEADERS_TIMEOUT_MS` 10 s, `BODY_TIMEOUT_MS` 20 s, `API_BASE_URL`.
  - `app/src/landing/landingScan.ts`: `hasBarometer`, `LANDING_SCAN_COOLDOWN_MS` (10 minutes), `submitLandingScan`. `LandingScanScreen.tsx`.
  - `app/src/history/reasons.ts`: approved rejection sentences ("Never shames elevator use", 2026-11-17).
  - `app/src/screens/YouScreen.tsx`: settings rows, "For testers", sign out. `DESIGN.md` section 10 "You" reserves the settings group for the privacy rows.
  - `app/src/sync/syncWorker.ts`, `triggers.ts`: the 15-minute job (W5-3 adds the `/config` fetch here).
  - `app/src/native/NativeFloorSensors.ts`: the TurboModule spec (W5-2 extends the active check-in, W5-3 adds the thresholds method).
  - Kotlin classifier constants: `classifier/Classifier.kt` (`MIN_STAIRS_SPEED_MPS` 0.1, `MAX_STAIRS_SPEED_MPS` 0.9, `MIN_STAIRS_WINDOW_S` 5, `MAX_STAIRS_WINDOW_S` 180, `MIN_ELEVATOR_SPEED_MPS` 0.5, `MAX_ELEVATOR_STEPS_PER_M` 1.0, `CLASSIFIER_VERSION` `rules-1`) and `classifier/StepScoring.kt` (`ScoringThresholds`: steps per metre 4 to 10, ascent 2 to 120 m). Used by `detection/SegmentDetector.kt`.
  - `app/src/config/devFlags.ts`: `DEV_SKIP_SIGN_IN = true`, `DEV_FORCE_NO_BAROMETER = false`.
- **Does not exist yet:** share cards (W5-4), season results screen and paused notice (W5-5), privacy notice, export and delete (W5-8), the accessible-mode setting (W5-7), `ClassifierThresholds` and the `/config` override (W5-3), the `pick` check-in (W5-2), `docs/privacy.md` (W5-8).
- **Installed (app/package.json):** RN 0.88.0, React 19.3.0, `@react-navigation/*` 7 (bottom tabs, native stack), `react-native-svg` 15.16.0, `react-native-reanimated` 4.7.1, `react-native-worklets` 0.13.1, `react-native-share` 12.3.1, `react-native-vision-camera` 5.2.4 with the barcode scanner, `react-native-keychain` 10.0.0, `@react-native-community/geolocation` 3.4.0 (removed in W5-2). Tests: Jest 29.7, `@testing-library/react-native` 14.1.0.
- **CI that must stay green:** `.github/workflows/app.yml` (ktlint, Android unit tests with the trace-replay gate, lint, typecheck, Jest, generated client matches the contract) and `.github/workflows/server.yml` (OpenAPI validation, ruff, mypy, pytest with PostGIS and Valkey).
- **Devices and data:** SM-S918B and SM-G985F (`docs/devices.md`). 21 real traces plus `labels.csv` in `traces/`, 24 synthetic traces plus their labels in `fixtures/synthetic/`. Emulator AVD `floorwars_api36` (not `cityconquest`); Metro on port 8088, because Docker holds 8081.
- **Carried over from Week 4:** see W5-1 and W5-8. Not carried: the Week 3 service-survival numbers (Cristea's decision in Week 4).

## 2. Documents to read (and only these)

| Doc | Which part | Needed for |
|---|---|---|
| `IMPLEMENTATION_PLAN.md` | Section 10, "Week 5" (Cristea and exit lines only) | All |
| `IMPLEMENTATION_PLAN.md` | Section 9.2 (working rules) and 9.3 (Week 5 rows) | W5-9 |
| `IMPLEMENTATION_PLAN.md` | Section 3.3 (sensor fusion thresholds) | W5-3 |
| `IMPLEMENTATION_PLAN.md` | Section 8 (security and privacy) | W5-8 |
| `IMPLEMENTATION_PLAN.md` | Sections 1, 2, 3, 5, 6 and 15.4, only the lines that say 90 minutes or "QR or geofence" | W5-2 |
| `.github/workflows/app.yml` | Whole file | All (CI must stay green) |
| `.github/workflows/server.yml` | Whole file | W5-0, W5-2 |
| `DESIGN.md` | Sections 5 to 13; section 10 "Check-in", "Climb", "Building", "You" | W5-2, W5-4 to W5-8 |
| `cristea/week_5/remote_checkin.md` | Whole file | W5-2 |
| `cristea/week_4/finish_week_4.md` | Steps 2 to 7 | W5-1, W5-8 |
| `server/README.md` | "Test and lint", "Docker and CI", "Database and migrations" | W5-2 |
| `contracts/openapi.yaml` | Paths `/checkins`, `/seasons`, `/seasons/active`, `/seasons/{id}/results` (after W5-0), `/config`, `/me/export`, `/me`, `/me/season-stats`, `/buildings`, `/buildings/{id}/standings`, `/ws`; schemas `CheckinRequest` and its variants, `Checkin`, `Season`, `SeasonResults` (after W5-0), `ClassifierConfig`, `SeasonStateEvent`, `BuildingStandings`, `TeamStanding`, `SeasonStats`, `Problem` | All |
| `contracts/prism/README.md` | Whole file | All app items |
| `docs/evaluation.md` | Tuning pass 1 section | W5-3 |
| `docs/trace_format.md` | Header section | W5-3 |

Do not read earlier weeks' files in `cristea/` in full. W5-1 and W5-8 need `cristea/week_4/finish_week_4.md` steps 2 to 7, named above.

## 3. Checklist

### Plan coverage

| Plan line (section 10, Week 5; section 9.3) | Item |
|---|---|
| Share cards (9:16): building standings, personal stats, "building flipped" moment, `react-native-view-shot`, Android share sheet, reuses the standings component | W5-4 |
| Season results screen and a "season paused" banner when the server switch is on | W5-5 (contract part in W5-0) |
| Offline and error states everywhere: no network, expired token, 5xx, camera denied, missing sensor | W5-6 |
| Accessible contribution mode behind a flag and non-shaming elevator wording (agree rules with Ionut) | W5-7 |
| GDPR: in-app privacy notice, export my data, delete my account, under-18 gate | W5-8 |
| Remote check-in (`pick`, 24 h check-ins, 24 h switch lock, QR stays, geofence button goes, `impossible_sequence` goes, contract reviewed by Ionut, plan lines updated) | W5-0 (contract), W5-2 |
| Classifier tuning pass 2; thresholds in a structure the server `config` table overrides via `GET /v1/config` | W5-0 (contract examples), W5-3 |
| Contract 0.10.0-draft (added 2026-11-26; Ionut's #97 plus Cristea's 0.11.0-draft, 2026-11-29) | W5-0 |
| Week 4 finish (carried over 2026-11-26): real-server switch, two-phone checks, tester APK; `DEV_SKIP_SIGN_IN` set to `false` | W5-1, W5-8 |
| 9.3 "Any week": contract change, `openapi.yaml` PR approved | W5-0, W5-9 |
| 9.3 "Weeks 5 and 6": threshold tuning loop, new thresholds live through `GET /v1/config` without a deploy | W5-3, W5-9 |
| Exit: a share card exports from a real session (the admin panel, Grafana and backup parts are Ionut's) | W5-4, W5-9 |

Dependencies: W5-0 first (preflight, then the contract commit, then the worktrees from `feat/w5-contract`). W5-2, W5-3, W5-4 with W5-5, and W5-6 to W5-8 run in parallel, one agent each. W5-1 waits for Ionut's deploy and is Cristea's. W5-9 last.

There is no separate seam commit: the agents share only the generated client, which W5-0's contract commit fixes. Two native-module additions do not overlap: `w5-checkin` adds `switch_locked_until` to the active check-in, `w5-tuning` adds `setClassifierThresholds(json: string): void`. Each adds only its own lines to `NativeFloorSensors.ts`.

### 3.1 Subagents and worktrees

The work is delegated to project subagents in `.claude/agents/`. Each one owns the checklist items below. This session coordinates: it starts the agents with the Agent tool, puts their questions to Cristea, runs the checks, and does W5-0's contract commit and W5-9. It does not implement the delegated items itself.

| Agent | Items | Worktree | Model, effort |
|---|---|---|---|
| `w5-preflight` | W5-0 (all but the contract commit and the worktrees) | main checkout | haiku, low |
| `w5-checkin` | W5-2 | `D:/FloorWars-w5/checkin` | opus, high |
| `w5-tuning` | W5-3 | `D:/FloorWars-w5/tuning` | opus, high |
| `w5-share` | W5-4, W5-5 | `D:/FloorWars-w5/share` | sonnet, medium |
| `w5-account` | W5-6, W5-7, W5-8 | `D:/FloorWars-w5/account` | sonnet, medium |

(Cristea's decision, 2026-11-26.)

Order:

1. Start `w5-preflight` first. Wait for its report.
2. This session writes the contract commit on `feat/w5-contract` (W5-0) and regenerates the client. Then it creates the four worktrees from `feat/w5-contract`.
3. `w5-checkin`, `w5-tuning`, `w5-share` and `w5-account` run in parallel, each in its own worktree.
4. W5-9 and the phone checks are done in this session, after all agents report. W5-1 runs whenever Ionut deploys.

Rules for this session:

- Start each agent with the Agent tool. Give it the item IDs and its worktree path in the prompt. Its own `.claude/agents/<name>.md` holds its scope, documents and rules.
- Re-run each item's verify command yourself, forced and not cached (`--rerun-tasks`, `--no-cache`), before you tick its box, and check that the tests fail when the rule they guard is broken. Agent reports are evidence, not proof.
- Agents cannot ask Cristea. When an agent lists a Blocked question, ask Cristea with `Skill("grilling")`, record the answer in section 4, and send it back to the agent. The other items carry on meanwhile.
- Worktrees need the project skills and agents copied in, because `.claude/` is gitignored. They also need `npm ci` in `app/`, because `node_modules` is not shared and the Android build reads it too. `w5-checkin` also needs the server venv (`uv sync --frozen` in `server/`).
- UI items (W5-2, W5-4 to W5-8) load `impeccable:impeccable` and `taste-skill:taste-skill` and follow `DESIGN.md`. A UI agent that cannot load them finishes the logic and tests, stops the screen work and reports.
- Files that two agents both edit, merged in the order checkin, tuning, share, account; the later branch rebases and resolves:
  - `app/src/screens/HomeScreen.tsx` (Climb): checkin (check-in line, pick, locked line), share (paused notice), account (error notices, accessible-mode scan entry).
  - `app/src/screens/BuildingScreen.tsx`: checkin (action bar), share (Share standings, Share on the flip replay, paused notice).
  - `app/src/screens/YouScreen.tsx`: share (Share my season, season results row), account (privacy rows, accessible-mode setting).
  - `app/src/screens/CheckinScreen.tsx`, `OnboardingScreen.tsx`: checkin (location removed), account (camera-denied and elevator wording).
  - `app/src/native/NativeFloorSensors.ts`: checkin and tuning, separate lines.
  - `app/src/navigation/RootNavigator.tsx`, `types.ts`: share (SeasonResults), account (Privacy).
  - `app/package.json`, `package-lock.json`: checkin removes geolocation, share adds view-shot. Resolve by regenerating the lock with `npm install` after the rebase.
- If the Agent tool does not list these agents, restart the session. Project agents load when a session starts.
- Section 2 applies to the agents too. They read only the documents their agent file names.

Commands (also the reference for the paths):

```
# this session, W5-0:
git worktree add D:/FloorWars-w5/contract -b feat/w5-contract origin/contract/w5-server
# after the contract commit:
git worktree add D:/FloorWars-w5/checkin -b feat/remote-checkin  feat/w5-contract
git worktree add D:/FloorWars-w5/tuning  -b feat/w5-tuning       feat/w5-contract
git worktree add D:/FloorWars-w5/share   -b feat/w5-share        feat/w5-contract
git worktree add D:/FloorWars-w5/account -b feat/w5-account      feat/w5-contract
# for each worktree:
mkdir -p <worktree>/.claude && cp -r D:/FloorWars/.claude/skills D:/FloorWars/.claude/agents D:/FloorWars/.claude/settings.json <worktree>/.claude/
cd <worktree>/app && npm ci
# checkin only:
cd D:/FloorWars-w5/checkin/server && uv sync --frozen
```

Do not run `git checkout` in `D:\FloorWars`. Check `git worktree list` after each addition.

Ticked on 2026-12-07 (Week 6, W6-4) from the PR descriptions of #112 to #116 and `cristea/week_5/finish_week_5.md`. A box stays open when no PR description records it (the preflight records, most test lists, the W5-2 states, the W5-6 audit table), and the real-server and phone items stay open until Cristea or Ionut runs them.

### W5-0 Preflight and contract 0.11.0-draft (first)

*Delegate: `w5-preflight`, except the contract commit and the worktrees, which this session does.*

- [ ] `git status` and `git branch --show-current`. Confirm `main` is up to date with `origin/main`. List any local changes; do not touch them.
- [ ] Baseline, before any change, and record the summary lines: `cd app/android && ./gradlew test ktlintCheck` and `cd app && npm run lint && npm run typecheck && npm test`.
- [ ] `curl.exe -i https://api.floorwars.me/healthz`, and the status without a token of `GET /v1/seasons`, `GET /v1/config`, `GET /v1/me/export`, `DELETE /v1/me`, `GET /v1/me/events`, `POST /v1/landing-scans`. 401 means the route exists, 404 that it does not, `000` a timeout. Record each with the date.
- [x] Contract commit on `feat/w5-contract` (this session; Cristea's decisions, 2026-11-26). **Changed 2026-11-29 (section 4):** the branch starts from `origin/contract/w5-server` (Ionut's 0.10.0-draft, PR #97), the version is `0.11.0-draft`, and only the `pick`, 24 h, `switch_locked_until`, `building-locked` and ascent-bound parts below are added; `Season.paused`, the results endpoint and the example values are already in #97 as Ionut wrote them. Changelog entry dated the day of the commit:
  - `PickCheckinRequest` `{method: const pick, building_id: integer 1..2147483647}`, `additionalProperties: false`, added to the `CheckinRequest` `oneOf` and discriminator mapping. `CheckinRequest` and the `/checkins` summary say "QR, pick or geofence".
  - `Checkin.method` enum `[qr, geofence, pick]`. `valid_from` and `valid_until` descriptions say 24 hours. `/checkins` description: a check-in is valid for 24 hours; switching to a different building is refused for 24 hours after the last switch, for every method; checking in again to the same building is always allowed and renews the 24 hours.
  - `Checkin.switch_locked_until`: required, `date-time`, the time from which the user may check in to a different building (in the past when no lock applies).
  - `/checkins` 403 lists `urn:floorwars:problem:building-unknown` and `urn:floorwars:problem:building-locked`; the `building-locked` detail carries the unlock time.
  - `Season.paused`: optional boolean, absent means not paused. Description: set by the admin pause switch; the `season_state` event updates it live.
  - `GET /seasons/{id}/results` (`operationId` `getSeasonResults`, tag `teams`, `SeasonId` path parameter): 200 `SeasonResults`, 401, 404 when the season does not exist or is not closed yet, 422. `SeasonResults` `{season_id, closed_at (date-time), teams: [{team_id, rank, points, buildings_owned}], buildings: [{building_id, owner_team_id (integer or null)}], me: {rank (integer or null), points}}`, all fields required. Description: the snapshot written by the season close transaction (plan 10, Week 5, Ionut).
  - `ClassifierConfig.thresholds` examples: `elevator_vert_speed_min_mps` 0.5, `stairs_steps_per_m_max` 10. New optional `min_ascent_m` (example 2) and `max_ascent_m` (example 120). The eight required names stay.
  - Then `npm run generate:api` in `app/` and commit `app/src/api/schema.ts` in the same commit. `uvx --from openapi-spec-validator==0.9.0 openapi-spec-validator contracts/openapi.yaml` passes.
- [ ] Create the worktrees, copy `.claude` into each, run `npm ci` (and `uv sync --frozen` for checkin) (commands in section 3.1).
- Verify: `cd app && npm run typecheck && npm test -- apiContract` and the validator above. Paste the summary lines.
- Done when: both baselines are recorded, the server state is known, the contract commit is on `feat/w5-contract` with a regenerated client, and all four worktrees exist. Pre-existing failures are listed, not fixed silently.

### W5-1 Week 4 finish (Cristea's checks)

*Not delegated. Cristea's checks. Do not mark them done.* Runs when Ionut says his Week 4 server work is deployed.

- [ ] `cristea/week_4/finish_week_4.md` step 3: `/healthz` 200 and `/v1/seasons`, `/v1/me/events`, `POST /v1/landing-scans` 401 from the laptop.
- [ ] Step 4: release APK built from `main`, installed on the SM-S918B and the SM-G985F.
- [ ] Step 5: the two-phone notification runs and the Week 4 exit checks, with times, and the surprises written in that file.
- [ ] Step 7: tester guide and APK sent.
- Verify: the step 3 `curl.exe` lines; the rest is Cristea's record in `finish_week_4.md`.
- Done when: Cristea ticks steps 3, 4, 5 and 7 in `finish_week_4.md`. Step 2 is done by W5-8.

### W5-2 Remote check-in (server Python, app TypeScript and Kotlin)

*Delegate: `w5-checkin` (worktree `D:/FloorWars-w5/checkin`, branch `feat/remote-checkin`).* The spec is `cristea/week_5/remote_checkin.md`; every value in it is decided. Additions from 2026-11-26 below.

- [x] Server, exactly as the spec's "Server" section: `PickCheckinRequest` in `server/app/api/v1/checkins.py`, `checkin_by_pick` in `server/app/checkins/service.py` (403 `building-unknown`), the switch lock in `_record` with its query in `server/app/checkins/repository.py` (403 `urn:floorwars:problem:building-locked`, unlock time in the detail), `checkin_ttl_s` default 86400 and `building_switch_cooldown_s` default 86400 in `server/app/config.py`, a migration widening `ck_checkin_method` to `('qr', 'geofence', 'pick')` and the same in `server/app/db/models.py`, removal of `impossible_sequence` (`MAX_WALK_SPEED_MPS`, the literal in `rules.py`, `impossible_sequences` in `segments/repository.py`, its call in `segments/service.py`, its tests, its `server/README.md` line). No constraint on the `fraud_flag` rule column is narrowed.
- [x] Server, added 2026-11-26: every `Checkin` response carries `switch_locked_until` = the switch time from the lock query plus `building_switch_cooldown_s` (Cristea's decision, 2026-11-26). The server contract test for `/checkins` covers it.
- [ ] Server tests, as the spec's "Tests" list: `pick` 201 with method `pick` and a 24 h window; unknown building 403 `building-unknown`; switch inside 24 h 403 `building-locked` for `pick` and for `qr`; same building again allowed and renews; switch after 24 h allowed; a climb uploaded after a `pick` check-in is verified end to end; plus `switch_locked_until` correct after a switch and unchanged by a renewal.
- [ ] App: `Method = 'qr' | 'pick'` and an `ErrorKind` `locked` in `app/src/checkin/state.ts`; the active check-in stores `switch_locked_until` (native `ActiveCheckin` and `setActiveCheckin` gain the field).
- [x] App, `DESIGN.md` section 10 "Check-in", "Climb" and "Building", with their strings character for character: **Pick a building** opens a sheet with the Buildings rows; tapping one opens the confirm sheet ("Check in to {building}?", "Your climbs count here for 24 hours. You can't switch to another building until {time}.", **Check in here**, **Cancel**; same building: "Renew for 24 hours"); **Scan entrance code** keeps the camera flow; Climb's check-in line "Checked in, {h} h left" with **Switch building**, and while locked "You can switch at {time}"; Building's action bar as in section 10; 403 `building-locked`: "You switched building at {time}. You can switch again at {time}." Remove the "Before Week 5 ships" paragraph from `DESIGN.md` section 10 and the Week 5 deferral notes in section 14.
- [x] App: remove **Use my location**, the location code in `deviceLibs.tsx`, `@react-native-community/geolocation` from `package.json`, `ACCESS_COARSE_LOCATION` and `ACCESS_FINE_LOCATION` from `AndroidManifest.xml`, and the location line in How it works (Cristea's decision, 2026-11-26).
- [x] Plan: the 90-minute and "QR or geofence" lines in `IMPLEMENTATION_PLAN.md` sections 1, 2, 3, 5, 6 and the glossary, in the same PR (spec "Done when").
- [ ] App tests: `app/__tests__/checkin.test.tsx` and `app/__tests__/contract/samples.ts` updated; tapping a building submits `{method: 'pick', building_id}`; 403 `building-locked` shows the locked message with both times; the locked line shows from `switch_locked_until` without a request; renewal shows "Renew for 24 hours"; no location permission is requested anywhere (manifest test or grep in a test).
- [ ] States: loading (buildings list via `ReadState`), empty ("No buildings are set up for this season yet."), offline and 5xx (`MESSAGES.offline`, `MESSAGES.error`).
- Verify: `cd server && python -m pytest -q && python -m ruff check . && python -m ruff format --check . && python -m mypy app` with `FLOORWARS_TEST_DATABASE_URL` and `FLOORWARS_TEST_VALKEY_URL` set to local containers (`server/README.md`); `cd app && npm run lint && npm run typecheck && npm test`; `cd app/android && ./gradlew test ktlintCheck`; `npm run generate:api` then `git diff --exit-code app/src/api/schema.ts`. Paste the summary lines.
- Done when: all four pass; removing the switch-lock check makes the `building-locked` tests fail (break once, check, revert); on the emulator against the Prism mock: pick a building, see the confirm sheet, the check-in line and the locked line, recorded element by element in the PR description. The spec's emulator climb on a real server is part of W5-9.

### W5-3 Classifier tuning pass 2 and the `/config` override (Kotlin, TypeScript)

*Delegate: `w5-tuning` (worktree `D:/FloorWars-w5/tuning`, branch `feat/w5-tuning`).*

- [x] Kotlin: one `data class ClassifierThresholds` in `classifier/` holding every constant of `Classifier.kt` and `ScoringThresholds`, with defaults equal to today's values (Kotlin values win, Cristea's decision, 2026-11-26). `Classifier`, `StepScoring` and `SegmentDetector` read from an instance instead of the constants. `CLASSIFIER_VERSION` stays `rules-1`.
- [ ] Mapping from `ClassifierConfig.thresholds` to Kotlin: `stairs_vert_speed_min_mps` → `MIN_STAIRS_SPEED_MPS`, `stairs_vert_speed_max_mps` → `MAX_STAIRS_SPEED_MPS`, `elevator_vert_speed_min_mps` → `MIN_ELEVATOR_SPEED_MPS`, `stairs_steps_per_m_min` → `MIN_STEPS_PER_METRE`, `stairs_steps_per_m_max` → `MAX_STEPS_PER_METRE`, `elevator_steps_per_m_max` → `MAX_ELEVATOR_STEPS_PER_M`, `stairs_window_min_s` → `MIN_STAIRS_WINDOW_S`, `stairs_window_max_s` → `MAX_STAIRS_WINDOW_S`, `min_ascent_m` → `MIN_ASCENT_M`, `max_ascent_m` → `MAX_ASCENT_M`. `MAX_BLOW_WINDOW_S` and `MIN_SHAKE_FREE_ASCENT_M` follow their sources as today.
- [x] Override rules: a field that is missing, not a finite number, or outside its bounds keeps the default; a pair whose min would exceed its max after override keeps both defaults. Bounds are written as named constants next to the class (speeds 0 to 5 m/s, steps per metre 0 to 20, windows 1 to 600 s, ascent 0.5 to 500 m; Cristea's decision, 2026-11-26). Unknown fields are ignored.
- [x] Native method `setClassifierThresholds(json: string): void` stores the JSON in SharedPreferences and applies it to the running detector; the service reads it on start.
- [x] JS: `GET /config` at app start and in the 15-minute sync job (`app/src/sync/syncWorker.ts`), passing the body to `setClassifierThresholds`. A failed fetch keeps what is stored; nothing is shown to the user.
- [x] Tuning pass 2 on the 21 real traces (no new traces, Cristea's decision, 2026-11-26): replay all real and synthetic traces with the defaults, then with a config whose values equal the defaults; the confusion matrices must be identical. Record precision and recall per class in `docs/evaluation.md`, "Tuning pass 2", dated. No default value changes; if a trace is misclassified, stop and report it as Blocked with the threshold you would change.
- [ ] Tests (JUnit): defaults equal the old constants; each field overrides; missing, NaN, out-of-bounds and min > max fall back; unknown field ignored; persisted thresholds survive a service restart. Jest: the sync job calls `setClassifierThresholds` with the body, and a failed fetch does not call it.
- Verify: `cd app/android && ./gradlew test ktlintCheck --rerun-tasks` (includes the trace-replay gate); `cd app && npm run lint && npm run typecheck && npm test`. Paste the summary lines.
- Done when: both pass; the replay gate is green with defaults and with an equal override; changing one default in the class makes a defaults test fail (break once, check, revert); the 9.3 loop is proven on the real server in W5-9.

### W5-4 Share cards (TypeScript)

*Delegate: `w5-share` (worktree `D:/FloorWars-w5/share`, branch `feat/w5-share`).*

- [x] Install `react-native-view-shot` 6.2.1, exact version. Cards render off screen at 1080 x 1920 (9:16) and are captured as PNG, then sent with `react-native-share` (`Share.open`, `type: 'image/png'`). The temporary file is deleted after the share sheet closes.
- [x] Three cards (Cristea's decision, 2026-11-26), each with the FloorWars wordmark (`DESIGN.md` section 10 "Sign in") and the night palette, no e-mail, user id or device id:
  - **Share standings** on the Building screen: the building drawing (`BuildingDrawing`), the building name, the owner line, the top three teams with points and share.
  - **Share my season** on the You tab: the user's TeamTag, the floors (estimate) numeral, points and rank from `GET /me/season-stats`, the season line.
  - **Share** on the flip banner and on the Building screen's flip replay: the drawing in the new owner's colours, "{team} took {building}", the time.
- [ ] The cards reuse `BuildingDrawing`, `fight.ts` and `TeamTag`; no second drawing component.
- [x] States: the share buttons are hidden until the card's data has loaded; a failed capture shows the Notice "Couldn't make the card. Try again."; a cancelled share sheet shows nothing.
- [ ] Tests (RNTL): each card renders its fields from fixture data and contains no e-mail or user id; each button calls capture then `Share.open` with a PNG; a capture failure shows the notice; the worst cases of `DESIGN.md` section 13 (72-character building name, 0 points, 12 teams) render without throwing.
- Verify: `cd app && npm run lint && npm run typecheck && npm test`; `cd app/android && ./gradlew test ktlintCheck`. Paste the summary lines.
- Done when: both pass; on the emulator against the Prism mock each of the three cards opens the share sheet with an image, recorded element by element in the PR description. The exit's "share card from a real session" is W5-9.

### W5-5 Season results and the paused notice (TypeScript)

*Delegate: `w5-share` (same worktree).*

- [x] Season results stack screen from `GET /seasons/{id}/results`: the team ranking (rank, TeamTag, points, buildings owned), the final owner of each building (building name from `GET /buildings`, "Nobody owned it" for a null owner), and "You finished {rank}, {points} points" from `GET /me/season-stats?season_id={id}` (rank null: "You scored {points} points"; changed 2026-11-29, section 4). Reached from the Ranks season sheet for an ended season and from a "Season {id} results" row on You after the active season's `ends_at` (Cristea's decision, 2026-11-26).
- [ ] 404 on results: "Results appear when the season closes." Loading, offline and 5xx through `ReadState`.
- [x] Paused: `Season.paused` from `GET /seasons/active` (absent = false) and the `season_state` event from `useGameEvents` keep one in-memory paused state. While paused, a `Notice` at the top of Climb, Buildings, Building and Ranks: "The season is paused. Climbs made now don't count until it resumes." (changed 2026-11-29, section 4) Nothing is disabled (Cristea's decision, 2026-11-26).
- [ ] Tests: results render with a null owner and a null rank; 404 shows the closing line; the notice shows when `paused: true`, hides when absent, and flips on a `season_state` event in both directions.
- Verify: `cd app && npm run lint && npm run typecheck && npm test`. Paste the summary lines.
- Done when: it passes; removing the `season_state` handling makes a test fail (break once, check, revert); clicked through on the emulator against Prism with a pinned `paused: true` example, recorded in the PR description.

### W5-6 Offline and error states everywhere (TypeScript)

*Delegate: `w5-account` (worktree `D:/FloorWars-w5/account`, branch `feat/w5-account`).*

- [ ] Audit every screen in `app/src/screens/` against the five cases of the plan line, and write the table (screen × case → what it shows now, what it shows after) into the PR description (Cristea's decision, 2026-11-26: audit and fix all screens).
- [x] One wording per case, kept in one place next to `MESSAGES` in `app/src/data/useRead.tsx`:
  - No network: `MESSAGES.offline` (unchanged).
  - 5xx: `MESSAGES.error` (unchanged).
  - Expired token (refresh fails or answers 401): `endSession`, back to sign-in, with "Your session ended. Sign in again." on the sign-in screen.
  - Camera denied: the existing check-in camera-permission message, checked to offer **Open settings**.
  - Missing sensor: the Climb notices of `DESIGN.md` section 10 (no barometer, sensor service unreadable).
- [ ] Tests: each case on Climb, Building and Check-in (offline, 5xx, expired token → sign-in with the line, camera denied, no barometer).
- Verify: `cd app && npm run lint && npm run typecheck && npm test`. Paste the summary lines.
- Done when: it passes; the audit table has no "nothing shown" cell left; removing the expired-token redirect makes a test fail (break once, check, revert).

### W5-7 Accessible contribution mode and elevator wording (TypeScript)

*Delegate: `w5-account` (same worktree).*

- [x] A setting row on the You tab's settings group: "I can't use stairs", subtitle "Scan the sticker on a stair landing instead of climbing. Each scan counts for your team." (Cristea's decision, 2026-11-26). Stored on the phone in the same store as the onboarding flag (`app/src/auth/session.ts`); cleared by sign-out.
- [x] When on, the landing-scan path of Week 4 (`LandingScanScreen`, `landingScan.ts`) is offered on Climb as on a phone without a barometer, whether or not the phone has one. The app shows the `points` the server returns and computes none. No server change.
- [x] Elevator wording: find every user-facing string that mentions the elevator or lifts (`reasons.ts`, How it works, History, notices) and rewrite any that shames elevator use. Proposed rewrites go in the PR description, old and new side by side; Cristea approves them before merge, and Ionut confirms the mode's rules in the review.
- [ ] Tests: the setting persists and clears on sign-out; with the setting on and a barometer present, Climb offers **Scan stair sticker**; with it off, it does not.
- Verify: `cd app && npm run lint && npm run typecheck && npm test`. Paste the summary lines.
- Done when: it passes; forcing the setting's check to false makes the "offers the scan" test fail (break once, check, revert).

### W5-8 GDPR and the sign-in skip (TypeScript)

*Delegate: `w5-account` (same worktree).*

- [x] Privacy notice: `docs/privacy.md` drafted from plan section 8 (purpose, what is uploaded, what stays on the phone, retention 12 months for segments and the 30 and 365 days of plan 10 Week 5, export, deletion, no users under 18, contact), and the same text on a Privacy stack screen reached from a **Privacy notice** row on You and from the sign-in consent line. Cristea approves the text before merge (Cristea's decision, 2026-11-26).
- [x] **Export my data** row: `GET /me/export`, the body saved unchanged as `floorwars-export-{YYYY-MM-DD}.json` and offered through `react-native-share`; the file is deleted after the sheet closes. Errors through the W5-6 wording.
- [x] **Delete my account** danger row: a `Sheet` with "Delete your account?", "Your climbs, points and team membership are removed for good. Climbs not uploaded yet are lost.", danger button **Delete account**, text button **Cancel** (Cristea's decision, 2026-11-26). On 204: clear the outbox (`clearPending`), `clearRealtime`, `endSession`, sign-in screen. On failure: the sheet stays with the W5-6 wording; nothing local is cleared.
- [x] Under-18 gate: already done (sign-in checkbox "I am 18 or older" and the server's 403, Week 2). Add a test that **Send code** stays disabled without the checkbox, if none exists.
- [x] `DEV_SKIP_SIGN_IN = false` in `app/src/config/devFlags.ts`, and the tests that used the skip button updated (`finish_week_4.md` step 2, Cristea's decision, 2026-11-26).
- [ ] Tests: export saves the exact body; delete success clears local data in that order; delete failure clears nothing; the privacy screen renders the notice; no skip button on the sign-in screen.
- Verify: `cd app && npm run lint && npm run typecheck && npm test`. Paste the summary lines.
- Done when: it passes; removing `clearPending` from the delete path makes a test fail (break once, check, revert); clicked through on the emulator against Prism, recorded in the PR description.

Verify commands by area: Kotlin `cd app/android && ./gradlew test ktlintCheck`; TypeScript `cd app && npm run lint && npm run typecheck && npm test`; API client `npm run generate:api` in `app/`, then `git diff --exit-code app/src/api/schema.ts`; server `cd server && python -m pytest -q && python -m ruff check . && python -m mypy app`.

### W5-9 Integration and exit (last)

*Done in this session, not delegated. Runs after all tracks report.*

- [x] Merge all branches into a local throwaway branch `tmp/w5-integration` and run `cd app/android && ./gradlew test ktlintCheck --rerun-tasks`, `cd app && npm run lint && npm run typecheck && npm test -- --no-cache` and the server checks on it, so the tracks are proven together before any PR.
- [ ] Open one PR per branch into `main`, in the order of section 0, only when Cristea says. Rebase each on `main` after the previous one merges. Ionut reviews `feat/w5-contract`, `feat/remote-checkin` and `feat/w5-tuning`, and confirms the accessible-mode rules on `feat/w5-account`. Each PR says "tested against the Prism mock only" until the real-server checks below pass. CI must be green.
- [ ] 9.3 "Weeks 5 and 6", after Ionut deploys the `config` table and `GET /v1/config`: Ionut changes one threshold in the table, the phone's next sync stores it (read back through a debug log line of the stored version), and the change is reverted. Done when: new thresholds live through `GET /v1/config` without a deploy.
- [ ] Remote check-in on a real server (spec "Done when"): pick a building away from the faculty, climb (or replay a trace on the emulator), the climb is verified and the standings move; switching to another building within 24 h shows the locked message.
- [ ] Exit, on a real phone (not claimed until Cristea runs it): with a real session on the real server, one share card of each kind exports through the share sheet and opens as an image in another app. The admin panel, Grafana and backup parts of the exit line are Ionut's.
- [x] Update the README status rows for Week 5 (app and the Week 4 backend row), add this week's decisions to "Decisions taken", dated, write `cristea/week_5/week_5_summary.md` and `finish_week_5.md`, and update `IMPLEMENTATION_PLAN.md` for anything that changed from it this week (docs rule, section 9.3), on `docs/w5-finish`.
- [x] Remove the Week 5 worktrees and `tmp/w5-integration` after the merges.
- Done when: each PR's CI is green, every box above is ticked or listed as Cristea's or Ionut's, and the report lists the phone checks as Cristea's.

## 4. Report format

After each checklist item, post one line: `W5-n done | verify: <command> → <summary line> | commit: <sha>`. Agents post the same line in their reports. Copy them here after you have re-run the verify command. Keep these sections up to date in your final report:

- **Blocked:** items waiting on Cristea or Ionut, one line each: the question and your recommendation. Nothing uses a recommendation until Cristea answers. Expect at least: Ionut's review of contract 0.10.0-draft, remote check-in and the `/config` use; Ionut's Week 4 deploy (W5-1); Ionut's Week 5 deploy of `GET /v1/config`, `GET /v1/me/export`, `DELETE /v1/me`, the pause switch and season results (W5-9); Ionut's agreement on the accessible-mode rules; Cristea's approval of the privacy notice text and the elevator rewrites.
- **Decisions:** Cristea's answers only, one line each, with the date and the reason. You make no entries of your own here. Already decided (2026-11-26):
  - Week 4 finish steps and `DEV_SKIP_SIGN_IN = false` are part of Week 5 (W5-1, W5-8).
  - Cristea's session builds the remote check-in server half from the spec; Ionut reviews.
  - One contract PR, 0.10.0-draft, written by Cristea, reviewed by Ionut: `pick`, 24 h, `building-locked`, required `switch_locked_until` on `Checkin`, optional `Season.paused` (absent = false, so Ionut's contract tests stay green), `GET /seasons/{id}/results` with the shape in W5-0, `ClassifierConfig` examples at the Kotlin values plus the ascent bounds. The app saves `/me/export` as opaque JSON.
  - `react-native-view-shot` 6.2.1 approved (newest at least 14 days old); share via the installed `react-native-share`.
  - Accessible mode: the You-tab setting "I can't use stairs" turns on landing scans on any phone; no walking-step points; no server change.
  - GDPR: under-18 gate already done; notice in `docs/privacy.md` and in the app, text approved by Cristea; export through the share sheet; delete with a confirm sheet, no typing.
  - Tuning pass 2 on the 21 existing real traces; Kotlin values are the defaults; `/config` fetched at start and in the sync job; missing or out-of-bounds fields keep the default.
  - Offline and error states: audit and fix all screens, one wording per case.
  - Season results reached from the Ranks season sheet and a You row; paused shows a notice and disables nothing.
  - Three share-card entry points: Building, You, the flip banner and replay.
  - `/config` override bounds: speeds 0 to 5 m/s, steps per metre 0 to 20, windows 1 to 600 s, ascent 0.5 to 500 m.
  - Strings approved: "Couldn't make the card. Try again.", "Results appear when the season closes.", "You finished {rank}, {points} points", "You scored {points} points", "Nobody owned it", "Season {id} results", the accessible-mode row and subtitle, "Your session ended. Sign in again.", the delete sheet; export file `floorwars-export-{YYYY-MM-DD}.json`.
  - Location removed from the app: the library, both permissions, the copy.
  - Agents and models as in section 3.1; UI agents load the impeccable skills and the taste skill and follow `DESIGN.md`.
  - 2026-11-29, contract base: Ionut's 0.10.0-draft (PR #97, `contract/w5-server`) already holds `Season.paused`, `GET /seasons/{id}/results` (teams carry `code`, no `me`), `MyDataExport` and the `ClassifierConfig` examples. `feat/w5-contract` branches from `origin/contract/w5-server` and adds only Cristea's parts as 0.11.0-draft (`pick`, 24 h, `switch_locked_until`, 403 `building-locked`, `min_ascent_m`, `max_ascent_m`); it merges after #97. Reason: no duplicate contract work, one version number per change.
  - 2026-11-29, results screen: "You finished {rank}, {points} points" reads `GET /me/season-stats?season_id={id}`; `SeasonResults` stays Ionut's shape. Reason: no server change needed.
  - 2026-11-29, paused notice: "The season is paused. Climbs made now don't count until it resumes." replaces the earlier string, because Ionut's pause (his Q4) stores uploads as rejected `season_inactive`. Whether to hold uploads instead is Ionut's call (to raise on #99).
  - 2026-11-29, export: the body is still saved unchanged, not parsed, although `MyDataExport` is now a named schema.
  - 2026-11-29, merge order (agreed with Ionut): Ionut's Week 5 PRs merge first (#97 to #102 merged that day); Cristea's branches start from `main` after them. The remote check-in migration is `0010`, after `0009_w5_jobs`; removing `impossible_sequence` resolves conflicts with Ionut's changes in `segments/rules.py` and `service.py` and keeps his behaviour.
  - 2026-11-29, `ClassifierConfig` names: the eight names already in the contract stay; the app maps them to the Kotlin constants (W5-3 mapping). Cristea approved #97.
  - 2026-11-29, W5-8 export: the file is deleted through a new native `deleteCacheFile(path)` (app cache only), no new dependency; a 429 shows "You can export 3 times an hour. Try again later."; the parsed and re-stringified body is accepted as "unchanged".
  - 2026-11-29, W5-6: the Export row and the Delete sheet use "Can't reach the server. Check your connection and try again." and "Something went wrong. Try again." (nothing to pull there); "Open Settings" becomes "Open settings" on the check-in branch.
  - 2026-11-29, W5-7 and W5-8 text: the How it works elevator sentence "Taking the elevator is fine. FloorWars counts stair climbs. If you can't use stairs, turn on "I can't use stairs" on the You tab and scan the stair stickers instead." and the privacy notice are approved; the notice's contact is the GitHub issues page.
  - 2026-11-29, W5-4 and W5-5: the Building flip-replay button reads "Share this flip" (the banner keeps "Share"); a failed `Share.open` other than a cancel shows "Couldn't make the card. Try again."; the finish line uses the ordinal ("You finished 3rd, 412 points").
  - 2026-11-29, W5-3: override bounds are inclusive; the window bound is 1 to 200 s (the phone's live window is 240 s), not 1 to 600 s; the check-in expiry grace stays on the default window; ascent overrides outside 2 to 120 m and `ClassifierConfig.version` stay as built, noted for Ionut's review.
  - 2026-11-29, W5-2 copy: the location-free check-in strings are approved; a pick refused with `building-unknown` shows "This building is no longer in the game. Pick another one."; "Renew for 24 hours" is the confirm button on a same-building check-in; {time} reads "14:20 today" or "14:20 tomorrow"; "Open settings" and "Allow it in settings." are renamed on the check-in branch.
- **Phone checks for Cristea:** only items you could not run here.
- **Surprises from the integration check:** field names, time zones, auth edges.

If the Android build, the Node tests or the server tests cannot run on this machine, say so and list what you verified by reading the code.

## 5. Exit for Week 5

- A share card of each of the three kinds exports through the Android share sheet from a real session on the real server (Cristea's phone check).
- Remote check-in works end to end: `pick` check-in, a verified climb away from the faculty, the 24 h switch lock shown before and after a 403.
- Threshold overrides arrive through `GET /v1/config` without an app or server deploy, and the replay gate is green with the defaults.
- Season results and the paused notice render against the mock, and against the real server once Ionut ships them.
- Every screen handles no network, expired token, 5xx, camera denied and missing sensor with the agreed wording.
- The privacy notice, export and delete work; the sign-in skip is gone.
- Every row of "Plan coverage" is done, or listed as waiting with its reason.
- Blocked items are listed, each with its question for Cristea.
- The phone checks are listed for Cristea to run. They are not claimed.
