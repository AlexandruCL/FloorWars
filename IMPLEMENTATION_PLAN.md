# FloorWars: Project Reference and 6-Week Implementation Plan

This file is the single source of truth for the project. It replaces `Mobile_Project_Pitch_Ideas.pdf` (53 pages, deleted from the repo). Everything the PDF said about FloorWars, plus the shared engineering baseline it relied on, is here. When this file and the code disagree, fix one of them in the same PR.

Team: **Cristea** (Member A) and **Ionut** (Member B).
Client: **React Native**, Android first. The PDF assumed Kotlin and a team of 3 to 4. We changed the client technology and the team size, so the plan and the scope are ours; everything else comes from the PDF.
Plan length: 6 weeks. Week 1 starts the week of 19 October 2026.

Conventions used below:

- "PDF" marks a decision or number taken from the original pitch.
- "Ours" marks a decision we added or changed (React Native, 2-person split, proposed endpoints, thresholds to tune).
- Numbers marked "tune" are starting guesses. We fix them from labelled traces.

## Contents

1. Product
2. Game rules
3. Architecture
4. Tech stack and React Native decisions
5. Data model
6. API contract
7. Infrastructure and operations
8. Security and privacy
9. Team split and working rules
10. Six-week plan
11. Evaluation plan
12. Risks and mitigations
13. Launch, marketing, monetization
14. Presentation outline and academic angle
15. Appendix: original milestones, scope cuts, open decisions, glossary, sources

---

## 1. Product

### 1.1 Pitch

FloorWars: **Take the stairs, take the building.** A campus territory game in which every sensor-verified stair climb adds points to your faculty's claim on a real building.

### 1.2 Problem and niche

Students and office workers sit most of the day. In multi-storey faculty buildings the default is the elevator. Stair climbing is one of the cheapest health interventions, and organisations already run stair challenges (UBC "Pick Your Peak", UCL "Bentham Conquers Ben Nevis"). Those run on spreadsheets, honour-system logs, or posters. The best-known product, StepJockey, needed NFC smart signs installed on every staircase. Phones already hold a barometer that resolves a single floor, but no consumer product turns that signal into a social, place-based reason to take the stairs.

Niche: university students in multi-storey campuses. UPT (Politehnica University of Timisoara) has many faculty buildings, and each faculty has a strong identity. A later B2B extension targets office towers.

Why it is interesting technically: fusing a noisy pressure sensor with step detection, running reliably in the background under Android battery restrictions, and resisting cheating, all wrapped in a game loop students already understand (faculty rivalry).

### 1.3 Competitors and the gap

| Existing product | What it does | Gap FloorWars fills |
|---|---|---|
| StepJockey (UK, 2013) | NFC smart signs on office staircases show calories burned; the app records stair use for employer challenges. | Needs hardware on every staircase; no territory mechanic; aimed at HR departments, not students. |
| "Floors climbed" in Apple Health, Google Fit, Fitbit | Personal floor count from barometer plus motion. | Personal metric only; no building context, no teams, no verification against elevators or cheating. |
| Manual workplace and campus challenges (UBC, UCL, Vantage Fit guide) | Logs or trackers for climbing a "virtual mountain" over weeks. | Honour system, high organiser effort, no live competition. |
| Stair-themed mobile games (To The Highest Floor, Endless Climb) | Virtual stair-running arcade games. | No real-world movement at all. |

The gap: no product combines hardware-free, sensor-verified stair detection with a building-aware territory game and team rivalry.

### 1.4 Audience

Primary: undergraduates aged 19 to 24 at a multi-faculty technical university.

Persona: Ioana, 20, second-year student. Her classes are on the upper floors of her faculty building and she waits for the elevator between back-to-back lectures. She does not go to the gym regularly but feels she should move more. She spends her online time on Instagram and TikTok (faculty memes, "day in my life" student content), in her year group's Discord or WhatsApp, and follows the student organisation's page. She is competitive about her faculty in a light-hearted way. Her pain point: "taking the stairs" is good advice with no reward, no social proof, and no fun. FloorWars gives each climb a visible effect (her faculty's colour spreading across a building) and a reason to bring friends.

Behaviours the design relies on: short sessions between classes; strong group identity by faculty and year; content creation around campus life; response to weekly events and leaderboards.

### 1.5 Features

MVP (PDF, one semester; we deliver the subset marked in section 10):

- Sign-up with a one-time code sent to the university student e-mail domain. The domain check blocks outsiders and duplicate accounts. Then a choice of faculty team for the season.
- Building check-in by picking a building from a list, or by scanning the printed QR code at the building entrance (signed, rotating token). This sets the "current building" for 24 hours; switching to another building is locked for 24 hours after the last switch.
- Background climb detection in an Android foreground service: barometer at 10 to 25 Hz plus the hardware step detector; on-device segmentation into ascent windows; classification as stairs, elevator, or other.
- Building claims: each verified stair step adds points for your team in that building. The team with the most points in the rolling 7-day window owns the building. A building standings view shows each team's share in team colours, updated live over WebSocket. No floor numbers are shown or stored; the app does not need building floor data.
- Leaderboards for individuals, teams and buildings, plus season-long progress converted into landmarks ("your faculty climbed the Eiffel Tower 3.2 times").
- Shareable 9:16 cards generated on the device: building standings, personal stats, "building flipped" moments.
- Fallback for phones without a barometer: small QR stickers on stair landings ("scan at the stairs of building X") with rate limits.
- Admin panel (web, team-only) to draw building footprints, manage seasons, and review fraud flags. No floor counts or heights.
- Notification to a team that lost a building, delivered by our own channel (WebSocket from the sensing service, plus a polling fallback; no Firebase, see 7.2.1).

Stretch (PDF): iOS client (Core Motion altimeter and pedometer), "raids" (one-hour team events with double points), achievements, Play Integrity attestation, on-device ML classifier v2 trained on pilot data, office-tower "corporate mode" with private leagues.

Out of scope (PDF): indoor positioning of individual staircases, payments, chat, iOS in the MVP, wearables.

---

## 2. Game rules

| Rule | Value | Source |
|---|---|---|
| Season length | Two-week rounds. A one-week "Faculty Wars Week" season is used for the launch. | PDF |
| Teams | One team per user per season. Teams are faculties (codes such as AC, ETC, MEC) with a colour. | PDF |
| Building ownership | The team with the most points in that building over the rolling 7 days (by `started_at`) owns it; it is recomputed inside the claim transaction. `team_building_score` keeps season totals for standings history and leaderboards. Ties: the current owner keeps the building and a flip needs strictly more points; if nobody owns it or the owner is not among the tied top teams, the team that reached the tied total first wins. | PDF, adapted (ours) |
| Points | Per verified stair step. No reward for speed. Diminishing returns per hour. Elevator rides and flat walking score nothing. | PDF, adapted (ours) |
| Point values and the diminishing curve | Start at 1 point per verified step, halving after 300 steps in an hour (verified steps with `started_at` in the same UTC clock hour, so a verified climb's points do not depend on upload order), tune. | Ours |
| Floor-equivalent (display only) | 20 verified steps = 1 floor-equivalent, so a team with 200 steps in a building shows "10 floors". An estimate, about 6 steps per metre times a 3.3 m storey, tuned from real data. Never a real storey number, and no building floor data is used. Every screen that shows it says "floors (estimate)". | Ours |
| Check-in validity | 24 hours from check-in. Switching to another building is locked for 24 hours after the last switch; checking in again to the same building renews the 24 hours. Segments are attributed to the building of the active check-in. | Remote check-in, decided 2026-11-25 |
| Segment attribution | A segment needs an active check-in to count. It belongs to the check-in active when the climb started, even if it ends after `valid_until` or uploads after a new check-in. | PDF, edge cases ours |
| Per-user limits | At most 60 segment uploads per hour and at most 600 verified steps per 10 minutes, counted on both sides of `started_at` so upload order cannot bypass the cap. At most 200 rejected items per user and hour are stored (`REJECTED_STORED_PER_HOUR`); past that an item is still answered with its real reason but nothing is written. An honest late upload can still be rejected as `rate_limit`, and two phones recording one climb under different ids get `overlap`; neither is flagged (interim, README decisions, 2026-11-07). These double as anti-cheat signals. | PDF, adapted (ours) |
| Segment bounds | `steps` between 1 and 2000; `ascent_m` between 2.0 and 120.0; a segment counts only if its pressure change matches its steps (section 3.2). Rejected segments are stored with a reason. Besides the plausibility reasons, an item is rejected as `started_at_range` (older than 7 days or more than 5 minutes ahead), `season_inactive` (no season contains `started_at`), `no_team` (the user has no team in that season) or `overlap` (its time range overlaps a verified segment of the same user). | PDF, adapted (ours) |
| Age | Users under 18 are not accepted. | PDF |
| Accessibility | An accessible contribution mode (points for walking steps or for supporting actions). Copy never shames elevator use. | PDF mitigation, rules ours |
| Safety | Safety copy in onboarding. No speed rewards. Hourly caps. | PDF |
| Season close | One transaction snapshots final claims into a results table. | PDF Seasons close at `ends_at`; a late upload into a closed season is rejected `season_inactive`. |
| Season pause | A paused season rejects uploads (`season_inactive`) and landing scans (403), allows joins and check-ins, and freezes ownership. One exception: `DELETE /me` subtracts the user's points and recomputes owners at once, publishing any flip, because the flip follows from the data being gone, not from play. | Q4, 2026-11-29 |

---

## 3. Architecture

```
Android app (React Native + Kotlin native module)
  Sensor service (foreground, type health)
    barometer 10-25 Hz + step detector
    Segmenter: pressure smoothing, ascent windows
    Classifier: rules v1 (LiteRT model v2 is a stretch)
    Room/SQLite outbox
  JS layer: sync worker (backoff + idempotency), UI, WebSocket client
        |  POST /v1/segments (batch, Idempotency-Key)
        |  GET  /v1/buildings/{id}/standings
        v
FastAPI (2 replicas behind Caddy)
  plausibility checks: speed, cadence, steps/m, rate, pressure-steps match
  DB transaction: insert segment, add points, lock + update building_claim
        |                         |
        v                         v
PostgreSQL 18 + PostGIS       Valkey: ZINCRBY leaderboards, PUBLISH building_flipped
                                  |
                                  v
                          WS hub (inside api) -> phones
                          game_event table -> WS replay / GET /v1/me/events -> local notification
```

### 3.1 Climb-to-claim sequence

1. Building context is set by a pick or QR check-in (valid 24 hours).
2. Phone sensors emit pressure and step events.
3. The segmenter detects an ascent window, computes features and `stair_prob` (a constant 1.0 with the rules classifier, which gives no probability).
4. The segment is stored in the Room outbox with a client UUID.
5. The sync worker sends `POST /v1/segments` as a batch with an `Idempotency-Key`.
6. The API validates schema and plausibility rules.
7. One transaction: lock the user row, check `device_id` belongs to the user, then per item in ascending `started_at` insert a `segment_receipt` (`ON CONFLICT DO NOTHING`; a known receipt is answered from it, and a stored segment sent from another device is rejected as `no_checkin`), run the rules and insert the segment.
8. Upsert `team_building_score` once per (season, building, team) in ascending order (+points).
9. For each affected (season, building) in ascending order: insert the `building_claim` row if missing, `SELECT ... FOR UPDATE` it, recompute the owner from verified segments of the rolling 7 days (tie rule in section 2), write `game_event` on a flip. Commit.
10. After the commit, best effort: `ZINCRBY` season leaderboards, `PUBLISH building_flipped`. A Valkey error is logged and ignored; leaderboards are rebuildable. The three `ZINCRBY` of a segment run in one atomic script, only on a season marked built (`fw:lb:s{season}:built`, set by the rebuild) and never during a rebuild (`fw:lb:s{season}:lock`); a failed or overlapping update deletes the marker, and the next read rebuilds the season.
11. Response `200 {accepted, rejected, flips}`.
12. The WebSocket hub pushes `"AC took the Politehnica building"` to connected phones; the event is stored in `game_event`, so phones that were offline get it on reconnect or at their next poll and show a local notification (7.2.1).

### 3.2 Other data flows

- Check-in: pick a building or scan the QR code, `POST /v1/checkins` with the building id or the signed token. For QR the server verifies the HMAC and its time window; for every method it refuses a switch to another building within 24 hours of the last switch, then creates a check-in row with a 24-hour validity range.
- Share card: `GET /v1/me/season-stats`, the app renders the card locally (no image server), then the Android share sheet.

### 3.3 Sensor fusion

- Near sea level, pressure falls about 0.12 hPa per metre. A 3.2 m storey is about 0.38 hPa, well above the noise of a smoothed phone barometer. The app works in metres of ascent, not building floors, so no storey height is needed.
- Weather moves pressure slowly, so ascent is measured only over short windows (seconds to a few minutes). Weather drift becomes negligible.
- Stairs and elevators separate on two features:
  - Vertical speed: stairs are typically well under 1 m/s, elevators faster.
  - Steps per metre of ascent: stair steps are 15 to 18 cm, so stairs give roughly 6 steps per metre. An elevator gives almost none.
- Car rides on hills are excluded by GPS speed and the absence of steps.
- Shaking the phone produces steps without ascent. Blowing on the sensor produces pressure spikes without steps.
- **Points need a matching pressure change.** A segment scores only if its steps and its pressure change agree: stairs need both a rise in metres and steps at about 6 per metre. Steps with no ascent (shaking, flat walking) score nothing. Ascent with no steps (elevator, or a lift-like rise) scores nothing. Classifier config examples follow these thresholds (elevator above 0.5 m/s, stairs at most 10 steps/m). Admin panel bounds (not the server's rules): speeds 0.01 to 5 m/s, steps per metre 0.1 to 20, windows 1 to 600 s, footprints inside longitude 20 to 30 and latitude 43.5 to 48.5.
- Real traces so far (21, two Samsung phones, 2026-10-29): pressure arrives at about 25 Hz (SM-S918B) or 10 Hz (SM-G985F) at `SENSOR_DELAY_GAME`; step events can lag pressure by up to 240 ms; stairs gave 4.3 to 8.7 steps per metre (hand 4.3 to 6.8, pocket 6.7 to 8.7). Segmenter windows must be in seconds, not samples, and must tolerate out-of-order events.
- Exact thresholds are tuned on labelled pilot data and on the synthetic and real traces (`docs/trace_format.md`). Precision and recall against hand-labelled climbs go into the final report.
- Server-side checks repeat the plausibility rules, because a modified client cannot be trusted.

Starting thresholds for the rules classifier (ours, all tune):

| Feature | Stairs | Elevator | Other |
|---|---|---|---|
| Vertical speed | 0.1 to 0.9 m/s | above 0.5 m/s | outside both |
| Steps per metre of ascent | 4 to 10 | below 1 | steps without ascent, or ascent without steps |
| Window length | 5 s to 3 min | any | any |
| Points awarded | steps in the window, if both features match | none | none |

Two more rules make a segment Other: a rise with no steps that lasts under 5 s is a blow bump (`MAX_BLOW_WINDOW_S`), and steps over less than 2 m of ascent are a shake (`MIN_SHAKE_FREE_ASCENT_M`).

### 3.4 Anti-cheat layers

1. On-device: classifier rejects non-stair patterns before upload.
2. Server plausibility: speed, cadence, steps per metre, pressure-steps match, overlap with a verified segment, rate limits (600 verified steps/10 minutes, counted in the database on both sides of `started_at`).
3. Valkey token bucket per user (60 uploads/hour), and a second per-user bucket that caps stored rejections at 200/hour (`REJECTED_STORED_PER_HOUR`; past it the answer is unchanged but nothing is stored).
4. Per-device limits and `fraud_flag` rows reviewed in the admin panel.
5. Signed expiring QR tokens so photographed codes cannot be reused after their window. Since remote check-in (pick, 2026-11-29) presence is not proven; landing stickers are capped at 12 credited scans per user per day (W5-10, 2026-12-06).
6. Stretch: Play Integrity attestation against emulators and modified clients.

---

## 4. Tech stack and React Native decisions

### 4.1 Stack

| Layer | Choice | Reason |
|---|---|---|
| Mobile client | React Native (bare, TypeScript), Android first | Team choice (ours). |
| Native sensing | Kotlin native module plus foreground service of type `health`: `SensorManager` `TYPE_PRESSURE` and `TYPE_STEP_DETECTOR`, Room outbox, WorkManager sync | PDF reasoning: background sensing needs native control over services, wake-ups and battery. Ours: we keep that part in Kotlin and wrap it for RN. |
| On-device classifier | Rule-based v1; LiteRT (TensorFlow Lite) model v2 trained on labelled pilot climbs (stretch) | Rules are explainable for the first demo; a model improves recall later without a server round-trip. Raw sensor streams are never sent to a server. |
| Backend API | FastAPI (Python 3.13), Pydantic v2 strict, SQLAlchemy 2.0, team-written JWT/refresh service | Async I/O for batched uploads plus WebSockets; precise validation errors. |
| Database | PostgreSQL 18 + PostGIS 3.6 | Relational integrity for teams, seasons, claims; PostGIS for footprints and geofence; declarative partitioning for climb data. |
| Cache / broker | Valkey (sorted sets for leaderboards, token buckets for rate limits, pub/sub for WebSocket fan-out) + Celery workers | Leaderboards are a sorted-set problem; pub/sub lets two API replicas share live events. |
| Hosting | One Azure VM, Docker Compose, Caddy 2 | Ours. PDF used an Oracle free VM. We keep the same self-managed model; the cloud only supplies infrastructure primitives. |
| CI/CD | GitHub Actions, GHCR, SSH deploy script | See section 7. |
| Monitoring | Prometheus, Grafana, Loki + Alloy, Alertmanager; custom metrics for segments accepted vs rejected and detection latency | Lets us show detection quality and fraud rates as live dashboards in the demo. |
| Notifications | Own channel: `game_event` table, WebSocket from the Kotlin sensing service with replay, WorkManager polling fallback, local Android notifications | Needed to tell a team it lost a building. No Firebase or managed push service (course rule, section 7.2.1). |
| Cloud provider | Azure, infrastructure primitives only (section 7.2) | Ours. Replaces the PDF's Oracle VM. |

Deliberately not used: Firebase as a platform (database, auth, analytics, crashlytics, hosting), Supabase, Appwrite, Back4App, Vercel, Netlify, Heroku, Render, Railway, and managed backend, auth or database services from Azure. No Firebase in any form, including FCM (course rule, 2026-10-29). Narrow external services that remain: an outbound e-mail service for one-time codes (Azure Communication Services or an SMTP relay; self-hosted mail has no sending reputation), and Blob Storage for backups.

### 4.2 React Native libraries (ours)

| Concern | Library or approach |
|---|---|
| Navigation | React Navigation |
| Server state | TanStack Query |
| Local UI state | Zustand |
| Generated API client | `openapi-typescript` from `/contracts/openapi.yaml` |
| Token storage | `react-native-keychain` (Android Keystore) |
| QR scanning | `react-native-vision-camera` with the code scanner |
| Check-in location | `react-native-geolocation-service`, one-shot fix, never continuous |
| Standings drawing and animation | `react-native-svg` + Reanimated |
| Share cards | `react-native-view-shot` + `react-native-share` |
| Notifications | No library: the Kotlin service posts Android notifications with `NotificationManager`; WorkManager for the polling fallback. No Firebase. See 7.2.1. |
| Tests | Jest + React Native Testing Library; JUnit for Kotlin; pytest for the backend |

### 4.3 Why part of the client is Kotlin

The PDF rejected cross-platform frameworks because their sensor plugins rarely sample reliably in the background. We keep React Native and remove that risk this way:

- The Kotlin service owns sensor registration, the segmenter, the classifier and persistence. The JS runtime may be killed at any moment, and nothing about detection depends on it.
- The native module exposes a small API to JS: `start()`, `stop()`, `getStatus()`, `getPending(limit)`, `markSynced(ids)`, `setConfig(json)`, `startLogging(label)`, `stopLogging()`, plus events for status changes. Week 3 added `markRejected(ids, reason)`, `getPendingCount()`, `clearPending()`, `getActiveCheckin()`, `isIgnoringBatteryOptimizations()`, `openBatteryOptimizationSettings()` and the `onPendingChanged` event. In Week 3 `setActiveCheckin` and `clearActiveCheckin` drive the sensors; `start()`, `stop()` and `setConfig(json)` arrive in Week 5, with the service toggle and the config override.
- The segmenter is a pure Kotlin class with no Android imports, so JUnit can replay recorded traces in CI.
- Pin the React Native version in Week 1 and do not upgrade during the project.
- Use no Expo Go. A development build is required either way.

---

## 5. Data model

Third normal form. The only derived data are `team_building_score` and `building_claim`, maintained transactionally and rebuildable from `climb_segment` at any time.

### 5.1 Entities

| Table | Columns (key ones) | Notes |
|---|---|---|
| `user` | `id uuid PK`, `email citext UNIQUE`, `display_name text`, `created_at timestamptz`, `terms_accepted_at timestamptz`, `age_confirmed_at timestamptz` | The two timestamps are set at sign-up (contract 0.4.0: `accept_terms`, `confirm_adult`). |
| `device` | `(user_id FK, id uuid)` composite PK, `model text`, `has_barometer bool`, `last_seen_at` | One user, several devices. The app generates `id`; it is unique per user only (0002_auth), so a device is never moved between users. |
| `team` | `id int PK`, `code text UNIQUE` (e.g. AC, ETC, MEC), `color_hex text` | A faculty. |
| `season` | `id int PK`, `active_during tstzrange` with EXCLUDE (no overlap) | Seasons never overlap. |
| `team_membership` | `user_id PK/FK`, `season_id PK/FK`, `team_id FK` | Composite PK gives exactly one team per user per season. |
| `building` | `id int PK`, `name text`, `footprint geometry(Polygon, 4326)` with GiST | No floor count or heights: the app does not need building floor data. |
| `checkin` | `id uuid PK`, `user_id FK`, `building_id FK`, `method text` (`qr`, `pick` or `geofence`), `valid_during tstzrange` | |
| `climb_segment` | `id uuid` (client-generated), `device_id`, `user_id FK`, `team_id FK`, `season_id FK`, `checkin_id FK`, `building_id FK`, `steps_scored smallint`, `points int`, `ascent_m real`, `duration_s real`, `vert_speed_mps real`, `steps int`, `stair_prob real`, `status text` (`verified`, `rejected`), `reject_reason text NULL`, `started_at timestamptz` (partition key, monthly), PK `(id, started_at)` | Core fact table, partitioned by month. Rejected segments are stored with their reason. Index on `checkin_id` (0005_fk_indexes). |
| `segment_receipt` | `device_id`, `id`, `user_id FK`, `status`, `reject_reason`, `steps_scored`, `created_at`, PK `(device_id, id)` | Unpartitioned, makes uploads idempotent (a partitioned table cannot enforce `UNIQUE(device_id, id)` without the partition key). Index on `user_id` (0005_fk_indexes). |
| `fraud_flag` | `id bigint PK`, `segment_id`, `segment_started_at`, `user_id FK`, `rule text`, `created_at`, `resolved_at`, `resolution_note text NULL` (at most 500 characters, migration 0008_w5_admin; exported in `MyDataExport.fraud_flags`, never logged) | No foreign key to `climb_segment`, so dropping a partition is never blocked. Index on `user_id` (0005_fk_indexes). |
| `segment_label` | `user_id FK` (ON DELETE CASCADE), `segment_id uuid`, `is_stairs boolean`, `labelled_at timestamptz`, PK `(user_id, segment_id)` (migration 0011_segment_label) | The user's answer to "Was this a stair climb?" (ground truth, Week 6). No foreign key to `climb_segment` (partitioned, as `fraud_flag`). Exported in `MyDataExport.segment_labels`, deleted with the user. |
| `team_building_score` | `season_id`, `building_id`, `team_id` (composite PK), `points int`, `steps int` | Derived. Season totals. |
| `building_claim` | `season_id`, `building_id` (composite PK), `team_id FK NULL` (null = unowned), `claimed_at NULL` | Derived. Current owner per season and building, from the rolling 7 days. |
| `game_event` | `id bigint PK`, `kind` (`building_flipped`, `season_state`), `season_id`, `building_id`, `from_team`, `to_team`, `payload jsonb`, `created_at` | Append-only, written in the claim transaction (7.2.1). |
| `refresh_token` | `id uuid PK`, `user_id FK`, `token_hash bytea UNIQUE`, `family_id uuid`, `revoked_at` | |
| `otp_challenge` | `id uuid PK`, `email citext`, `code_hash bytea` (`sha256(salt \|\| code)`), `salt bytea`, `attempts smallint CHECK 0..5`, `expires_at`, `consumed_at`, `created_at` | Ours (7.9). Unique partial index on `email WHERE consumed_at IS NULL`: one active code per e-mail; a new request supersedes the old one. |

Our additions (not in the PDF ER diagram): a `config` table of versioned classifier thresholds, a season results table, a QR token or signing-key record for rotating entrance codes, and `segment_receipt` and the append-only `game_event` table (notifications, 7.2.1).

### 5.2 Constraints

- `CHECK (steps_scored BETWEEN 0 AND 2000)` (0 for rejected segments)
- `CHECK (ascent_m BETWEEN 2.0 AND 120.0)`
- `CHECK (stair_prob BETWEEN 0 AND 1)`
- `PRIMARY KEY (device_id, id)` on `segment_receipt`, so uploads are idempotent
- Foreign keys from user-owned tables use `ON DELETE CASCADE`, so GDPR account deletion is a single statement.

### 5.3 Indexes and the queries they serve

| Index | Query it supports |
|---|---|
| `climb_segment (building_id, started_at DESC) WHERE status = 'verified'` (partial, per partition) | Recompute a building's owner from the last 7 days of verified climbs. |
| `climb_segment (user_id, started_at DESC)` | Personal history screen; per-user rate checks ("more than 600 steps within 10 minutes of `started_at`, either side?"); the overlap check. |
| `building USING GIST (footprint)` | Geofence check-in: `ST_Contains(footprint, ST_SetSRID(ST_MakePoint(lon, lat), 4326))` or `ST_DWithin` with a 30 m tolerance. |
| PK `team_building_score (season_id, building_id, team_id)` | Increment a team's score (`INSERT ... ON CONFLICT DO UPDATE`). |
| PK `building_claim (season_id, building_id)` | Read or lock the current owner; render building standings in one query. |
| `fraud_flag (created_at) WHERE resolved_at IS NULL` | Moderation queue in the admin panel. |
| `refresh_token (token_hash)` unique | Constant-time lookup on refresh; reuse detection by family. |
| `season USING GIST (active_during)` (from the exclusion constraint) | "Which season is active now?" |

### 5.4 Partitioning, transactions, migrations, backups

- `climb_segment` is range-partitioned by month on `started_at`. Season queries touch one or two partitions. Raw climb data older than 12 months is removed by dropping a partition, not by a slow `DELETE`.
- Accepting a verified segment runs in one transaction (see 3.1). The row lock on `building_claim` serialises concurrent climbs in the same building, so two teams cannot both "win" a race. Climbs in different buildings run in parallel.
- Migrations use Alembic. Autogenerated revisions are reviewed by hand. Partition creation for the next month is a scheduled migration-style job. CI applies all revisions to an empty database and runs `alembic check` to detect drift.
- Migrations follow expand, migrate, contract (see 7.7).
- Backups use pgBackRest with point-in-time recovery (see 7.7). Before a season ends, take a manual `pgbackrest backup --type=full`, because season results are the data users care about most.

---

## 6. API contract

All endpoints are under `/v1`. The canonical definition lives in `/contracts/openapi.yaml`. Both members must approve changes to it.

PDF-defined: `POST /v1/segments`, `GET /v1/buildings/{id}/standings` (was `/floors`, changed to building standings: see the adapted rules in section 2), `POST /v1/checkins`, `GET /v1/me/season-stats`. Everything else is ours.

| Endpoint | Purpose | Notes |
|---|---|---|
| `POST /v1/auth/otp` | Send a 6-digit code to a university e-mail address | Domain allow-list; rate limited |
| `POST /v1/auth/verify` | Exchange e-mail + code for tokens | Max 5 attempts |
| `POST /v1/auth/refresh` | Rotate refresh token | Reuse revokes the family |
| `POST /v1/auth/logout` | Revoke a refresh token's family | 204 for any token; the access token lives until it expires; the app calls it best-effort on sign-out |
| `GET /v1/teams`, `POST /v1/seasons/{id}/join` | List teams, pick one for the season | One team per user per season |
| `GET /v1/seasons` | All seasons, newest first | Leaderboard season selector (contract 0.8.0) |
| `POST /v1/checkins` | Check in by pick, signed QR token or geofence (the app no longer sends geofence) | Server verifies HMAC and time window for QR; refuses a building switch within 24 hours (403 `building-locked`); creates 24-hour range |
| `POST /v1/segments` | Upload a batch of segments | Idempotent; header `Idempotency-Key`; response `{accepted, rejected, flips}` |
| `GET /v1/buildings` | Buildings list | |
| `GET /v1/buildings/{id}/standings` | Team standings and current owner for the building in the active season | One query |
| `GET /v1/leaderboards` | Individual, team, building | Served from Valkey sorted sets |
| `GET /v1/me/season-stats` | Personal stats, landmarks progress, share-card data | |
| `GET /v1/me/segments` | Personal history; each row carries the user's `is_stairs` answer (null when not answered) | |
| `PUT /v1/me/segments/{segment_id}/label` | The answer to "Was this a stair climb?" on History (contract 0.12.0-draft); 204, 404 when the segment is not the caller's; a second PUT replaces it | |
| `GET /v1/me/events` | Game events after a given id, of every season the user has joined | Notification fallback and WebSocket replay (7.2.1); ordered by id, paged |
| `POST /v1/landing-scans` | Barometer-less fallback scan on a stair landing | 6 attempts/hour, 1 per building per 10 min, 12 credited per day |
| `GET /v1/config` | Classifier thresholds (versioned) | Revert in seconds without a deploy |
| `GET /v1/seasons/{id}/results` | Final results of a closed season (snapshot) | 404 while the season runs (W5-3) |
| `GET /v1/me/export`, `DELETE /v1/me` | GDPR export and delete | Delete cascades; it must also delete the leaderboard markers `fw:lb:s{season}:built`, or the user stays on the boards for up to 1 h `DELETE /me` leaves closed seasons' scores and owners unchanged (the results snapshot is final), deletes the user's `otp_challenge` rows by e-mail in the same transaction, answers 503 on a lock timeout, and removes the user from the users board at once while team and building boards are marked stale and rebuilt from the database on the next read. `MyDataExport` includes `sessions` (refresh-token metadata, never the hash), `receipts` and `user.is_admin`. |
| `WS /v1/ws` | Live events | Authenticated on connect |

WebSocket events (ours): `building_flipped {building_id, from_team, to_team, at}`, `season_state {paused, ends_at}`.

Segment upload body (one item, ours):

```json
{
  "id": "client-uuid",
  "checkin_id": "uuid",
  "started_at": "2026-11-02T10:14:03Z",
  "building_id": 4,
  "ascent_m": 9.7,
  "duration_s": 22,
  "vert_speed_mps": 0.44,
  "steps": 58,
  "stair_prob": 0.93,
  "classifier_version": "rules-1"
}
```

Raw pressure or step streams never appear in any request.

Error handling rules (PDF): explicit timeouts (connect 10 s, read 20 s). Never retry 4xx, except 429 after its `Retry-After`. Retry 5xx and network errors with exponential backoff and jitter. A duplicate UUID from the same device is treated as success; a resend of a stored segment from another device is rejected as `no_checkin`.

---

## 7. Infrastructure and operations

Shared operating model (PDF, host changed by us from Oracle to Azure): one team-managed Linux VM running containers behind a reverse proxy, a custom API, a self-hosted PostgreSQL database, and a CI/CD pipeline the team writes.

### 7.1 Host and hardening

- One Azure VM (see 7.2) in an EU region (GDPR data residency), Ubuntu 24.04 LTS, starting at 2 vCPU and 4 to 8 GB RAM. The PDF used an Oracle Always Free VM; the compose files are identical on any host, including a university VM.
- Tested backups make a rebuild routine, so a lost or replaced VM is a restore, not a crisis.
- SSH keys only, no root login, a dedicated deploy user whose key is restricted to a forced `deploy.sh` command.
- Cloud firewall (security group or NSG) plus `ufw`: 80/443 public, 22 from team IPs only. `unattended-upgrades` for security patches. `fail2ban` on SSH.
- Docker Engine and Compose v2. Four networks: `edge` (only Caddy), `app` (API and workers), `data` (Postgres and Valkey, `internal: true`, no route to the internet), `monitoring` (exporters). Staging is, for now, the same compose project as production on the one VM (decision 2026-10-31, `docs/runbook.md` section 12); a separate staging project or VM comes back if the credit allows.
- Encryption at rest: database and data live on a separate encrypted cloud disk (Azure managed disk with platform-managed or customer keys). The PDF used LUKS because the host was a bare VM; the cloud disk encryption replaces it. Backups are encrypted independently.

Containers: `caddy`, `api` (two replicas), `worker` (Celery), `scheduler` (Celery beat), `admin` (SQLAdmin), `postgres`, `valkey`, plus the monitoring stack (Prometheus, Grafana, Loki, Alloy, Alertmanager, node_exporter, cAdvisor, postgres_exporter). Only Caddy publishes ports. The admin panel is reachable only from team IPs (Caddy `remote_ip` matcher) and also requires the admin flag on the user (`user.is_admin`, set by SQL; panel login by e-mail code, 30-minute cookie; no JWT claim). Grafana is published through Caddy behind an IP allowlist plus basic auth.

### 7.2 Cloud provider: Azure (decided)

Decision: Azure for the VM and supporting infrastructure. Notifications use our own channel (7.2.1); no Firebase. Everything runs as Docker Compose on one Azure VM, so the app is not tied to Azure and could move to another host with a restore from backup.

Rule carried over from the PDF: no managed backend platforms (no Firebase database or auth, Supabase, Entra External ID, App Service-style PaaS). We use Azure for infrastructure primitives only. If the course rules differ, check with the professor before using any managed database or cache.

| Need | Azure service | Notes |
|---|---|---|
| Production VM | Azure VM, B-series (x86), Ubuntu 24.04, 2 vCPU, 4 to 8 GB RAM | Size up only if Postgres or Grafana need it. ARM (`Dpsv5`) works too if the credit covers it; images build multi-arch. |
| Data disk | Managed disk, separate from the OS disk, encryption at rest | Replaces the PDF's LUKS. |
| Firewall | Network security group: 80/443 public, 22 from team IPs only | Same rule set as `ufw` on the host. |
| Off-site backups | Blob Storage account in a second EU region, versioning on | pgBackRest has a native Azure repository type. |
| Sign-in e-mails | Azure Communication Services Email (or an SMTP relay as fallback) | One-time codes only. |
| Budget control | Cost Management budget with alerts | Create it before any other resource. |
| Staging | For now the same VM and compose project as production (decision 2026-10-31) | A separate project or VM later if the credit allows |
| Uptime check | Application Insights availability test, or Uptime Kuma elsewhere | Must live outside the VM it watches. |
| DNS | Azure DNS (optional), or the registrar's DNS | |
| Credit | Azure for Students: USD 100, no credit card, via GitHub Student Developer Pack (verify current terms) | |

Not used: Notification Hubs and FCM (own notification channel, see 7.2.1), Key Vault (SOPS and age cover secrets), managed PostgreSQL, managed Redis, App Service, Container Apps, AKS, Functions, Cosmos DB.

Operating rules:

- Create the budget alert first, at a low threshold. Cloud bills do not stop on their own.
- Use an EU region (GDPR data residency).
- Delete anything unused: idle VMs, extra disks, public IPs, old snapshots.
- Write the monthly estimate in `/docs/cost.md` after Week 1.

Other tools (provider independent):

| Need | Choice | Notes |
|---|---|---|
| Domain | Free one-year domain from the GitHub Student Developer Pack, or a cheap domain | Claim it only when the project starts; the year begins at redemption. |
| TLS | Let's Encrypt via Caddy | |
| CI/CD and registry | GitHub Actions, GHCR (GitHub Pro via Student Pack) | Build multi-arch: `docker buildx --platform linux/amd64,linux/arm64`. |
| Monitoring | Prometheus, Grafana, Loki, Alertmanager (self-hosted) | |
| Dev tools | Android Studio, VS Code, JetBrains (student licence), GitHub Codespaces | |
| App distribution | APK on GitHub Releases | Avoids store fees. Google Play is a one-time USD 25 and optional. |

Running cost: the student credit should cover the course. The PDF assumed EUR 0 on an Oracle free VM; that no longer holds. After the credit ends, a small VM plus a bucket should stay in the low tens of EUR per month (verify with the Azure calculator).

Why Valkey and not Redis: Redis left its BSD licence in 2024. Valkey is the Linux Foundation's BSD fork with the same protocol, so Celery and the client libraries work unchanged.

### 7.2.1 Notifications without Firebase: our own channel (decided 2026-10-29)

Course rule (professor, 2026-10-29): no Firebase and no similar managed platforms. We do not use FCM, Firebase in any form, OneSignal, Pusher, Expo push, AWS SNS or Azure Notification Hubs (the managed ones also deliver through FCM on Android). Notifications are delivered by our own code over our own server.

How it works:

1. Every event a player should hear about (`building_flipped`, `season_state`) is written as a row of the append-only `game_event` table (id is a `bigint` identity, so ids only grow) in the same transaction that changes the claim. After commit the API publishes it on Valkey, so both API replicas see it.
2. While a play session runs, the Kotlin foreground service that already does the sensing (section 4.3) keeps one WebSocket open to `WS /v1/ws`, authenticated on connect. On connect it sends the last event id it has seen (`since`); the server first replays the missed events, then streams new ones. Visibility (decided 2026-11-19): every event of every season the user has joined, not only flips involving the user's team, because the live Standings screen needs flips between other teams and flips are public game state; the phone alone decides to notify (own team's losses only). No server-side notification rate limit (decided 2026-11-20): the phone limits one notification per building per 10 minutes, and a server drop would also hide flips from live standings. Delivery is at least once: the app ignores ids it has already handled.
3. When the player's team loses a building, the service posts a local Android notification ("AC took the Politehnica building"). Tapping it opens that building's screen. The service does this itself, so it works with the JS runtime closed.
4. Connection handling: a ping every 30 s, reconnect with exponential backoff and jitter, close the socket when the session stops.
5. Fallback when no session runs: a WorkManager job (every 15 minutes, the Android minimum; Doze can stretch it) calls `GET /v1/me/events?since=<id>` and shows the same notifications. Decided 2026-11-17 (Cristea): this is the existing Week 3 sync job, whose headless JS run polls the feed after the segment sync and hands the events to the Kotlin pipeline; no second job.
6. The game screens use the same WebSocket while the app is open (Week 4 hook).

Details:

- Message content: short text plus `building_id`, no personal data beyond the team code and the building.
- Rate limit notifications per user (for example at most one per building per 10 minutes) so a flip war does not spam players. App side, decided 2026-11-17 (Cristea): the phone notifies only when the player's team loses a building, at most once per building per 10 minutes; `season_state` and wins do not notify. The backlog replayed after a sign-in or reinstall is silent: a socket connection or poll that starts from `since=0` records a catch-up time once, and flips whose `at` is before it reach the screens but post nothing (decided 2026-11-17 and 2026-11-18, Cristea). The Android channel "Building alerts" is high importance, so a loss shows a heads-up banner (decided 2026-11-18, Cristea).
- One socket per app, owned by Kotlin (decided 2026-11-17, Cristea): open while a session runs or the app is in the foreground; the JS hook subscribes through the native module's events. Native never refreshes tokens: JS hands it the access token after sign-in, each refresh, on foreground and in each headless run; a 401 waits for a new token. Ping 30 s; reconnect backoff 1 s doubling to 60 s with full jitter, reset after 60 s open. Tapping a notification opens `floorwars://building/{id}`.
- Known limit: with no session running and the phone in deep Doze, a notification can arrive late (at the next WorkManager window). We accept this and measure it.
- Evaluation (section 11): notification delay (event to notification) with the service on and off, and the battery cost of the open socket, on both phones.
- Considered and not chosen: UnifiedPush with a self-hosted ntfy server (real-time even without a session, but every tester must install a second app as the "distributor").

### 7.3 Container builds

Every service image is built in two stages: a builder with compilers and dev dependencies, and a minimal runtime stage running as a non-root user, with a read-only root filesystem where possible. The PDF's example used Django; this is the same shape adapted to FastAPI (ours):

```dockerfile
FROM python:3.13-slim AS builder
RUN pip install uv
WORKDIR /src
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
RUN uv sync --frozen --no-dev

FROM python:3.13-slim AS runtime
RUN useradd --uid 10001 app
COPY --from=builder /src /app
ENV PATH="/app/.venv/bin:$PATH"
USER app
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/healthz')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 7.4 Reverse proxy

Caddy 2 terminates TLS with auto-renewed Let's Encrypt certificates, sets HSTS and security headers, applies per-IP request limits, caps request bodies at 1MB (413 from the proxy), and load-balances across the two API replicas. It retries refused connections on the next replica but ejects no replica: active checks do not run on dynamic upstreams, and passive checks would let an oversized body eject a replica. Nginx with certbot is an acceptable equivalent.

### 7.5 Secrets and configuration

Twelve-factor configuration. Secrets (database passwords, JWT signing keys, SMTP credentials, QR HMAC key) are stored encrypted in the repo with SOPS and age. The age private key exists only on the server (mode 0400, root-owned) and in a sealed team password-manager entry. `deploy.sh` decrypts to `/run/secrets`, which Compose mounts through `secrets:`, so secrets never show in `docker inspect` or CI logs. CI holds only the SSH deploy key and a GHCR token, scoped narrowly. JWT signing keys rotate each semester, keeping the previous public key for validation during the overlap.

### 7.6 CI/CD (GitHub Actions)

- Every pull request: linting (ruff and mypy for Python, ktlint for Kotlin, ESLint and `tsc` for the app), unit tests, integration tests against a real PostgreSQL service container. Migrations are applied to an empty database and checked for drift (`alembic check`). Plus the trace-replay gate: recorded sensor traces run through the segmenter and the server rules, and precision must stay above a set threshold.
- Merge to `main`: build multi-stage images, scan with Trivy (fail on high or critical CVEs that have a fix), tag by git SHA, push to GHCR, deploy to staging automatically.
- Promotion to production: manual approval on a protected GitHub Environment runs `deploy.sh <sha>` over SSH. The script records the running tag, runs expand-only migrations, runs `docker compose up -d --wait`, and waits for health checks. If they fail within 90 seconds, it re-pins the previous tag automatically.
- Rollback: `deploy.sh rollback` re-pins the tag recorded in `/srv/floorwars/last_good`. Expand-only migrations guarantee the old image still works. Classifier thresholds live in the database `config` table, versioned, so a bad threshold change reverts in seconds without a deploy.
- Mobile builds: a separate workflow builds signed release APKs (keystore as an encrypted secret) and attaches them to GitHub Releases. Play internal track is optional.
- The Android sensor pipeline has unit tests that feed recorded pressure and step traces through the segmenter, so detection quality is a CI gate.

### 7.7 Database operations

- Schema changes follow expand, migrate, contract: add new columns or tables first (backward compatible), deploy code that writes both shapes, backfill, drop the old shape in a later release. Add new constraints `NOT VALID` and validate separately so large tables are not locked. Rolling back the application never needs a schema rollback.
- Backups: pgBackRest, weekly full plus daily differential, plus continuous WAL archiving (`archive_timeout = 60s`) for point-in-time recovery. Repository off-site (Azure Blob Storage in a second region, using pgBackRest's Azure repository type; or a teammate or lab machine over SFTP), AES256 encrypted, keeping two to four fulls depending on space.
- Recovery targets: RPO at most 5 minutes, RTO under one hour.
- Monthly restore drill: restore the latest backup into a throw-away container, run row-count and checksum queries, record the result in the ops log. A backup that has never been restored counts as not existing.
- Least-privilege roles: the app role cannot run DDL. Migrations use a separate role.

### 7.8 Observability

- Prometheus scrapes node_exporter, cAdvisor, postgres_exporter and the app `/metrics` endpoint (request rate, error rate, latency histograms, queue depth).
- Grafana dashboards cover the four golden signals per service. Logs are structured JSON, shipped by Grafana Alloy to Loki.
- FloorWars custom metrics: segments accepted vs rejected, detection latency (segment `started_at` to server accept), fraud flags by rule, WebSocket connections, active users, sessions with gaps.
- Alertmanager notifies a team Discord channel when: API error rate above 2% for 5 minutes, p95 latency above 500 ms, disk above 80%, a backup older than 26 hours, a certificate expiring within 14 days.
- External uptime check: Uptime Kuma on a teammate's Raspberry Pi or a second tiny VPS. It catches the case where the whole server is down, which internal monitoring cannot see.

### 7.9 Authentication pattern

The team implements authentication; libraries are used only for cryptographic primitives.

- Sign-in with e-mail one-time codes: 6 digits, 10-minute expiry, stored hashed, five attempts maximum. No passwords. (If passwords are ever added: Argon2id.)
- Access tokens: JWT, 15 minutes, signed with EdDSA or ES256, carrying `sub`, `exp`, `aud` and a `kid` for key rotation.
- Refresh tokens: opaque 256-bit values stored server-side as SHA256 hashes. They rotate on every use. Presenting an already-used token revokes the whole family, which detects theft.
- Client storage (ours): `react-native-keychain` backed by the Android Keystore. The PDF suggested Tink AEAD over DataStore for native Kotlin.

### 7.10 Mobile network-failure strategy

- Every write goes into a local outbox (Room/SQLite) with a client-generated UUID that doubles as the idempotency key.
- A background sync job (WorkManager) retries with exponential backoff and jitter, on unmetered or validated networks where appropriate.
- The server treats duplicate UUIDs from the same device as success (`INSERT ... ON CONFLICT DO NOTHING`), so a retry after a lost response never double-counts. A resend of a stored segment from another device is rejected as `no_checkin` and scores nothing.
- Reads are cached with a timestamp and shown with a "last updated" label when offline.
- Timeouts are explicit (connect 10 s, read 20 s). 4xx is never retried, except 429 after its `Retry-After`; 5xx and network errors are.

### 7.11 Security checklist

Input validation at the API boundary (Pydantic v2 strict). Parameterised SQL only. Rate limiting at two layers (Caddy per IP: 120 per minute per IP per path on `/v1/auth/otp`, `/v1/auth/verify` and `/v1/auth/refresh`, three zones, so refreshes cannot lock out sign-in behind the faculty NAT; plus a Valkey token bucket per user and endpoint). No CORS: the API serves the native app only and sends no CORS headers (W5-5). Dependency scanning in CI. Least-privilege database roles. GDPR basics: privacy notice, data export and account deletion endpoints, documented retention periods.

---

## 8. Security and privacy

- Data minimisation: raw sensor streams never leave the phone. Only per-segment features (ascent, duration, steps, vertical speed, classifier score) are uploaded. The app does not use location (decided 2026-11-26, with remote check-in); the server's geofence check-in endpoint stays, unused by the app.
- Encryption: TLS 1.3 in transit; LUKS-encrypted database volume; encrypted pgBackRest repository; tokens in the Android Keystore.
- Input validation: Pydantic strict models with bounded numeric ranges. Server-side plausibility rules mirror the client rules. Signed, expiring QR tokens limit how long a photographed code works; pick check-ins need no presence, so landing scans have a daily cap (12 per user).
- Rate limiting: Caddy per-IP limits; a Valkey token bucket per user (at most 60 segment uploads per hour, and 200 stored rejections per hour); at most 600 verified steps per 10 minutes, counted in the database on both sides of `started_at`.
- Health-adjacent data: activity data is personal data under GDPR. The privacy notice states purpose. Raw segments are kept for 12 months. Users can export or delete everything. Users under 18 are not accepted.
- Safety by design: points never reward speed, only verified stair steps with a matching pressure change, with diminishing returns per hour, so the game never encourages running on stairs.
- Admin panel: team IPs only plus the admin flag on the user (no JWT claim).
- Aggregated insights (future B2B): building-level only, published when at least 20 users contribute, never individual data.

---

## 9. Team split and working rules

| | **Cristea (Member A): Sensing and Mobile Core** | **Ionut (Member B): Backend, Infra and Quality Pipeline** |
|---|---|---|
| Owns | RN app skeleton, Kotlin native module, foreground service, segmenter and classifier, Room outbox, sync, all React Native UI (auth, check-in, fallback, home, history, building standings, leaderboards, share cards, privacy screens, offline states), classifier tuning | FastAPI, DB schema and migrations, scoring and claim transaction, Valkey, WebSocket, Celery/push, cloud setup, admin panel, deployment, monitoring, plus the release APK workflow, battery measurement runs and the evaluation charts and report tables |
| Hardest risk | Reliable background sensing and classifier accuracy | Race-free claim transaction and operating the deployment |
| Delivers to the other | App shell, sync client, labelled traces | Stable OpenAPI contract, staging URL, WS events |

Why this split: Cristea carries the hardest mobile-systems work (native code, sensors, data labelling). Cristea also owns all RN UI, including the building standings and leaderboards screens. To balance that, Ionut carries all server and ops work plus the quality pipeline: the release APK workflow, the battery measurement runs and the evaluation charts. Ionut's admin panel is server-rendered (SQLAdmin), so it stays with Ionut.

### 9.1 Repository layout

```
/app              React Native app (Cristea, all of it including features/{building,leaderboard})
/app/android      Kotlin native module and service (Cristea)
/server           FastAPI, Alembic, Celery (Ionut)
/infra            compose files, Caddy, monitoring, deploy.sh (Ionut)
/contracts        openapi.yaml, WebSocket event schemas (shared)
/traces           labelled sensor traces and labels.csv (Cristea), used by Kotlin tests and server tests
/docs             evaluation.md, runbook.md, devices.md, privacy notice, report material
```

### 9.2 Working rules

- Contract first. Week 1 ends with a reviewed `openapi.yaml`. Cristea generates the TS client from it; Ionut implements against it. Contract changes are PRs that touch `openapi.yaml`, reviewed by the other member.
- One branch per feature, PR into `main`, the other member reviews, CI green before merge.
- Two 20-minute syncs a week: Monday plan, Thursday integration. Friday: tag a demoable build.
- Each member can unblock the other with fakes. Ionut owns a fake-segment script that posts valid segments without a phone and ships it in Week 1. Cristea runs a mock server generated from the OpenAPI file (for example Prism) for UI work.
- Cristea hands over a runnable app shell (navigation, generated API client, auth stub) by the end of Week 1, so Ionut's screens are never blocked on it.
- CI checks that the server responses match `openapi.yaml` (contract tests), so the mock and the real server cannot drift apart silently.

### 9.3 Integration points

About 85% of the work is independent. These are the moments that need both of you. Everything else runs in parallel against fakes.

| When | What | Who | Done when |
|---|---|---|---|
| Week 1, first 2 days | Review and freeze `openapi.yaml` and WS event schemas | Both | PR merged with both approvals |
| Week 1, end | App shell and API client handed over; fake-segment script shipped; cloud provider chosen | Cristea, Ionut, both | Ionut runs the shell; Cristea posts a segment with the script |
| Week 2 | Staging URL live, so Cristea can switch from the mock to the real server | Ionut, then Cristea | Sign-in works on a phone against staging |
| Week 3, Wednesday | First real end-to-end test: one real climb through the real service, API and database | Both | A real climb appears as `verified` and the building owner changes; ugly is fine |
| Week 4 | Notifications (event feed and replay on the server, socket and local notification in the Kotlin service, tap to open) | Pair | Phone 2 gets a notification when phone 1 flips a building |
| Any week | Contract change | Author, then the other reviews | `openapi.yaml` PR approved |
| Weeks 5 and 6 | Threshold tuning loop: Cristea's trace results to Ionut's config table | Both | New thresholds live through `GET /v1/config` without a deploy |

Dependency risks to watch: a fake only behaves like the spec, so real code may differ at integration time. The contract tests above and the Week 3 Wednesday check exist to catch that early. Server plausibility thresholds are guesses until Cristea's tuning produces real numbers.
- Test devices: at least 2 Android phones with a barometer. Record exact models in `/docs/devices.md`.
- Docs rule: if you add an endpoint, table, env var or threshold, update this file or `/contracts` in the same PR.

---

## 10. Six-week plan

Scope for 6 weeks (ours): the full climb-to-claim loop, live map, push, admin panel, share cards, fallback, monitoring, pilot, evaluation. Raids, achievements, iOS, LiteRT and corporate mode are cut unless every Week 5 exit criterion is green early.

### Week 1: Foundations and contract

Goal: both sides can build and run; contract frozen; first sensor traces recorded.

**Cristea**
- Init RN (TypeScript) app: navigation shell (Auth and Main), lint, prettier, Jest, pre-commit hooks. Pin the RN version. By the end of the week: generate the TS API client from `openapi.yaml`, wire an auth stub, and hand Ionut a runnable shell (he runs it against staging).
- Kotlin module `FloorSensors` skeleton: `startLogging(label)`, `stopLogging()`, event emitter, permission requests (`ACTIVITY_RECOGNITION`, notifications, `FOREGROUND_SERVICE_HEALTH`).
- Foreground service (type `health`) with persistent notification, registering `TYPE_PRESSURE` and `TYPE_STEP_DETECTOR`.
- Sensor logger screen: record labelled traces (`stairs_up`, `stairs_down`, `elevator_up`, `walk_flat`, `shake`, `blow`, plus placement `pocket`, `hand`, `bag`). Save as CSV or JSON with device model, `has_barometer`, timestamps. Export through the share sheet.
- Record at least 20 labelled traces in a faculty building on 2 devices. Commit them to `/traces` with `labels.csv`.
- Write `/docs/devices.md`.

**Ionut**
- Scaffold `/server` and `/infra`. Review the ER model in section 5.
- Alembic baseline: `user`, `device`, `team`, `season` (tstzrange plus exclusion constraint), `team_membership`, `building` (PostGIS polygon, GiST), `refresh_token`.
- Write `openapi.yaml` for all endpoints in section 6 and the WebSocket event schema. Review with Cristea.
- FastAPI skeleton: `/healthz`, config, structured JSON logging.
- GitHub Actions: lint and pytest on PR, multi-stage multi-arch (amd64 and arm64) Docker build, push to GHCR.
- Set up the Azure budget alert first (7.2), then provision the VM, encrypted data disk and firewall rules, and harden it (7.1). Docker Compose with Caddy and TLS. Domain.
- Ship the fake-segment script (posts valid segments with no phone) and a Prism mock config for Cristea.
- ~~Create the Firebase project for FCM~~ Dropped on 2026-10-29: the course does not allow Firebase. Notifications use our own channel (7.2.1).

Exit: `/healthz` answers over HTTPS; `openapi.yaml` merged; the app installs on both phones; at least 20 labelled traces in the repo.

### Week 2: Auth, check-in, detection algorithm

Goal: a user can sign in and check in; the segmenter detects climbs offline on recorded traces.

**Cristea**
- Segmenter v1 in Kotlin (pure, no Android imports): pressure low-pass or median smoothing (window in seconds; real rates are 10 to 25 Hz, and step events can lag pressure by 300 ms), ascent-window detection (seconds to minutes), features `ascent_m`, `duration`, `vert_speed_mps`, `steps`, `steps_per_m`, and the pressure-steps match flag.
- Rules classifier v1 (stairs, elevator, other) using the starting thresholds in 3.3. Reject shake and blow patterns.
- JUnit trace-replay harness over `/traces` that prints a confusion matrix. Put baseline numbers in `/docs/evaluation.md`, set the CI precision threshold, and wire the harness into GitHub Actions as the trace-replay gate.
- Auth screens: e-mail, OTP entry, team choice. Keystore token storage, refresh interceptor with rotating refresh token. Generated TS API client wired in.
- Check-in screen: QR scanner and the one-shot geolocation path. The QR scanner is built, but its phone tests (scan, camera permission off) move to Week 3.

**Ionut**
- Auth: e-mail OTP (domain allow-list, 10-minute expiry, 5 attempts, hashed codes), JWT access plus rotating refresh with family reuse detection, device registration, age and terms confirmation.
- Team and season endpoints; join once per season.
- `POST /v1/checkins`: verify the HMAC-signed rotating QR token and its window; geofence path with `ST_Contains` / `ST_DWithin` 30 m; insert the check-in with a 90-minute range.
- Script that generates printable entrance QR codes. Printing the codes and the phone test with them move to Week 3.
- Seed data: 2 real buildings (footprints only), 4 to 5 teams, one active season.
- Tests: auth flow, OTP abuse, token reuse, check-in valid, expired and forged.
- Staging deploy from `main` (GHCR pull, `deploy.sh`), SOPS and age secrets to `/run/secrets`.

Exit: on a real phone: sign up, pick team, check in by location, see "Checked in: Building X, 89 min left". The entrance-QR scan moves to Week 3. The segmenter produces a confusion matrix on the traces.

### Week 3: Core pipeline, background service, claims (critical path)

Goal: a real stair climb in a building becomes points on the server.

**Cristea**
- Wire the segmenter into the live service: real sensor events, wake-lock strategy, sampling rate selection (10 to 25 Hz), batching to save battery.
- Native Room/SQLite outbox: segments with client UUID, status, check-in id, `has_barometer`. Module API `getPending(limit)` and `markSynced(ids)`.
- Attribute segments to the building of the active check-in.
- JS sync worker: batched `POST /v1/segments` with `Idempotency-Key`, exponential backoff with jitter, per-segment accepted or rejected handling. Triggered by a WorkManager job that wakes the JS worker through Headless JS, and on app foreground.
- Status screen: service running, active check-in, last segment, pending count, last sync result, "Sync now", offline state, battery-optimisation hint.
- Sign out button on Home: call `endSession()` (`app/src/auth/session.ts`), which clears the tokens and team flag and returns to sign-in. Needed to retest sign-in on a phone without clearing app data. Also call `POST /v1/auth/logout` with the refresh token, best-effort (added 2026-11-08), so the old token stops working; clear the tokens whatever the answer. Sign-out deletes segments not yet uploaded and clears the active check-in, so a different user cannot inherit them.
- Verify the service survives screen-off and app swipe-away on both phones. Log a "sessions with gaps" metric, on the phone only in Week 3; it needs an upload endpoint before the pilot.
- Carried over from Week 2: phone tests of the entrance-QR check-in (scan a printed code, "Checked in: ..., 90 min left"; camera permission off shows the settings message; airplane mode shows the connection error). Needs Ionut's printed codes for both buildings.

**Ionut**
- Migrations: `climb_segment` (monthly range partitions, PK `(id, started_at)`, CHECKs), `segment_receipt` (idempotency), `fraud_flag`, `team_building_score`, `building_claim`, the indexes in 5.3, the next-month partition job.
- `POST /v1/segments`: Pydantic strict batch; server plausibility rules (speed, cadence, steps/m, pressure-steps match, overlap, per-user rate); status `verified` or `rejected`; `fraud_flag` for rejects.
- Claim transaction as in 3.1, with a concurrency test (parallel climbs in one building).
- Scoring: points per verified stair step with diminishing returns per hour.
- Valkey: `ZINCRBY` leaderboards, `PUBLISH building_flipped`, token bucket (60 uploads/hour).
- `GET /v1/buildings/{id}/standings` (owner and team standings in one query) and `GET /v1/leaderboards`.
- `GET /v1/buildings` (in the contract, not built yet): the app needs it to show building names after a check-in.
- Fake-segment script. Replay `/traces` through the server plausibility rules as a pytest case.

Wednesday check: run one real climb through the real service, API and database as early in the week as possible, even if it is ugly. Surprises (field names, time zones, auth edges) surface here.

Exit: walk up real stairs with the phone in a pocket; the segment lands in the DB as `verified`; team score and `building_claim` update; a duplicate upload is a no-op.

### Week 4: Live game UI, push, anti-cheat (all RN screens are Cristea's)

Goal: the loop is visible and social.

**Cristea**
- WebSocket connection manager (auth, reconnect, resume) exposed as a hook for the game screens.
- Building standings screen (`react-native-svg`): team shares in team colours from `GET /v1/buildings/{id}/standings`, live updates from `building_flipped`, Reanimated colour-flip animation.
- Leaderboards screen: individual, team, building tabs; season selector.
- Home screen: current check-in, today's stair steps and metres, pending-sync indicator.
- Personal history screen with the reason for each rejected segment.
- Barometer-less fallback: detect `has_barometer=false`, QR-sticker-on-landing flow ("scan at the stairs of building X") with local rate limit.
- Onboarding: safety copy (no running), permission explanations, per-manufacturer battery-optimisation guide.
- Classifier tuning pass 1 with new real-world traces (pocket, bag, hand, going down, flat walking). Record new precision and recall. Decided 2026-11-17: pass 1 runs on the 21 existing real traces; no new traces were recorded this week.
- Contract 0.8.0-draft (added 2026-11-17, Cristea writes it, Ionut reviews): `reason` on `SegmentRecord`, needed by the history screen, and `GET /v1/seasons`, needed by the season selector.

**Ionut**
- WebSocket hub in the API: auth on connect, Valkey pub/sub fan-out so two replicas share events.
- Notifications (7.2.1): `game_event` table written in the claim transaction, replay of missed events on WebSocket connect (`since`), `GET /v1/me/events` (the per-user notification rate limit is dropped, see 7.2.1). Pair with Cristea on the socket in the Kotlin service, the local notification and the tap that deep-links to the building screen.
- Landmarks progress (Eiffel Tower style conversion) in `GET /v1/me/season-stats`.
- `POST /v1/landing-scans` with strict rate limits (1 per user per building per 10 minutes, 6 per user per hour; 12 credited per user per day since W5-10, 2026-12-06). Needs a valid check-in; worth 20 points (`LANDING_SCAN_POINTS`), counted in ownership and leaderboards (decided 2026-11-19).
- Anti-cheat v2 is flag-only (`device_burst`, `device_shared`, `identical_segment`, `impossible_sequence`): no new rejection reason (decided 2026-11-19).
- Anti-cheat v2: per-device limits, repeated identical segment detection, impossible-sequence checks (climbs in two buildings too close in time), fraud flag reasons.

Exit: two phones on different teams: phone 1 climbs, phone 2's building standings flip live and phone 2 gets a notification. The barometer-less path works on a device or an emulator flag.

### Week 5: Admin, share cards, monitoring, operability

Goal: feature complete and operable.

**Cristea**
- Share cards (9:16): building standings, personal stats, "building flipped" moment. Rendered with `react-native-view-shot`, sent via the Android share sheet. Reuses the standings component from Week 4.
- Season results screen and a "season paused" banner when the server switch is on. Changed 2026-11-29: the banner reads "The season is paused. Climbs made now don't count until it resumes.", because a pause stores uploads as rejected `season_inactive`.
- Offline and error states everywhere: no network, expired token, 5xx, camera denied, missing sensor.
- Accessible contribution mode behind a flag and non-shaming elevator wording (agree rules with Ionut). Decided 2026-11-26: the flag is a setting on the You tab, "I can't use stairs", stored on the phone; it turns on the existing landing-scan path (20 points per scan, Ionut's server value) on any phone, barometer or not. No walking-step points and no server change. Ionut confirms the rules in the PR review.
- GDPR: in-app privacy notice, export my data, delete my account, under-18 gate. Decided 2026-11-26: the under-18 gate is the sign-in checkbox and the server's 403 (done in Week 2); the notice text lives in `docs/privacy.md` and in the app; the export is saved unchanged as a JSON file through the share sheet (changed 2026-11-29: the file, `floorwars-export-{YYYY-MM-DD}.json`, is deleted from the app cache after sharing through a new native `deleteCacheFile`); delete is a confirm sheet, then `DELETE /v1/me`, then sign-out.
- Remote check-in (decided 2026-11-25): pick a building from a list and climb anywhere, home included. New `POST /v1/checkins` method `pick` (`building_id`); check-ins last 24 h (`checkin_ttl_s` 86400); a 24 h cooldown on switching building, for every method (403 `building-locked`). QR stays as the quick check-in at the faculty; the geofence button leaves the app. The `impossible_sequence` flag goes, since the check-in building no longer says where the user is. Contract change reviewed by Ionut. Spec: `cristea/week_5/remote_checkin.md`. The same PR updates the 90-minute and "QR or geofence" lines in sections 1, 2, 3, 5, 6 and the glossary. Decided 2026-11-26: Cristea's session builds the server half from the spec and Ionut reviews it; `Checkin` gains `switch_locked_until`, so the app shows the unlock time before a 403; the app drops the location library, both location permissions and the location copy (the server geofence endpoint stays).
- Classifier tuning pass 2. Thresholds move into a structure that the server `config` table can override via `GET /v1/config`. Decided 2026-11-26: pass 2 runs on the 21 existing real traces; the Kotlin values are the defaults (elevator speed 0.5 m/s, at most 10 steps per metre, ascent 2 to 120 m), and an override field that is missing or out of bounds keeps the default. Changed 2026-11-29: the bounds are inclusive and the window bound is 1 to 200 s, not 600 s, because the phone's live segmenter sees 240 s of data.
- Contract 0.10.0-draft (added 2026-11-26, Cristea writes it, Ionut reviews): the `pick` check-in, 24 h check-ins, `switch_locked_until` and 403 `building-locked`; optional `paused` on `Season`; `GET /v1/seasons/{id}/results` for the season results screen; `ClassifierConfig` examples set to the Kotlin values, plus `min_ascent_m` and `max_ascent_m`. Changed 2026-11-29: Ionut's 0.10.0-draft (PR #97) carries `paused`, the results endpoint and the examples; Cristea's 0.11.0-draft on top of it adds the check-in parts and the ascent bounds. The results screen reads the user's rank and points from `GET /v1/me/season-stats`.
- Week 4 finish (carried over 2026-11-26): the real-server switch, the two-phone checks and the tester APK from `cristea/week_4/finish_week_4.md`, after Ionut's Week 4 deploy; `DEV_SKIP_SIGN_IN` set to `false` before the pilot.

**Ionut**
- Admin panel (SQLAdmin, IP-allowlisted through Caddy `remote_ip`, admin flag on the user, no JWT claim): edit building footprints (GeoJSON), create seasons, assign teams, review and resolve fraud flags, "season paused" switch.
- Versioned classifier-threshold `config` table and `GET /v1/config`.
- Battery measurement runs (moved from Cristea): drain per hour over 3 hours, service on vs off, on both devices, using Cristea's build with the service toggle. Record in `/docs/evaluation.md`.
- Season close transaction with results snapshot. Celery scheduled jobs: season rollover (closes ended seasons only; an admin creates the next), partition creation. Digests are cut from Week 5.
- `GET /v1/me/export` and `DELETE /v1/me` (cascade). Retention job that drops partitions older than 12 months and calls `segments.repository.purge_rejected` (rejected `segment_receipt` rows and resolved `fraud_flag` rows older than 30 days, unresolved flags older than 365 days; verified receipts stay).
- Caddy rate limits. Security review: CORS, validation bounds, secrets, dependency scan, Trivy gate.
- Monitoring: Prometheus, Grafana, Loki + Alloy, Alertmanager to Discord, the custom metrics in 7.8, and one Grafana dashboard for the demo.
- pgBackRest to the off-site target and one restore drill. `deploy.sh rollback` rehearsal. `docs/runbook.md`.
- k6 load test on `POST /v1/segments` and WebSocket.

Exit: an admin can create a season and a building from the panel without SQL; Grafana shows live metrics; a share card exports from a real session; one backup restore proven.

### Week 6: Pilot, evaluation, final demo

Goal: real data from real users; numbers for the report; frozen release.

**Both**
- Pilot with 15 to 30 students in 1 or 2 buildings (the PDF targeted 30 to 50 in 2 buildings; scale to what we can recruit). Distribute the APK through GitHub Releases, run an onboarding session, open a WhatsApp or Discord group, run a short "Faculty Wars Week" mini-season.
- Daily triage: crashes, fraud flags, sessions with gaps, battery-kill reports per phone maker.
- Bug-fix freeze at mid-week. Signed release build, tagged `v1.0`.
- Final report and presentation (outline in section 14).

**Cristea**
- Pilot ground truth: a short in-app "was this a stair climb?" prompt on a sample, plus labelled walks with volunteers.
- Evaluation analysis: precision, recall and F1 per class, per device model, per placement; barometer coverage; sessions-with-gaps rate. Write the interpretation in `/docs/evaluation.md`; Ionut produces the charts and tables.
- Final threshold tuning with Ionut through the config table. Re-run all traces in CI.
- Crash-free check, UX polish, and a release candidate APK for Ionut's release workflow.
- Demo script: check in, climb, faculty colour takes the building, rival gets a notification.

**Ionut**
- Pilot operations: watch Grafana and Alertmanager, fix server issues, tune plausibility rules from real fraud flags.
- Signed release APK workflow (moved from Cristea): keystore as an encrypted secret, build, attach to GitHub Releases, tag `v1.0`.
- Evaluation charts and tables (moved from Cristea): confusion matrices, per-device and per-placement charts and the battery results, generated from Cristea's trace-replay output and labels.
- Metrics queries for the report: users, climbs, stair steps, flips per building, accepted vs rejected, WebSocket uptime.
- Freeze production, verify backups, rehearse `deploy.sh rollback`.
- Live Grafana dashboards and the data feed for a wall-screen view of the building standings (Cristea builds the view from the standings component).
- Report sections: architecture, DB design, deployment, security and privacy, monitoring.
- Rehearse the demo twice with a failure plan (pre-recorded video, local fallback server).

Exit: signed APK on GitHub Releases; evaluation report with precision and recall; live dashboard; demo rehearsed.

Decided 2026-12-07 (Cristea, `cristea/week_6/week_6_prompt.md`): the demo is Thursday 2026-12-10 and no pilot with outside testers runs before it. The ground-truth prompt is a Yes/No line on History rows, stored through `PUT /v1/me/segments/{segment_id}/label` (contract 0.12.0-draft, table `segment_label`, in the export, deleted with the user), built and deployed by Cristea. The wall-screen view is an in-app landscape screen reached from Building, reading `GET /v1/buildings/{id}/standings` and the existing socket, so it does not wait for a data feed. The evaluation write-up uses the existing traces; no third tuning pass. The crash-free check is `adb logcat` on both phones through the demo run. Not built: the battery-run service toggle.

### Summary table

| Week | Cristea | Ionut | Integration gate |
|---|---|---|---|
| 1 | RN shell, native sensor logger, first traces | Schema v1, OpenAPI, CI, VM and TLS | `/healthz` over HTTPS; contract merged |
| 2 | Segmenter v1, replay harness, auth and check-in UI | Auth, check-in, seed data, staging deploy | Sign up, then check in on a device |
| 3 | Live service, outbox, sync | Segments API, plausibility, claim transaction, Valkey | Real climb becomes a verified claim |
| 4 | WS manager, building standings and leaderboards UI, history, fallback, tuning 1 | WS hub, event feed and notifications, anti-cheat v2 | Two phones: live flip and notification |
| 5 | Share cards, GDPR UI, offline states, tuning 2, remote check-in | Admin panel, config table, battery runs, monitoring, backups, k6 | Feature complete, operable |
| 6 | Pilot ground truth, evaluation analysis, UX polish | Pilot ops, metrics, release APK workflow, evaluation charts, freeze, demo infra | Pilot done, final demo |

---

## 11. Evaluation plan

The project produces measurable results rather than screenshots. These numbers go in the final report.

| Metric | How | Owner |
|---|---|---|
| Classifier precision, recall, F1 per class (stairs, elevator, other) | Hand-labelled traces and pilot ground truth; confusion matrix | Cristea (analysis), Ionut (charts) |
| Same, split by device model and by phone placement | Same data, grouped | Cristea |
| Barometer coverage | Share of pilot devices with `has_barometer = true` | Cristea |
| Battery cost per hour | 3-hour runs with service on vs off on both test phones | Ionut |
| Sessions with gaps | Fraction of check-in windows where the service was killed | Cristea |
| Upload latency | Segment `started_at` to server accept | Ionut |
| Accepted vs rejected segments, fraud flags by rule | Prometheus counters and `fraud_flag` | Ionut |
| Flips per building, active users, climbs | Report queries | Ionut |
| API load behaviour | k6 results | Ionut |
| Backup restore | Restore drill log | Ionut |

CI gate: the trace-replay suite fails the build if precision drops below the agreed threshold. Set the threshold after the first baseline in Week 2.

---

## 12. Risks and mitigations

| Type | Risk | Mitigation |
|---|---|---|
| Technical | Budget phones lack a barometer. | QR-landing fallback; record `has_barometer` per device and report coverage. |
| Technical | Phone-maker battery optimisers kill background services. | Foreground service with persistent notification; in-app guide per manufacturer; a "sessions with gaps" metric. |
| Technical | Pressure noise from doors, HVAC or stairwell wind. | Short windows, smoothing, the requirement that ascent correlates with steps; tune on pilot data. |
| Technical (RN) | RN JS runtime is killed in the background. | Sensing, segmentation and the outbox live in the Kotlin service. JS only consumes. |
| Technical (RN) | Kotlin is a bigger share than planned. | Keep the module API small. Cristea owns it. |
| Technical (RN) | RN upgrade friction with native code. | Pin the version in Week 1; no upgrades. |
| Schedule | Week 3 is the critical path (service plus claim transaction). | Both build against `/traces` and the fake-segment script so neither blocks. |
| Schedule | Scope creep. | Raids, achievements, iOS, LiteRT only after the Week 5 exit is green. |
| Operational | Server down during exams or holidays. | Alertmanager to Discord, external uptime check, on-call rota with a runbook, tested restores, "season paused" switch. |
| Market | Novelty fades after week one. | Short seasons, raids (stretch), captains, the B2B pivot, which does not depend on viral growth. |
| Privacy | Activity and location data could profile students. | Minimisation, no continuous GPS, retention limits, export and delete. |
| Ethical | Students with disabilities or injuries are excluded from a stairs-only game. | Accessible contribution mode; wording that never shames elevator use. |
| Ethical / safety | Competition encourages running on stairs. | No speed rewards, hourly caps, safety copy in onboarding. |
| Integrity | Cheating through emulators, modified clients or phones handed to friends. | Server-side plausibility, per-device limits, admin-reviewed fraud flags, Play Integrity as a stretch. |
| Infra | Cloud credit runs out, or a forgotten resource drains it. | Budget alert on day one, `docs/cost.md`, delete unused resources, backups with tested restores so a move to another VM or provider is a restore. |
| Infra | Without Google's push service, notifications reach a phone only while its session runs or at its next poll. | Event feed with replay, so nothing is lost; measure the delay and report it (7.2.1). |

---

## 13. Launch, marketing, monetization

### 13.1 Marketing plan (PDF)

- Platforms: TikTok and Instagram Reels (primary, campus content); Discord or WhatsApp communities per faculty for coordination; r/Romania or r/timisoara for launch posts.
- Launch campaign "Faculty Wars Week": a one-week season at the start of a semester. A live building map runs on a screen in a busy hallway or canteen (with the faculty's permission). Student organisations act as team captains. The faculty holding the most floors at the end wins a sponsored prize (pizza for the year group, or a trophy that physically moves to the winning building). Daily recap reels follow the shifting map.
- Recurring "Building Flip of the Week": a 15-second vertical video. A building standings view animates colour changes over the week, cut with point-of-view stair-climb footage and one statistic ("the building changed hands 11 times"). The standings animation is exported from the app's own UI, so the format costs minutes.
- Hashtags: `#FloorWars`, `#FloorWarsUPT` (one tag per campus), `#TakeTheStairs`.
- Meme formats: "elevator people vs stair people", "POV your faculty just lost the building".
- Each faculty gets a captain role that can call raids (stretch); captains become micro-influencers.

### 13.2 Monetization (PDF, not part of the 6-week build)

| Rank | Model | Price estimate | Who pays | Notes |
|---|---|---|---|---|
| 1 | B2B building challenges (corporate wellness) | EUR 300 to 800 per 4-week challenge, or EUR 1 to 2 per employee per month | HR and well-being managers at large employers | Same product with private leagues; no hardware to install (StepJockey's main friction). Hosting is free, so any deal is margin. |
| 2 | Sponsored seasons on campuses | EUR 200 to 1,000 per season | Sports brands, local gyms, food-delivery or mobility brands | Sponsor logo on the season map and prizes. Exclude brands that conflict with the health message. |
| 3 | Cosmetic in-app purchases | EUR 0.99 to 2.99 | Engaged students | Team banners, building skins, profile frames. Never pay-to-win. |
| 4 | Captain / organiser tier | EUR 2.99 per month | Student organisations, event organisers | Custom events, private brackets, statistics export. |
| 5 | Aggregated facility insights | Bundled with B2B | Facility managers | Building-level stair-use trends only, published when at least 20 users contribute; never individual data. |
| 6 | Ads | n/a | n/a | Not recommended: low revenue at this scale and it erodes the healthy-campus brand. |

Running cost: covered by the student cloud credit during the course (Azure VM, storage, outbound e-mail). After the credit ends, expect a small monthly bill; estimate it in `docs/cost.md` after Week 1. The PDF assumed EUR 0 on an Oracle free VM; that no longer holds. APK distribution through GitHub Releases during the course.

---

## 14. Presentation outline and academic angle

### 14.1 Slide outline (PDF)

| # | Slide | Key message |
|---|---|---|
| 1 | FloorWars: take the stairs, take the building | A campus territory game powered by the barometer already in every phone. |
| 2 | The problem nobody gamified | Stair challenges exist, but they rely on paper logs or NFC hardware; personal floor counters have no social pull. |
| 3 | The insight: one floor is about 0.38 hPa | Phone sensors can tell stairs from elevators with no hardware installed in buildings. |
| 4 | Demo storyboard | Check in, climb, your faculty's colour takes the building, the rival team gets a notification. |
| 5 | Market and competitors | StepJockey, health apps, manual challenges: what each lacks and where FloorWars sits. |
| 6 | Why this is academically solid | Sensor fusion under noise, a measurable classifier (precision and recall on labelled climbs), adversarial anti-cheat, background-execution constraints. A mobile systems problem, not a CRUD app. |
| 7 | Engineering decisions | PostgreSQL 18 + PostGIS, monthly partitions, row locks for claims, pgBackRest PITR; Docker multi-stage builds, Caddy TLS, GitHub Actions, Prometheus and Grafana; rotating refresh tokens. |
| 8 | Architecture and data flow | Phone, outbox, idempotent batch API, transactional claim update, WebSocket broadcast. |
| 9 | Go-to-market and business model | Faculty Wars Week launch; B2B office challenges; infrastructure on Azure student credit, with a cost estimate for after the course. |
| 10 | Plan, risks and evaluation | Milestones, a pilot, and the evaluation metrics we will report. |

### 14.2 Why it works for the course (PDF)

- Technical depth where the course focuses: sensor fusion, signal processing, background execution under Android power management, and on-device classification. Results are measurable (detection precision and recall, battery cost per hour, upload latency).
- Defensible gap: hardware-free verified stair detection plus building-level territories does not exist in the products surveyed. The anti-cheat layer makes it an applied security and data-integrity exercise.
- Real-world relevance: a health intervention with a plausible B2B market, and a campus pilot yields real data that could support a paper or thesis chapter.
- Ranking in the PDF's comparison of five ideas (complexity 3, novelty 5, marketability 4, monetization 3, engineering depth 5). FloorWars won because it combines the highest novelty with moderate build risk and puts the phone's sensors at the centre of the project. Runner-up was ThenAgain (rephotography).

---

## 15. Appendix

### 15.1 Original milestone plan (PDF) and how we compressed it

The PDF planned about 14 teaching weeks for 3 to 4 people, starting 19 October 2026 with a winter-break pause:

| Milestone | Dates | Content |
|---|---|---|
| M1 Foundations | 19 Oct to 1 Nov | ER model, Alembic baseline, auth, health endpoint, Oracle VM (we use an Azure VM), CI, Caddy TLS, sensor logger app |
| M2 Core pipeline | 2 to 15 Nov | `climb_segment` partitioned, scores, claims, seed data for 2 buildings, check-in and segment upload, staging, SOPS, pgBackRest, foreground service, segmenter, classifier v1, outbox and sync |
| M3 Game loop | 16 to 29 Nov | Claim transaction with row locks, fraud flags, leaderboards, WebSocket flips, push, production deploy with manual approval and auto-rollback, monitoring, building standings UI, QR check-in, share cards |
| M4 Hardening | 30 Nov to 13 Dec | First restore drill, EXPLAIN ANALYZE, rate limits, admin panel, export/delete, k6, Trivy, runbook, QR fallback, offline states, battery measurements |
| M5 Pilot | 14 to 20 Dec and 5 to 17 Jan | Season results snapshot, threshold tuning via config table, on-call rota, pilot with 30 to 50 students in 2 buildings, classifier evaluation |
| M6 Final demo | Last teaching week | Final metrics, frozen release, live dashboards, presentation and report |

Our 6 weeks map onto this as: Week 1 = M1, Week 2 and 3 = M2, Week 4 = M3, Week 5 = M4, Week 6 = M5 and M6 in a smaller form.

### 15.2 What we cut or shrank relative to the PDF

- Pilot size (15 to 30 instead of 30 to 50) and duration (about one week instead of weeks across the winter break).
- Monetization, iOS, raids, achievements, Play Integrity, LiteRT model, corporate mode are not built.
- Play Console internal track is optional; APKs ship through GitHub Releases.
- Production-grade extras shrink if time runs out in this order: k6 load test, Trivy gate tuning, query-plan review, second restore drill. Not cut: backups with one tested restore, rollback script, monitoring basics.

### 15.3 Open decisions

| Decision | Owner | By |
|---|---|---|
| Which two buildings and faculties for seed data and the pilot | Both | Week 1 |
| Confirm the Azure for Students credit amount and eligibility | Ionut | Week 1 |
| Domain: student-pack domain or a cheap one | Ionut | Week 1 |
| Exact university e-mail domain(s) for the allow-list | Ionut | Week 2 |
| Background sync trigger: decided 2026-11-06, WorkManager from the native module, waking the JS worker through Headless JS | Cristea | Week 3 |
| Point values and diminishing-returns curve | Both | Week 3 |
| CI precision threshold for the trace-replay gate | Cristea | Week 2 |
| Accessible contribution mode rules. Cristea's position 2026-11-17: the app shows the `points` the server returns for a landing scan and computes none; the per-scan value is Ionut's server setting. Decided 2026-11-19 (Ionut): 20 points per landing scan. Decided 2026-11-26 (Cristea): the mode is the You-tab setting "I can't use stairs", which turns on landing scans on any phone; no walking-step points. Ionut confirms in the Week 5 review | Both | Week 5 |
| Bring a third person for the pilot logistics (captains, recruiting)? Cristea's position 2026-11-17: no. Decided 2026-11-20 (Ionut): no third person for the pilot | Both | Week 4 |

### 15.4 Glossary

| Term | Meaning |
|---|---|
| Segment | One detected ascent window with its features and classification. |
| Claim | The current owner of a building in a season. |
| Flip | A change of building owner. |
| Check-in | A 24-hour context that says which building the user's climbs count for. |
| Outbox | Local queue of segments waiting to upload. |
| Plausibility rules | Server checks on speed, cadence, steps per metre, pressure-steps match and rate. |
| Season | A two-week competition round (one week for the launch). |
| Raid | Stretch feature: one-hour team event with double points. |
| RPO / RTO | Maximum data loss / maximum time to recover. |
| PITR | Point-in-time recovery from WAL archives. |
| SOPS + age | Tools for encrypted secrets stored in git. |

### 15.5 Sources (from the PDF, FloorWars-relevant)

Competitors and context: StepJockey (gov.uk case study); Sahha guide to floors climbed; UBC Pick Your Peak; UCL Bentham Conquers Ben Nevis; Vantage Fit stair challenge guide.
Stack and prices: postgresql.org (18.x current; 19 in beta as of September 2026); PostGIS 3.6 release notes; GitHub Student Developer Pack offers (September 2026). The PDF also cited Oracle Cloud Always Free limits and Hetzner prices; we no longer use them.
Azure credit terms and instance prices were not in the PDF: check Azure's pages and calculator before relying on them. Re-check every price, quota and version.
