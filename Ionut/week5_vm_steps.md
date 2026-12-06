# Week 5: what Ionut does on the VM (and around it) from now on

**Done on 2026-12-06:** Week 5 is deployed (`5246982`), and the exit checks D.1 to D.4 passed (runbook section 16, ops log). D.5 and the `DELETE /me` test move to Week 6. The steps below were corrected with what the real run needed; keep them for the next fresh setup.

Details for every step: `docs/runbook.md` sections 10 and 15 to 17, `infra/backup/README.md`, `infra/monitoring/README.md`.

**Deploy day: on or after 2026-12-03.** Three monitoring images on `main` (node-exporter 1.13.1, cAdvisor 0.61.1, postgres-exporter 0.21.1) only meet your 14-day rule (Q12b) from 2026-12-02/03. Deploying earlier means asking for older pins first.

---

## A. Before the deploy, on your PC (no VM needed)

1. **Secrets in SOPS.** `deploy.sh` refuses to start until all seven exist. Commit them; they stay encrypted.
   - `admin_session_key` = `openssl rand -hex 32` (any file in `infra/secrets`)
   - `infra/secrets/backup.enc.env`: `PGBACKREST_AZURE_KEY` (step 2) and `PGBACKREST_CIPHER_PASS` = `openssl rand -base64 48`. **Also put the passphrase in your password manager**: without it no backup can be read.
   - `infra/secrets/monitoring.enc.env`:
     - `discord_webhook_url` (step 4);
     - `grafana_admin_password` and `exporter_db_password` (random);
     - `grafana_basic_hash` = `docker run --rm caddy:2 caddy hash-password` (pick the basic-auth password; the user name is `team`).
2. **Azure storage account** for the backups, in a **second allowed EU region** (not the VM's): Standard, StorageV2, LRS, public blob access off, TLS 1.2. Create a private container `floorwars-backup` and copy "Access key 1".
3. **DNS:** A records only, no AAAA, both pointing at the VM IP:
   - `admin.<domain>`
   - `grafana.<domain>`
4. **Discord webhook:** Server Settings, Integrations, Webhooks, in the alert channel.
5. **Team IPs:** the public IPv4 addresses that may open the admin panel and Grafana (yours and Cristea's), as CIDRs.

## B. On the VM, before the deploy

1. **Start the VM, then bring the stack back.** The secrets live in memory and are lost on every stop:
   ```sh
   sudo /srv/floorwars/deploy.sh "$(cat /srv/floorwars/current)"
   ```
   Do this after **every** start, until the boot unit exists (runbook section 10, open item). Also check the public IP still matches DNS (`nslookup api.floorwars.me`).
2. **Record what runs** and send me the output:
   ```sh
   cat /srv/floorwars/current
   docker compose -f /srv/floorwars/repo/infra/docker-compose.yml exec api alembic current   # expect 0006_landing_scan
   free -m
   docker stats --no-stream
   ```
   `free -m` decides Q5. Monitoring adds about 2 GiB of memory limits (monitoring 1.65 GiB plus the worker 384 MiB). With **at least 1.5 GiB free**, everything runs on the VM. With less, Grafana and Loki move to your PC (`infra/monitoring/README.md`), and you tell me before the deploy.
3. **`/srv/floorwars/repo/infra/.env`**: add these lines.
   ```
   ADMIN_DOMAIN=admin.<domain>
   ADMIN_ALLOWED_IPS=<ip1>/32 <ip2>/32
   GRAFANA_DOMAIN=grafana.<domain>
   TEAM_IPS=<ip1>/32 <ip2>/32
   BACKUP_AZURE_ACCOUNT=<storage account name>
   ```
4. **The monitoring database role.** It must exist before the deploy: otherwise postgres-exporter fails its health check and `deploy.sh` rolls the whole deploy back. As `postgres`, pass the password through `\set` as `roles.sql` does, never on the command line:
   ```sh
   read -rsp 'exporter password: ' PW; echo; echo "length: ${#PW}"   # must print 64
   { printf '\\set pw %s\n' "$PW"
     echo "CREATE ROLE floorwars_monitor LOGIN PASSWORD :'pw'; GRANT pg_monitor TO floorwars_monitor;"
   } | sudo docker exec -i floorwars-postgres-1 psql -U postgres -d floorwars -v ON_ERROR_STOP=1
   sudo docker exec floorwars-postgres-1 psql -U postgres -d floorwars -c 'GRANT CONNECT ON DATABASE floorwars TO floorwars_monitor'
   sudo docker exec -e PGPASSWORD="$PW" floorwars-postgres-1 psql -h 127.0.0.1 -U floorwars_monitor -d floorwars -tAc 'select 1'   # prints 1
   unset PW
   ```
   `GRANT CONNECT` is needed because `roles.sql` revokes CONNECT from PUBLIC (found on 2026-12-06). If the length prints 0 the paste did not arrive (right-click to paste in the Windows SSH window), and the role is created without a password.
5. **A database dump**, since pgBackRest isn't running yet:
   ```sh
   sudo install -d -m 0700 /srv/floorwars/manual-backup
   sudo sh -c 'docker exec floorwars-postgres-1 pg_dump -U postgres -d floorwars -Fc > /srv/floorwars/manual-backup/pre-w5-$(date -u +%F).dump'
   sudo ls -lh /srv/floorwars/manual-backup/   # must not be 0 bytes
   ```

## C. The deploy

`deploy.sh` itself changed in Week 5 (owners of the new secret files), and the VM runs the installed copy, so re-install it from the release first. Without that, Postgres, Caddy and Grafana cannot read their new secrets and the deploy rolls back.

```sh
SHA=<sha of main>
cd /srv/floorwars/repo && sudo git fetch -q origin main
sudo git diff "$(cat /srv/floorwars/current)" "$SHA" -- infra/deploy.sh
sudo git show "$SHA":infra/deploy.sh | sudo install -m 0750 -o root -g root /dev/stdin /srv/floorwars/deploy.sh
sudo /srv/floorwars/deploy.sh "$SHA"      # or from the PC: ssh -i ~/.ssh/floorwars_deploy deploy@<VM_IP> "$SHA"
```

Wait for the `server` CI run of that commit to be green first: the deploy pulls the API image tagged with the SHA.

`deploy.sh` does the rest:
- pulls the new images (the API, our own Caddy and our own Postgres);
- runs migrations `0008_w5_admin` and `0009_w5_jobs`. `0009` rewrites `game_event` once.
- starts the `admin` and `worker` services and the monitoring stack;
- rolls back by itself if the health checks fail within 90 s.

Postgres is recreated once on the new image, so expect a short pause.

Right after it answers:
1. **Start the backups** (`infra/backup/README.md`, step 6). Do this at once: until `stanza-create` runs, WAL piles up in `pg_wal`.
   ```sh
   docker exec -u postgres floorwars-postgres-1 pgbackrest --stanza=floorwars stanza-create
   docker exec -u postgres floorwars-postgres-1 pgbackrest --stanza=floorwars check
   sudo /srv/floorwars/repo/infra/backup/backup.sh full
   sudo install -m 0644 /srv/floorwars/repo/infra/backup/floorwars-backup.cron /etc/cron.d/floorwars-backup
   docker exec -u postgres floorwars-postgres-1 pgbackrest --stanza=floorwars info
   ```
   Discord shows a "backup too old" alert until the first full backup finishes. That alert is expected.
2. **Make yourself admin:** sign in once in the app, then run
   `UPDATE "user" SET is_admin = true WHERE email = '<your address>';`
3. **Checks** (send me the summary lines):
   - `curl.exe -i https://api.floorwars.me/healthz` returns 200;
   - `python tools/e2e/e2e_check.py --email <you> --qr-token-file <token> --upload`;
   - `GET /v1/config` without a token returns 401, and returns `rules-1` with one;
   - `GET /v1/seasons/<active id>/results` returns 404 (the season isn't closed);
   - `GET /v1/me/export` and `DELETE /v1/me` on a **test user**, never your own.
4. **Test alert:**
   `docker compose exec alertmanager amtool alert add test severity=page --annotation=summary="test alert" --alertmanager.url=http://localhost:9093`
   It should appear in Discord.
5. **External uptime monitor (Q17):** an UptimeRobot **Keyword** monitor on `https://api.floorwars.me/healthz`, keyword `ok`, alert when it does not exist, every 5 minutes, alerting to the same Discord channel. Not the HTTP type: the free plan sends HEAD, and `/healthz` answers HEAD with 405. It would have caught the stopped VM on day one.
6. **Certificates for `admin.` and `grafana.`:** if those DNS records were added after the deploy, Caddy backs off; `sudo docker restart floorwars-caddy-1` makes it fetch both certificates at once.

## D. Week 5 exit (record each with the date)

1. **Admin panel:** from a team IP, open `https://admin.<domain>/admin/`, sign in with the e-mail code, and **create a season and a building without SQL**. From any other IP it should answer 403.
2. **Grafana:** `https://grafana.<domain>` (basic auth, then Grafana's own login) shows live numbers on the FloorWars dashboard.
3. **Restore drill:** `time sudo /srv/floorwars/repo/infra/backup/restore-drill.sh`. Paste the output, the date and the commit into the runbook ops log (section 16). The target is under 3600 s.
4. **Rollback rehearsal** (`infra/backup/README.md`, "Rollback rehearsal"):
   - deploy `main`, `rollback`, then deploy `main` again, each with `time`;
   - check `/healthz` and the e2e script after each step;
   - record the three durations.
5. **With Cristea:**
   - a share card exported from a real session;
   - his app picks up a new threshold version you activate in the admin panel through `GET /v1/config`, without a new build.

## E. Not on the VM, still yours

- Install k6 (`winget install k6 --version 1.8.3`); the load test runs on the local stack only.
- Battery runs (W5-9) once Cristea's toggle build exists.
- Approve `npm ci` in `app/` (stale `node_modules`, local typecheck only).
- Review Cristea's `feat/remote-checkin` when he opens it: migration `0010`, contract 0.11.0. It deploys later as a small deploy of its own.

## Send back to w5-lead

- The B.2 output (deployed commit, alembic version, `free -m`, `docker stats`).
- The deploy result and the C.3 check lines.
- The drill and rehearsal times.
- Anything that surprised you.

I then fix the stale docs (the README "Backend, week 4" row still says "not deployed"), record the exit lines and write `Ionut/week5_summary.md`.
