# Finishing Week 6 (Cristea)

Written 2026-12-07, while the Week 6 PRs were open. These steps are W6-5 of `week_6_prompt.md`: Cristea runs them, in this order. Merge deadline: Wednesday 2026-12-09 12:00. Demo: Thursday 2026-12-10.

## 1. Merge (Cristea merges, on green CI)

The coordinating session pushes each branch and opens its PR after the previous one merges, rebased on `main`:

- [x] #134 `feat/w6-truth` (contract 0.12.0-draft, migration `0011_segment_label`, the History label line)
- [x] #135 `fix/w6-polish` (time on one line on You and History, "1 step", status bar, debug strip removed, Dependabot ESLint rule, `.gitignore`)
- [x] #136 `feat/w6-wall` (Wall view, `setWallMode`)
- [ ] `docs/w6-finish` (evaluation, demo script, Week 5 docs, this file)

## 2. Deploy the server (after #134 merges)

1. Wait until the `server` workflow on the merge commit of #134 has pushed the image (Actions, "build image" green). Deploying earlier fails the image pull; `deploy.sh` then re-pins the old tag by itself (ops log, 2026-12-06 16:35).
2. Deploy with the full 40-character SHA of that merge commit (`git rev-parse origin/main` after the merge). A short SHA fails:
   ```
   ssh -i ~/.ssh/floorwars_deploy deploy@<VM_IP> <full SHA>
   ```
   or on the VM: `sudo /srv/floorwars/deploy.sh <full SHA>`. It runs `alembic upgrade head`, so `0011_segment_label` is applied.
3. Check from the laptop:
   ```
   curl.exe -i https://api.floorwars.me/healthz
   curl.exe -s https://api.floorwars.me/openapi.json | findstr /C:"/v1/me/segments/{segment_id}/label"
   ```
   200, and the label route is listed. Do not check `info.version`: the server serves its own `0.1.0`, not the contract version (decided 2026-12-07).
- [x] Deployed by Cristea on 2026-12-07 (`f060ba2`); checked 2026-12-07 15:12 UTC: healthz 200, the label route listed, 401 without a token. Row added to the ops log in `docs/runbook.md` section 16: date (UTC), SHA, "Week 6 deploy (0011_segment_label)", result.

## 3. Release APK

- [ ] **Earlier dry run, checked 2026-12-07:** run 47825261124 at `d30b98c` passed, including "Verify the APK is signed with the release key". Signer `CN=FloorWars, O=FloorWars, C=RO`, certificate SHA-256 `c945d6e0dc35c61368f386abbe299e8d03042e26d607d3957164022cda68a186`. Compare it with your keystore on your PC: `keytool -list -v -keystore C:\fw-release\floorwars-release.jks -alias floorwars` (it asks for the password; type it there, never paste it into a chat or a file). The SHA256 line must match.
- [ ] **Dry run on the release commit:** after all four PRs merge, `gh workflow run release.yml --ref main`, then `gh run watch`. The verify step must pass.
- [ ] **Tag:** pick the commit that is deployed and on `main`. `git tag v1.0 <sha>` then `git push origin v1.0`. The workflow publishes `v1.0` with the APK on GitHub Releases.
- [ ] **No location permission:** download the APK from the release, then `aapt dump permissions app-release.apk` (in `%ANDROID_HOME%\build-tools\<version>\`). No `ACCESS_FINE_LOCATION` or `ACCESS_COARSE_LOCATION`.

## 4. Phones

- [ ] Both phones: uninstall the debug build (the release key differs), install `v1.0` from GitHub Releases.
- [ ] SM-S918B: sign in with your university e-mail, join season 4 on team AC, check in.
- [ ] SM-G985F: sign in with the rival's university e-mail, join season 4 on team MEC, check in.

## 5. Production checks

- [ ] **Threshold loop (plan 9.3), with Ionut:** Ionut activates `rules-2` in the admin panel; you restart the app on one phone; the server log shows that phone's `GET /v1/config` 200 after the activation time; Ionut re-activates `rules-1`.
- [ ] **Label round trip:** answer one climb in History ("You said: stairs"), uninstall and reinstall `v1.0`, sign in again: the answer is still shown.
- [ ] **Share cards:** one of each kind exports through the share sheet and opens as an image in another app: **Share standings** (Building), **Share my season** (You), **Share** on the flip banner or **Share this flip** on the Building replay (needs a real flip).
- [ ] **GDPR on a test user:** `.venv\Scripts\python.exe tools\e2e\e2e_check.py --email <fresh test e-mail> --export --delete` with an address that is neither yours nor Ionut's. Export 200 with the `segment_labels` section, delete 204, the old token 401.
- [ ] **Remote check-in** (`cristea/week_5/finish_week_5.md` section 4): "Checked in, {h} h left" on Climb; switching building within 24 h shows the locked line, then the 403 message "You switched building at {time}. You can switch again at {time}." Use the rival's phone for the switch, not yours on demo day.
- [ ] **Crash-free:** the full `docs/demo.md` run on both phones with `adb logcat` open (commands in `docs/demo.md`). No `FATAL EXCEPTION` and no `ANR in com.floorwars`. Write the result in `docs/devices.md`.

## 6. Demo dry run (2026-12-09)

- [ ] Run `docs/demo.md` once, start to end, with both phones. Record it: that recording is failure plan A.
- [ ] Afterwards the rival climbs until MEC owns the AC building again, with a lead smaller than one demo climb (`docs/demo.md`, "Before the demo").
- [ ] Make the entrance QR token for the AC building for failure plan B (`tools/qr/README.md`); the key stays outside the repo.

## 7. Afterwards (the coordinating session)

- [ ] README "App, week 6" row, this week's decisions in "Decisions taken", and `IMPLEMENTATION_PLAN.md` for what changed.
- [x] Delete the ten `w4-*` and `w5-*` files in `.claude/agents/` (decided 2026-12-07). Done 2026-12-07; `w6-*` remain.
- [ ] Remove the `D:/FloorWars-w6/` worktrees after the merges.

## Still waiting on Ionut

- After-merge review of #112, #113 and #114 (Week 5), and confirmation of the accessible-mode rules and the app's use of `DELETE /me` and `/me/export` (#116).
- Delete the stale comment in `server/migrations/versions/0008_w5_admin.py` ("re-chains this onto 0007").
- Question: should a paused season hold uploads (409 or 503 with `Retry-After`) instead of storing them as rejected `season_inactive`?
- He should know that you deploy this week and that contract 0.12.0-draft and `0011_segment_label` merge without his review.
