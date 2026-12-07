# Finishing Week 5 (Cristea)

Written 2026-11-29, after PRs #111 to #116 merged into `main` (`02d130e`). The code for W5-0 and W5-2 to W5-8 is on `main`. Everything below was still open on 2026-12-07. Week 6 (`cristea/week_6/week_6_prompt.md`) ticks what it closes; the ESLint rule and the UI bugs are ticked when `fix/w6-polish` merges, and section 4 runs on `v1.0` in W6-5. The real-server items wait on Ionut's Week 5 deploy.

## 1. Right now

- [x] Check that CI on `main` is green after #116. Done 2026-12-07: `app` and `server` green on `main` at `05dd2df` and `a0604cb`. #116 was merged before its own CI run finished. Its resolved merge passed Jest locally (351 of 351, lint and typecheck clean). The Android and server suites passed on the integration branch, not on that exact commit.
- [ ] Ionut's after-merge review, since #112, #113 and #114 merged without it:
  - contract 0.11.0-draft (#112);
  - the remote check-in server half (#113): `pick`, the 24 h lock, migration `0010_checkin_pick`, `impossible_sequence` removed;
  - the `/config` use (#114). The notes for him are in `docs/evaluation.md`, "Tuning pass 2":
    - the window override bound is 200 s, because the phone's live window is 240 s;
    - ascent overrides outside 2 to 120 m change classification on the phone but not what is uploaded;
    - the app ignores `ClassifierConfig.version`.
- [ ] Ionut confirms the accessible-mode rules ("I can't use stairs" turns on landing scans on any phone) and the app's use of `DELETE /me` and `/me/export` (#116).
- [ ] Ionut deletes the stale comment in `server/migrations/versions/0008_w5_admin.py`, "re-chains this onto 0007 (remote check-in)". The check-in migration is `0010`, after `0009_w5_jobs`.
- [ ] Ask Ionut, as a question, whether a paused season should hold uploads (409 or 503 with `Retry-After`) instead of storing them as rejected `season_inactive`. The app's notice matches his current behaviour: "Climbs made now don't count until it resumes."

## 2. Code still to write

- [x] **Plan 9.3 read-back.** Not built (Cristea's decision, 2026-12-07): the server log of the phone's `GET /v1/config` is enough (Week 6, W6-5). W5-9 asks to read the stored threshold version back through a debug log line. Nothing logs it today: `ClassifierThresholdsStore` stores the JSON but keeps no version and logs nothing. Add one debug `Log.i` with `version` when `setClassifierThresholds` stores a body (keep `version` from the body), plus a JUnit test.
- [ ] **ESLint 10.** Dependabot #109 (npm group, 34 updates) was closed because ESLint 10 breaks `npm ci`: `@react-native/eslint-config` 0.88.1 does not accept it. Dependabot will offer it again. Either pin ESLint below 10 in `.github/dependabot.yml` (an `ignore` rule) or wait for a React Native ESLint config that supports it.
- [ ] **Small UI bugs already on `main` before Week 5**, seen on the emulator:
  - the recent-climb time wraps ("5:15 P / M") on You;
  - "1 steps" should be "1 step" (`app/src/history/ClimbStatus.tsx`);
  - the status bar overlaps scrolled content on You;
  - the debug-only `FloorSensorsDebug` strip covers the bottom of sign-in.

## 3. Decisions to take

- [x] **Privacy contact.** Decided 2026-12-07: the notice keeps the GitHub issues page for now; an e-mail may come later. The notice says "open an issue at https://github.com/AlexandruCL/FloorWars/issues". If the repository is public, people would be asking about their personal data in the open. Consider a private e-mail address before the pilot. Change it in `app/src/privacy/notice.ts` and `docs/privacy.md` together; a test keeps the two equal.
- [x] **Battery runs (Ionut's W5-9).** Decided 2026-12-07: the service toggle is not built. He asked whether a build with a service on/off toggle exists. It does not: `startLogging`/`stopLogging` only drive the trace logger. Decide whether to add one, and when the SM-S918B and SM-G985F are free.

## 4. After Ionut's Week 5 deploy (W5-1 and W5-9, real server)

Ionut's #110 says Week 4 is deployed. The VM firewall allows team IPs only.

- [ ] **W5-1, `finish_week_4.md` step 3:** `/healthz` 200, and `/v1/seasons`, `/v1/me/events` and `POST /v1/landing-scans` 401 from the laptop.
- [ ] **Step 4:** release APK built from `main` and installed on both phones. `DEV_SKIP_SIGN_IN` is now `false`, so sign in with a real university e-mail.
- [ ] **Step 5:** the two-phone notification runs and the Week 4 exit, with times. Write the surprises in `finish_week_4.md`.
- [ ] **Step 7:** tester guide and APK sent.
- [ ] **Remote check-in:**
  - pick a building away from the faculty and climb (or replay a trace on the emulator); the climb is verified and the standings move;
  - "Checked in, {h} h left" shows on Climb;
  - switching building within 24 h shows the locked line, then the 403 message "You switched building at {time}. You can switch again at {time}."
- [ ] **Plan 9.3:** Ionut changes one threshold in the `config` table, the phone's next sync stores it (needs the log line from section 2), and he reverts it.
- [ ] **Exit, on a real phone:** with a real session, one share card of each kind exports through the share sheet and opens as an image in another app:
  - **Share standings** (Building);
  - **Share my season** (You). On Prism it stays hidden, because Prism's `team_id: 0` matches no team;
  - **Share** on the flip banner and **Share this flip** on the Building replay. These need a real `building_flipped` event.
- [ ] **Season results and paused notice:** check them against the real server once Ionut ships the pause switch and season close. On Prism, "Results appear when the season closes." (404) was never shown.
- [ ] **On a release build:** the merged manifest has no location permission (`aapt dump permissions`). The test only reads the source manifest.

## 5. Docs (W5-9, branch `docs/w5-finish` from `main`)

- [x] README status rows for Week 5 (app) and the Week 4 backend row (2026-12-07, `docs/w6-finish`; the Week 4 backend row was already there).
- [x] Add the 2026-11-26 and 2026-11-29 decisions to "Decisions taken", dated. They are in `week_5_prompt.md` section 4.
- [x] `cristea/week_5/week_5_summary.md`.
- [x] `IMPLEMENTATION_PLAN.md`: what changed this week that the plan doesn't say yet:
  - contract 0.11.0-draft on top of Ionut's 0.10.0;
  - the 1 to 200 s window bound;
  - the paused-notice wording;
  - the export file deleted through `deleteCacheFile`.
- [x] Tick the boxes in `week_5_prompt.md` section 3 that were verified. Their records are in the PR descriptions of #112 to #116.

## Done this week, for reference

- Every Week 5 PR's CI was green before merging, except #116 (see section 1).
- Merged branch checks:
  - Android: `./gradlew test ktlintCheck --rerun-tasks`, 119 JUnit tests passed.
  - App: Jest, 351 tests passed.
  - Server: pytest 866 passed; ruff and mypy clean.
- Break checks: each guarded rule broken once, its tests failed, then reverted: the switch lock, one threshold default, `season_state`, the expired-token redirect, the accessible-mode check, `clearPending`.
- Emulator click-through against Prism, recorded in each PR description, including two device checks:
  - the share card captures with its fonts and drawing;
  - the export file is deleted from the cache after sharing.
- Dependabot #105 to #108 merged; #109 closed.
