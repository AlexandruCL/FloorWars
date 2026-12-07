# Week 5 summary (Cristea, app side)

Goal from the plan: feature complete, operable. Built 2026-11-26 to 2026-11-29 and merged on 2026-11-29 (#111 to #116, `main` at `02d130e`). Tested against the Prism mock, Jest, JUnit and pytest. Written on 2026-12-07 (Week 6, W6-4); the real-server and phone checks moved into Week 6 (`cristea/week_6/week_6_prompt.md`, W6-5).

## What was built

| Item | PR, branch | What it does |
|---|---|---|
| W5-0 | #112 `feat/w5-contract` | Contract 0.11.0-draft on Ionut's 0.10.0-draft (#97): `pick` check-in, 24 h check-ins, the building-switch lock (403 `building-locked`, required `Checkin.switch_locked_until`), `building-unknown`, optional `min_ascent_m` and `max_ascent_m`. Generated client updated |
| W5-2 | #113 `feat/remote-checkin` | Remote check-in end to end. Server: `checkin_by_pick`, 24 h `checkin_ttl_s` and `building_switch_cooldown_s`, migration `0010_checkin_pick`, `impossible_sequence` removed. App: pick and confirm sheets on Climb, Check-in and Building, "Checked in, {h} h left", the locked line from the stored `switch_locked_until`, the `building-locked` message. Location removed (library, both permissions, the copy) |
| W5-3 | #114 `feat/w5-tuning` | `ClassifierThresholds` holds every classifier and scoring constant with the old values as defaults; `GET /config` overrides them within inclusive bounds (window 1 to 200 s), stored by `setClassifierThresholds`, fetched at start and in the 15-minute sync job. Tuning pass 2: precision and recall 1.00 per class, no default changed (`docs/evaluation.md`) |
| W5-4 | #115 `feat/w5-share` | Three 9:16 share cards (standings, my season, the flip) captured with `react-native-view-shot` 6.2.1 and shared through `react-native-share`; the PNG is deleted afterwards |
| W5-5 | #115 `feat/w5-share` | Season results from `GET /seasons/{id}/results` with "You finished {rank}, {points} points"; one paused state from `Season.paused` and `season_state`, with the notice on Climb, Buildings, Building and Ranks |
| W5-6 | #116 `feat/w5-account` | Offline and error states on every screen, one wording per case; an expired session goes back to sign-in with "Your session ended. Sign in again." |
| W5-7 | #116 `feat/w5-account` | "I can't use stairs" on You turns on landing scans on any phone; the How it works elevator sentence rewritten |
| W5-8 | #116 `feat/w5-account` | Privacy notice (`docs/privacy.md` and a Privacy screen), **Export my data** with the file deleted through the new native `deleteCacheFile`, **Delete my account** with a confirm sheet, `DEV_SKIP_SIGN_IN = false` |

New package, approved 2026-11-26: `react-native-view-shot` 6.2.1.

## Verification

From the PR descriptions and `finish_week_5.md`, "Done this week":

| Check | Result |
|---|---|
| Merged branch, Android | `./gradlew test ktlintCheck --rerun-tasks`: 119 JUnit tests passed |
| Merged branch, Jest | 351 tests passed; lint and typecheck clean |
| Merged branch, server | pytest 866 passed; ruff and mypy clean |
| Break checks | the switch lock (4 tests fail), one threshold default (5 fail), `season_state` (2 fail), the expired-token redirect, the accessible-mode check, `clearPending`: each broken once, its tests failed, reverted |
| CI | green on every Week 5 PR before merging, except #116, merged before its own run finished |

Emulator click-through against Prism on 2026-11-29, recorded in each PR description: the pick and confirm sheets and the `POST /checkins` 201, the camera-denied line, the share sheet with the standings card and no PNG left in the cache, the season results screen, the paused notice, the privacy notice, the export file shared and then deleted, delete with the server down and up.

Not reachable on Prism and still open: the "Checked in, {h} h left" and locked lines and the 403 (Prism returns an expired check-in and never a 403), **Share my season** (Prism's `team_id: 0` matches no team), the flip card (Prism sends no `building_flipped`), and "Results appear when the season closes." (404).

## Open after Week 5

Every box in `finish_week_5.md` was still open on 2026-12-07. Week 6 takes them over: the four UI bugs and the Dependabot ESLint rule (W6-3), these docs (W6-4), and the real-server checks on `v1.0` (W6-5). Not built, by Cristea's decision of 2026-12-07: the threshold-version `Log.i`, the battery-run service toggle, and a private privacy contact.

## Decisions

All decisions of the week, with dates and reasons, are in section 4 of `week_5_prompt.md` and in the README's "Decisions taken".
