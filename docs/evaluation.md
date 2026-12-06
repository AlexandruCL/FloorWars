# Evaluation

Results of the segmenter and rules classifier on recorded traces (plan section 10, Week 2, and section 11).

## Confusion matrix

How to produce it: `cd app/android && ./gradlew test`. `TraceReplayTest` (`app/android/app/src/test/java/com/floorwars/floorsensors/classifier/TraceReplayTest.kt`) runs `Segmenter` and `Classifier` on every CSV in `fixtures/synthetic/` and `traces/`, and prints one matrix per folder with per-class precision and recall, then one `miss` line per misclassified trace with its segments. A second test prints the same matrices with a `/config` override equal to the defaults and fails if any verdict differs (tuning pass 2). It only reads those folders.

Rules used for each trace:

- Expected class, from the label: `stairs_up` is STAIRS, `elevator_up` is ELEVATOR, and `stairs_down`, `walk_flat`, `shake` and `blow` are OTHER.
- Predicted class: STAIRS if any segment is STAIRS, else ELEVATOR if any segment is ELEVATOR, else OTHER.
- The label and placement come from the CSV header and must match the file's row in the folder's `labels.csv`; the test fails otherwise.

Real traces (`traces/`), the evaluation set:

```
Trace replay: traces, 21 files
true label      STAIRS  ELEVATOR     OTHER  expected
stairs_up            3         0         0  STAIRS
stairs_down          0         0         4  OTHER
elevator_up          0         2         0  ELEVATOR
walk_flat            0         0         6  OTHER
shake                0         0         3  OTHER
blow                 0         0         3  OTHER
class              precision          recall
STAIRS            1.00 (3/3)      1.00 (3/3)
ELEVATOR          1.00 (2/2)      1.00 (2/2)
OTHER           1.00 (16/16)    1.00 (16/16)
```

Synthetic fixtures (`fixtures/synthetic/`), a regression check only, not evaluation:

```
Trace replay: fixtures/synthetic, 24 files
true label      STAIRS  ELEVATOR     OTHER  expected
stairs_up            4         0         0  STAIRS
stairs_down          0         0         4  OTHER
elevator_up          0         4         0  ELEVATOR
walk_flat            0         0         4  OTHER
shake                0         0         4  OTHER
blow                 0         0         4  OTHER
class              precision          recall
STAIRS            1.00 (4/4)      1.00 (4/4)
ELEVATOR          1.00 (4/4)      1.00 (4/4)
OTHER           1.00 (16/16)    1.00 (16/16)
```

## Tuning pass 1 (2026-11-17)

Pass 1 ran on the existing traces by Cristea's decision (2026-11-17): no new traces were recorded this week, so the set is the 21 real traces in `traces/` plus the 24 synthetic fixtures, the same files as the baseline. Run at `525f002` (`main`) on branch `feat/w4-tuning`, before any change.

Per-label trace counts, real (`traces/`): stairs_up 3, stairs_down 4, elevator_up 2, walk_flat 6, shake 3, blow 3 (21). Synthetic (`fixtures/synthetic/`): 4 per label (24). The split by phone is in the Baseline table below.

`python tools/validate_traces/validate.py traces`: 20 PASS, 1 FAIL (`walk_flat_hand_20261028T215936Z`, check 5, step rate 0.32 Hz, accepted on 2026-10-29), the same as on 2026-11-02.

Real traces (`traces/`):

```
Trace replay: traces, 21 files
true label      STAIRS  ELEVATOR     OTHER  expected
stairs_up            3         0         0  STAIRS
stairs_down          0         0         4  OTHER
elevator_up          0         2         0  ELEVATOR
walk_flat            0         0         6  OTHER
shake                0         0         3  OTHER
blow                 0         0         3  OTHER
class              precision          recall
STAIRS            1.00 (3/3)      1.00 (3/3)
ELEVATOR          1.00 (2/2)      1.00 (2/2)
OTHER           1.00 (16/16)    1.00 (16/16)
```

Synthetic fixtures (`fixtures/synthetic/`), regression check only:

```
Trace replay: fixtures/synthetic, 24 files
true label      STAIRS  ELEVATOR     OTHER  expected
stairs_up            4         0         0  STAIRS
stairs_down          0         0         4  OTHER
elevator_up          0         4         0  ELEVATOR
walk_flat            0         0         4  OTHER
shake                0         0         4  OTHER
blow                 0         0         4  OTHER
class              precision          recall
STAIRS            1.00 (4/4)      1.00 (4/4)
ELEVATOR          1.00 (4/4)      1.00 (4/4)
OTHER           1.00 (16/16)    1.00 (16/16)
```

Threshold changes: no change. No trace is misclassified, so no threshold has a trace to motivate it; the before and after numbers are the matrices above. `MIN_STAIRS_PRECISION` stays 0.9 and `realTraces` passes. The thin-set caveat in the Baseline section still holds: 3 `stairs_up` and 2 `elevator_up` traces, both rides on one phone, and no `stairs_up` in a bag.

## Tuning pass 2 (2026-11-29)

Pass 2 ran on the same files as pass 1 by Cristea's decision (2026-11-26): the 21 real traces in `traces/` and the 24 synthetic fixtures, no new recordings. Run on branch `feat/w5-tuning` (base `87c7040`, contract 0.11.0-draft), after the thresholds moved into `ClassifierThresholds` and before any default change.

What changed in the code: every constant of `Classifier.kt` and the old `ScoringThresholds` now lives in one `data class ClassifierThresholds` (`app/android/app/src/main/java/com/floorwars/floorsensors/classifier/ClassifierThresholds.kt`), with defaults equal to the earlier values. `GET /config` can override them at runtime: the app fetches it at start and in the 15-minute sync job, and the service keeps the last body in SharedPreferences. A field that is missing, not a number or outside its bounds keeps the default, and a min above its max keeps both defaults. The bounds, all inclusive (`OverrideBounds`): speeds 0 to 5 m/s, steps per metre 0 to 20, windows 1 to 200 s, ascent 0.5 to 500 m. `CLASSIFIER_VERSION` stays `rules-1`.

The replay ran twice: with the defaults, and with a `/config` body whose values equal the defaults (`TraceReplayTest.aConfigEqualToTheDefaultsGivesIdenticalResults`, which asserts that every trace gets the same verdicts and segments). Both runs gave the same matrices.

Real traces (`traces/`), defaults and equal override:

```
Trace replay: traces, 21 files
true label      STAIRS  ELEVATOR     OTHER  expected
stairs_up            3         0         0  STAIRS
stairs_down          0         0         4  OTHER
elevator_up          0         2         0  ELEVATOR
walk_flat            0         0         6  OTHER
shake                0         0         3  OTHER
blow                 0         0         3  OTHER
class              precision          recall
STAIRS            1.00 (3/3)      1.00 (3/3)
ELEVATOR          1.00 (2/2)      1.00 (2/2)
OTHER           1.00 (16/16)    1.00 (16/16)
```

Synthetic fixtures (`fixtures/synthetic/`), regression check only, defaults and equal override:

```
Trace replay: fixtures/synthetic, 24 files
true label      STAIRS  ELEVATOR     OTHER  expected
stairs_up            4         0         0  STAIRS
stairs_down          0         0         4  OTHER
elevator_up          0         4         0  ELEVATOR
walk_flat            0         0         4  OTHER
shake                0         0         4  OTHER
blow                 0         0         4  OTHER
class              precision          recall
STAIRS            1.00 (4/4)      1.00 (4/4)
ELEVATOR          1.00 (4/4)      1.00 (4/4)
OTHER           1.00 (16/16)    1.00 (16/16)
```

Threshold changes: none. No trace is misclassified, so no default moves; the numbers match pass 1. `MIN_STAIRS_PRECISION` stays 0.9 and `realTraces` passes. The thin-set caveat from pass 1 still holds. New values reach phones through the server's `config` table and `GET /v1/config` (plan 9.3), which is proven on the real server in W5-9.

Notes for Ionut (`/config` review):

- `stairs_window_max_s` is capped at 200 s. The phone's live segmenter sees 240 s of data at a time, so a longer stairs window could never match on a phone; the app keeps its default for any value above 200.
- `min_ascent_m` and `max_ascent_m` change how the phone classifies, but uploads still have to fit the contract's segment bounds (2 to 120 m ascent). A value below 2 or above 120 changes no upload.
- The app reads only `thresholds` and ignores `version`. Segments keep `classifier_version: rules-1` whatever the config holds.

## Baseline

The numbers above come from commit `d3e4951` on `feat/w2-segmenter` (segmenter v1, rules classifier v1 with the plan 3.3 thresholds and `MIN_ELEVATOR_SPEED_MPS` at 0.5), run on 2026-11-02. No trace is misclassified, so neither matrix has `miss` lines. At `9e0deca`, with the elevator threshold at 1.0 m/s, both real rides were OTHER (see the Validation log).

Evaluation data: `traces/`, 21 real recordings from two phones, labelled in `traces/labels.csv`.

| Label | SM-S918B | SM-G985F | Total |
|---|---|---|---|
| stairs_up | 1 | 2 | 3 |
| stairs_down | 1 | 3 | 4 |
| elevator_up | 2 | 0 | 2 |
| walk_flat | 1 | 5 | 6 |
| shake | 1 | 2 | 3 |
| blow | 1 | 2 | 3 |
| **Total** | **7** | **14** | **21** |

By placement: hand 13, pocket 6, bag 2 (bag only in `walk_flat`).

Real-data gate (W2-4): open. There are at least 20 real labelled traces and all six labels are present. The set is thin: 3 `stairs_up` and 2 `elevator_up` traces, both elevator rides on one phone (SM-S918B). One misclassified trace moves precision or recall by 0.33 to 0.5, so treat the numbers as a smoke test, not a measurement.

`python tools/validate_traces/validate.py traces` on 2026-11-02: 20 PASS, 1 FAIL (`walk_flat_hand_20261028T215936Z`, check 5, step rate 0.32 Hz; reviewed and accepted on 2026-10-29). Logged in `docs/trace_format.md` section 7.

Result on real traces: every trace gets its expected class, and no trace earns false points. The elevator rides (0.586 and 0.693 m/s) sit inside the stairs speed band, so only their missing steps keep them out of STAIRS. The stairs climbs sit closest to these limits: vertical speed 0.167 to 0.194 m/s against the 0.1 m/s floor, and 4.35 steps per metre (`stairs_up_hand_20261025T164024Z`) against the 4.0 floor.

CI gate: `TraceReplayTest.realTraces` fails when STAIRS precision on `traces/` is below `MIN_STAIRS_PRECISION = 0.9`, or when no trace is classified STAIRS. Points ride on STAIRS. With 3 real stairs traces, one false STAIRS drops precision to 0.75 or lower, so 0.9 fails CI on any false STAIRS. The workflow `.github/workflows/app.yml` runs it on every pull request that touches `app/`, `traces/`, `fixtures/` or `contracts/`. Checked by mutation at `9e0deca`: with the pressure-steps match removed from the stairs rule, both elevator rides became STAIRS, precision fell to 0.60 (3/5) and `realTraces` failed.

`fixtures/synthetic/` (24 generated files, 4 per label) is replayed too, but synthetic numbers are not evaluation: the data is generated, and `fixtures/synthetic/README.md` rules it out for evaluating, training or tuning thresholds. The test prints that matrix only to catch regressions, and the gate ignores it.

## Validation log

Each threshold change, with the evidence for it. A proposed change is not in the code until a later row marks it applied. Don't edit old rows.

| Date | Constant (file) | Old | New | Status | Evidence |
|---|---|---|---|---|---|
| 2026-11-02 | `MIN_STAIRS_PRECISION` (`TraceReplayTest.kt`) | none | 0.9 | Applied | New CI gate. One false STAIRS among 3 real stairs traces gives 0.75 or lower |
| 2026-11-02 | `MIN_ELEVATOR_SPEED_MPS` (`Classifier.kt`) | 1.0 | about 0.5 | Proposed, not applied | Both real rides: 0.693 m/s (`elevator_up_hand_20261026T083914Z`) and 0.586 m/s (`elevator_up_pocket_20261029T121310Z`), 0 steps. Not applied: 2 rides, one lift, one phone (SM-S918B), and elevator vs OTHER changes no points. Both speeds also sit inside the stairs speed band (0.1–0.9 m/s), so only steps separate the two. Re-check with rides in another lift and on the SM-G985F |
| 2026-11-02 | `MIN_ELEVATOR_SPEED_MPS` (`Classifier.kt`) | 1.0 | 0.5 (exclusive) | Applied in `d3e4951`, approved by Cristea on 2026-11-02 | The two real rides segment at 0.693 m/s (`elevator_up_hand_20261026T083914Z`) and 0.586 m/s (`elevator_up_pocket_20261029T121310Z`), 0 steps; both were OTHER at 1.0 and are ELEVATOR at 0.5. Still one lift and one phone |

## Load test (Week 5)

k6 (`tools/k6`) runs on the local stack only, 4.5 minutes per run, with tokens that last 15 minutes.

Setup (2026-12-06): Windows 11 laptop, 12 CPUs, Docker Desktop with 7.6 GiB, no CPU limits on the
containers; `docker-compose.yml` + `compose.local.yml` (2 api replicas behind Caddy, Postgres,
Valkey, worker); k6 1.8.3 in Docker on the `edge` network; 200 seeded users, 2 teams, **all on one
building** (worst case: every upload locks the same `team_building_score` rows); uploads of 3
segments ramp to a peak of `PEAK_RPS` requests/s (1 min to half, 3 min to the peak, 30 s down; 60 in runs 1-2, 16 in run 3) with 100 WebSockets open.

| Run | Code | Requests/s served | p50 | p95 | Errors | Notes |
|---|---|---|---|---|---|---|
| 1 | `5246982` (deployed) | 15.5 | 86 ms | 60 s (timeout) | **13.7 %** | Replica `api-2` stalled from about 30 rps: `QueuePool limit of size 10 overflow 10 reached` in `current_user`, all containers near 0 % CPU, even `/healthz` timed out. Pool deadlock: a request held a connection while waiting for a threadpool thread, and every thread waited for a connection |
| 2 | `a5cc7a0` (PR #126: `current_user` commits after the lookup) | 25.0 | 4.4 s | 19.9 s | 0.20 % | No stall. 12,358 segments accepted, 8,162 rejected (overlap and the per-user caps, expected with 200 users at this rate); 269,200 flip frames to the 100 sockets, all 100 sessions lasted the whole run. First saturated resource: **Postgres at about 1 core** (100-110 % CPU) serialising on the one building's score rows; api replicas 20-55 % each |
| 3 | `a5cc7a0` | 10.2 (peak 16) | 62 ms | 106 ms (p90 76 ms, p99 6.7 s, max 9.4 s) | 0.00 % | Both thresholds pass (p95 < 500 ms, errors < 2 %). 8,267 segments accepted, 100 rejected; 100 sockets the whole run. The p99 tail is a few requests waiting seconds on the hot building's row locks |

Reading: the pool deadlock (run 1) was a real defect, fixed in #126. With it fixed, the stack serves
about 25 uploads/s (75 segments/s) on one hot building at saturation, and at a 16 uploads/s peak
the p95 < 500 ms threshold holds (run 3); the knee is between 16 and about 25 uploads/s. The pilot (tens of users, uploads every few minutes, many
buildings) is two orders of magnitude below. Not measured: the VM (2 vCPU, 4 GiB), several
buildings, and the exact knee (Week 6 if time allows).
