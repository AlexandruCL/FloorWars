# Demo script (Week 6)

The final demo on Thursday 2026-12-10 (Cristea's decisions, 2026-12-07). It shows the whole game on production: a check-in, a real stair climb, the building changing colour, the rival's notification and the Wall view. Run it once with Cristea on 2026-12-09, before the demo.

## Cast and devices

| Role | Phone | Account | Team |
|---|---|---|---|
| Climber (Cristea) | SM-S918B (Galaxy S23 Ultra) | Cristea's university e-mail | AC |
| Rival | SM-G985F (Galaxy S20) | the rival's university e-mail | MEC |
| Fallback | Laptop with the emulator, AVD `floorwars_api35` | a test account on AC | AC |

Building: **Facultatea de Automatica si Calculatoare**. Both phones run `v1.0` from GitHub Releases against `https://api.floorwars.me`, and both accounts have joined season 4.

## Rules the run depends on

- A building belongs to the team with the most points in it over the last 7 days, by `started_at`. A flip needs strictly more points than the owner (plan section 2).
- A climb counts only for the building of the climber's active check-in, and it is uploaded about 3 s after the phone finds it while the app is open. Opening the app or pulling down on Home also uploads.
- The rival's phone gets the loss notification through the socket while the app runs, otherwise through the 15-minute poll. Keep the rival's app open for the demo.

## Before the demo (the evening before and 30 minutes before)

1. `curl.exe -i https://api.floorwars.me/healthz` answers 200.
2. Both phones: battery above 50 %, battery optimisation off for FloorWars (onboarding guide), notifications on, "Building alerts" channel allowed, Do Not Disturb off.
3. Rival (SM-G985F): checked in at the AC building. MEC must **own** it. Open the building and read the standings: MEC first.
4. Cristea's rehearsal climbs count for AC for 7 days. After the dry run on 2026-12-09, the rival climbs in that building until MEC owns it again. Before the demo, MEC's lead over AC must be smaller than what one demo climb scores (1 point per verified step, so a lead under about 40 points for a two-floor climb). Read both totals on the Building screen.
5. Cristea (SM-S918B): checked in at the AC building (Climb tab, pick the building, **Check in here**, or **Renew for 24 hours** if already there). The check-in lasts 24 hours; a switch to another building is locked for 24 hours, so do not check in anywhere else that day.
6. Rival: open the AC building, tap **Wall view**. The phone turns to landscape and stays on. Put it where the audience can see it.
7. Start the screen recording on both phones only if this run is also the backup video (see "Failure plan").

## The run (about 5 minutes)

| Step | Who | What to do | What the audience sees |
|---|---|---|---|
| 1 | Cristea | Show Home on the SM-S918B: checked in at the AC building, detection on | The game is armed |
| 2 | Rival | Point at the Wall view | MEC holds the building; the bar and each team's total; the last flip line |
| 3 | Cristea | Lock the phone, put it in a pocket, climb at least two floors at a normal pace, stop on the landing | A real climb, no app interaction |
| 4 | Cristea | Unlock, open FloorWars, pull down on Home | The climb uploads ("Last upload {time}.") |
| 5 | Rival | Watch the Wall view | The building changes to AC's colour; "AC took it at {time}" |
| 6 | Rival | The heads-up notification "AC took Facultatea de Automatica si Calculatoare", "Your team lost it. Tap to see the standings." Tap it | The Building screen for the AC building opens, AC first |
| 7 | Cristea | Open History on the SM-S918B | The climb as Counted with its steps; under it "Was this a stair climb?" Yes / No. Tap **Yes**: "You said: stairs" |

If step 4 shows the climb as not counted, read the reason in History and go to the failure plan. Do not climb again in front of the audience unless the reason is a missing check-in.

## Failure plan

Decided by Cristea on 2026-12-07: first a backup video, then the emulator with a synthetic climb, then the trace replay.

**A. Pre-recorded video.** Record the full run above once on 2026-12-09 (both phones' screen recordings plus one camera shot of the climb). Keep the file on the laptop and on a USB stick. Use it if production or the network fails.

**B. Emulator with a synthetic climb.** Use this if the phones work but the real climb does not count, or a phone fails.

1. Laptop: start the emulator (`floorwars_api35`), open `v1.0`, signed in with the AC test account, and open the AC building's Wall view.
2. Laptop, in `D:\FloorWars`: `.venv\Scripts\python.exe tools\e2e\e2e_check.py --email <AC test account> --qr-token-file tools\qr\out\<building id>.token.txt --team-id <AC team id> --upload`. It checks in by the entrance QR and uploads one valid fake stairs segment (`tools/e2e/README.md`, "`--upload`"). Make the QR token file the day before with `tools/qr/make_entrance_qr.py` (`tools/qr/README.md`); the key stays outside the repo.
3. The script prints each team's points before and after. If AC does not own the building yet, wait 3 minutes (a repeat within 3 minutes is rejected as `overlap`) and run it again.
4. The Wall view on the emulator and on the rival's phone flips to AC, and the rival's phone gets the notification.

Say on stage that this climb is synthetic: it comes from `tools/fake_segments`, not from a sensor.

**C. Trace replay.** This shows that detection works, not the live game. In `app/android`: `./gradlew :app:testDebugUnitTest --tests "*TraceReplayTest.realTraces" -i`. It replays the 21 real traces through the segmenter and classifier and prints the confusion matrix and the scores per phone and placement (`docs/evaluation.md`, "Evaluation (Week 6)"). The emulator has no step detector (`docs/devices.md`), so a trace cannot be played into the running app.

## Crash-free check (during the dry run)

Run `adb logcat` on both phones through the whole dry run, one window per phone:

```
adb -s <serial> logcat -v time > logcat_<model>_20261209.txt
```

Afterwards: `findstr /C:"FATAL EXCEPTION" /C:"ANR in com.floorwars" logcat_*.txt` finds nothing. Record the result, with the date and the `v1.0` build, in `docs/devices.md`. Do not commit the log files.

## After the demo

- The rival's account and the AC test account stay; Cristea decides when to delete them (`DELETE /me` from the You tab).
- The demo climbs stay in season 4.
