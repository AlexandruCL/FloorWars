# Week 5 summary (closed 2026-12-06)

## Done

- **W5-1 / W5-2 admin panel, pause, classifier config:** merged (#97-#104), deployed. Ionut and
  Cristea are admins (`is_admin` set by SQL only, decision Q3). Seven team /32 IPs allowed.
- **W5-3 jobs:** season close with results snapshot, Celery worker and beat (partitions,
  retention, close), `game_event` retention, feed ordering fix. Deployed (migration 0009).
- **W5-4 GDPR:** `GET /v1/me/export`, `DELETE /v1/me`. Deployed. Export checked on production
  (C.3); the delete test on a test user moved to Week 6.
- **W5-5 security:** custom Caddy with per-IP auth limits and team allow-lists, Trivy gate with an
  uncached runtime stage (#118), Dependabot.
- **W5-6 monitoring:** Prometheus, Alertmanager to Discord, Grafana (768 MiB, #124), Loki and
  Alloy, exporters; UptimeRobot keyword monitor.
- **W5-7 backups:** own Postgres image with pgBackRest to Azure Blob (AES-256), `backup` network
  (#119), restore drill **59 s** (target under 3600 s, #125), rollback rehearsal 29/23/23 s.
- **Remote check-in (#113, Cristea):** pick method, migration 0010, deployed.
- **W5-8 load test:** run on the local stack; it found a pool deadlock that stalled a replica.
  Fixed in #126 and re-measured; numbers in `docs/evaluation.md`.
- **W5-10 reviews:** four reviews; findings and outcomes in `Ionut/week5_review_findings.md`.
  Fixes in #126 (feed skip, landing-sticker farming cap, check-in limit, optional ascent
  thresholds, HEAD on `/healthz`, admin cross-site check, closed-season guards, flag purge,
  partition lock timeout, drill secrets, admin search out of logs, contract 0.11.1-draft).
- **Docs:** ops log and decisions (README rows), runbook sections 16 and 17, VM steps corrected.
- **Dependabot #120-#123:** none older than 14 days (#123 also fails CI); each PR has a comment
  with the date it becomes mergeable.

## Deploy of #126: done 2026-12-06 16:43

Production runs `e479374` (`last_good` 5246982): healthz GET and HEAD 200, restore drill 58 s.
The first attempt at 16:35 ran before CI had pushed the image and re-pinned itself. The steps
below stay as the reference for the next deploy.

Nothing in #126 changes `infra/deploy.sh`, so no reinstall of the deploy script is needed.

```sh
git ls-remote https://github.com/AlexandruCL/FloorWars refs/heads/main   # latest main, after #127
ssh -i ~/.ssh/floorwars_deploy deploy@<VM_IP> deploy <that SHA>
curl -s https://api.floorwars.me/healthz                  # {"status":"ok"}
curl -sI https://api.floorwars.me/healthz | head -1       # HTTP/2 200 (was 405)
time sudo /srv/floorwars/repo/infra/backup/restore-drill.sh   # now mounts only the 2 backup secrets
```

Then add the deploy and drill lines to the ops log (`docs/runbook.md`, section 16). The
UptimeRobot monitor can go back to a plain HTTP(s) check if wanted.

## Week 6 (end of the project)

- D.5 with Cristea: share card from a real session; threshold version via `GET /v1/config`.
- `DELETE /me` on a test user against production (`tools/e2e/e2e_check.py --export --delete`, added in Week 6; no `w5_check.py` exists).
- W5-9 battery runs.
- The "Moved to Week 6" items in `Ionut/week5_review_findings.md` (backup SAS and soft delete,
  admin network, GDPR G1/G2, sticker design, admin OTP bucket, geofence, job engine, rebuild of
  closed-season scores, concurrency tests, `0011` index).
- Dependabot #120-#122 from 2026-12-17/18 if CI is green; #123 split or re-checked by Cristea.
- Delete the local plaintext folder `C:\Users\Ionut\fw-secrets` (Ionut).
