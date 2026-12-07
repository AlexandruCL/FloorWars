# Runbook: VM hardening, first deploy, rollback

Production host for the FloorWars backend (plan 7.1, 7.5, 7.6). Same steps as
`Ionut/manual_steps.md` steps 3, 4 and 7, with the exact commands. Run on the VM as `azureuser`
unless stated. Placeholders: `<VM_IP>`, `<DOMAIN>` (for example `api.example.com`), `<YOUR_IP>`,
`<TEAMMATE_IP>`, `<SHA>` (40-hex git commit on `main`).

Layout on the VM:

| Path | What |
|---|---|
| `/srv/floorwars` | Mount point of the encrypted Azure data disk |
| `/srv/floorwars/repo` | Git clone of this repository (root-owned, checked out at the deployed sha) |
| `/srv/floorwars/repo/infra/.env` | Non-secret settings (`DOMAIN`, `ACME_EMAIL`), from `infra/.env.example` |
| `/srv/floorwars/data/postgres` | PostgreSQL data (bind mount) |
| `/srv/floorwars/deploy.sh` | Reviewed copy of `infra/deploy.sh`, the deploy user's forced command |
| `/srv/floorwars/current`, `last_good` | Running tag and the tag a rollback re-pins |
| `/srv/floorwars/deploy.log` | Deploy history |
| `/etc/floorwars/age.key` | age private key (root, 0400) |
| `/run/secrets/floorwars/` | Decrypted secrets (tmpfs, gone on reboot; `deploy.sh` recreates them) |

## 1. Create the VM (portal)

Follow `Ionut/manual_steps.md` step 3: Ubuntu 24.04 LTS, B2s or B2ms, EU region, SSH key auth
(`azureuser`), a separate 32 GB managed data disk with encryption at rest, a Standard static
public IP, NSG inbound 22 from `<YOUR_IP>` (and `<TEAMMATE_IP>`) only, 80 and 443 from Any.

```sh
ssh -i ~/.ssh/floorwars_ed25519 azureuser@<VM_IP>
sudo apt update && sudo apt -y upgrade
```

## 2. Data disk

Find the empty data disk. **Check the size and that it has no partitions or mount point.**

```sh
lsblk -o NAME,SIZE,TYPE,MOUNTPOINT,FSTYPE
sudo mkfs.ext4 -L floorwars-data /dev/sdX        # the empty 32 GB disk only
sudo mkdir -p /srv/floorwars
sudo blkid /dev/sdX                               # copy the UUID
echo 'UUID=<UUID> /srv/floorwars ext4 defaults,nofail,noatime 0 2' | sudo tee -a /etc/fstab
sudo mount -a && df -h /srv/floorwars
sudo install -d -m 0700 /srv/floorwars/data
```

`nofail` keeps the VM bootable if the disk is missing. Then `/srv/floorwars` is an empty
directory on the OS disk; `deploy.sh` refuses to run unless `/srv/floorwars` is a mount point.
After a reboot, check `df -h /srv/floorwars` shows the data disk.

## 3. SSH, firewall, updates, fail2ban

Keep the current SSH session open until a second login works.

```sh
sudo tee /etc/ssh/sshd_config.d/00-floorwars.conf >/dev/null <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
X11Forwarding no
AllowUsers azureuser deploy
EOF
sudo sshd -t && sudo systemctl reload ssh
# from your PC, in a new terminal: ssh -i ~/.ssh/floorwars_ed25519 azureuser@<VM_IP>

sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 80,443/tcp
sudo ufw allow 443/udp                                   # HTTP/3
sudo ufw allow from <YOUR_IP> to any port 22 proto tcp
sudo ufw allow from <TEAMMATE_IP> to any port 22 proto tcp
sudo ufw enable && sudo ufw status verbose

sudo apt -y install unattended-upgrades fail2ban
sudo dpkg-reconfigure -plow unattended-upgrades
sudo systemctl enable --now fail2ban
sudo fail2ban-client status sshd
```

Note: Docker publishes ports through its own iptables chains, which bypass `ufw`. That is why
only Caddy publishes ports (80/443) and the NSG is the outer firewall. Never add `ports:` to
postgres or valkey.

GitHub Actions runners have changing IPs, so CI deploys need port 22 open to them, or a
self-hosted runner / manual deploy. Decide before the first CI deploy (open item).

## 4. Docker Engine and Compose v2

Install from Docker's apt repository: <https://docs.docker.com/engine/install/ubuntu/>
(packages `docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin`).

```sh
sudo usermod -aG docker azureuser        # log out and in again
docker version && docker compose version
sudo apt -y install sops age git curl    # if sops is not packaged, use the release .deb (3.9+)
sops --version && age --version
```

Membership of the `docker` group is root-equivalent. Do not add the `deploy` user to it.

## 5. Repository, age key, registry login

```sh
# Read-only GitHub deploy key for root (repo Settings > Deploy keys, no write access)
sudo ssh-keygen -t ed25519 -N '' -C floorwars-vm-ro -f /root/.ssh/floorwars_github_ro
sudo cat /root/.ssh/floorwars_github_ro.pub     # add in GitHub as a read-only deploy key
sudo tee /root/.ssh/config >/dev/null <<'EOF'
Host github.com
  IdentityFile /root/.ssh/floorwars_github_ro
  IdentitiesOnly yes
EOF
sudo git clone git@github.com:AlexandruCL/FloorWars.git /srv/floorwars/repo

# age private key (paste from the password manager; never commit it)
sudo install -d -m 0700 /etc/floorwars
sudo install -m 0400 -o root -g root /dev/stdin /etc/floorwars/age.key   # paste, then Ctrl-D

# GHCR pull access for root (a classic PAT with read:packages only), unless the package is public
sudo docker login ghcr.io -u <GITHUB_USER>

# Non-secret settings
sudo cp /srv/floorwars/repo/infra/.env.example /srv/floorwars/repo/infra/.env
sudo nano /srv/floorwars/repo/infra/.env        # DOMAIN=<DOMAIN>, ACME_EMAIL=<ACME_EMAIL>
```

Secrets must already be committed as `infra/secrets/*.enc.*` (see `infra/secrets/README.md`).

## 6. Deploy user with a forced command

`deploy.sh` runs as root (it writes `/run/secrets`, sets file owners and calls Docker). The
`deploy` user can only start it, through one sudo rule, with the SSH command as its argument.

```sh
sudo install -m 0750 -o root -g root /srv/floorwars/repo/infra/deploy.sh /srv/floorwars/deploy.sh
sudo adduser --disabled-password --gecos '' deploy
sudo install -d -m 0700 -o deploy -g deploy /home/deploy/.ssh

# authorized_keys: one line, the CI deploy public key (floorwars_deploy.pub)
echo 'command="sudo -n /srv/floorwars/deploy.sh",no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty ssh-ed25519 AAAA... floorwars-deploy' \
  | sudo tee /home/deploy/.ssh/authorized_keys >/dev/null
sudo chown deploy:deploy /home/deploy/.ssh/authorized_keys && sudo chmod 0600 /home/deploy/.ssh/authorized_keys

# sudo: only this script, no arguments, keep SSH_ORIGINAL_COMMAND (the script validates it)
sudo tee /etc/sudoers.d/floorwars-deploy >/dev/null <<'EOF'
Defaults!/srv/floorwars/deploy.sh env_keep += "SSH_ORIGINAL_COMMAND"
deploy ALL=(root) NOPASSWD: /srv/floorwars/deploy.sh ""
EOF
sudo chmod 0440 /etc/sudoers.d/floorwars-deploy && sudo visudo -c
```

`/srv/floorwars/deploy.sh` is a reviewed copy, not a symlink, so a commit cannot change what
root runs until someone re-installs it (repeat the `install` line after `deploy.sh` changes).
The script accepts only a 40-hex sha that is on `origin/main`, or `rollback`.

## 7. First deploy

The image `ghcr.io/alexandrucl/floorwars-api:<SHA>` must exist (CI pushes it on merge to `main`)
and DNS for `<DOMAIN>` must point at `<VM_IP>`.

```sh
# on the VM
sudo /srv/floorwars/deploy.sh <SHA>
# or from a PC holding the deploy key (what CI does)
ssh -i ~/.ssh/floorwars_deploy deploy@<VM_IP> <SHA>
```

What it does: lock; check out `<SHA>`; decrypt secrets to `/run/secrets/floorwars` (tmpfs, 0400);
pull images; start postgres and valkey; `alembic upgrade head` through the `migrate` service with
the migration role (expand-only; skipped while the image has no `alembic.ini`); `docker compose up -d --wait` with a 90 s limit; record
`current`. If health fails it re-pins the previous tag and exits 1.

## 8. Check health

```sh
curl -i https://<DOMAIN>/healthz                     # from your PC: 200 {"status":"ok"}
cd /srv/floorwars/repo/infra
export API_TAG=$(cat /srv/floorwars/current)          # compose needs it for every command
docker compose ps                                     # 2 api replicas, postgres, valkey healthy
docker compose logs --tail=50 caddy                   # certificate issuance problems show here
docker compose exec postgres psql -U postgres -d floorwars -c 'select public.postgis_version()'
sudo ss -tlnp | grep -E ':(5432|6379)\b' || echo "db ports not published (expected)"
tail -n 30 /srv/floorwars/deploy.log
```

If the certificate fails: DNS (`nslookup <DOMAIN>`), NSG and `ufw` rules for 80/443, and Let's
Encrypt rate limits (use a staging CA while experimenting).

**`/healthz` times out (curl exit 28, no HTTP status).** A timeout means nothing answered; a 404 or 502 would mean
the server is up. Check in this order:

1. VM state in the portal. A deallocated VM (see Cost hygiene) answers nothing. Start it. With a dynamic public IP the
   address changes on start: compare it with the DNS A record (`nslookup <DOMAIN>`) and update the record if they differ.
2. `ssh` in. If it fails but the VM runs: NSG inbound rules for 22, 80, 443, then `sudo ufw status`.
3. After a start or reboot the containers can be down (section 10): `docker compose ps`, then
   `sudo /srv/floorwars/deploy.sh "$(cat /srv/floorwars/current)"`.
4. From the VM: `curl -i https://localhost/healthz --resolve <DOMAIN>:443:127.0.0.1`. Works here but not from outside:
   NSG or DNS. Fails here too: `docker compose logs --tail=50 caddy api`.
5. Once it answers, check that the running tag is the Week 3 release (`cat /srv/floorwars/current`) and that
   `GET /v1/buildings` answers 401 without a token (the route exists).

## 9. Rollback

```sh
ssh -i ~/.ssh/floorwars_deploy deploy@<VM_IP> rollback     # or: sudo /srv/floorwars/deploy.sh rollback
```

Re-pins the sha in `/srv/floorwars/last_good` without running migrations. Migrations are
expand-only (plan 7.7), so the previous image works on the newer schema. A bad classifier
threshold is reverted in the database `config` table, not by a deploy.

**Rolling back across `0010_checkin_pick` (Week 5, release `5246982`):** the Week 4 image has no
`pick` check-in method, so the new app's pick check-in gets 422 and the app can check in only by
QR until the newer image is back. The database stays consistent (W5-10 review of #113).

`deploy.sh` takes the list of required secrets from the compose file of the tag it checks out,
so a rollback to a pre-Week-2 tag needs only that tag's four secrets. **That tag brings back the
secret files of its own tree, including its `database_url`, which before section 11 is the
superuser `postgres` URL:** the API of that tag runs with full rights again, and the app role
and the `migrate` service are unused until you deploy a Week 2 tag again.

## 10. After a reboot

`/run` is tmpfs, so the decrypted secrets are gone, and containers with `restart:
unless-stopped` fail to start their secret mounts. Re-run the current release:

```sh
sudo /srv/floorwars/deploy.sh "$(cat /srv/floorwars/current)"
```

Later (open item): a systemd unit that runs this at boot.

## 11. Week 2: new secrets and database roles

One-time steps before the first deploy of the Week 2 release. Until they are done,
`deploy.sh` stops before touching the running stack with `missing secret <name>`. Never paste a
password or key into a chat, an issue or a shell history you share.

New secrets (host file name = decrypted name; the API reads each as `/run/secrets/floorwars_<name>`):

| Secret | Used by | What |
|---|---|---|
| `jwt_signing_key`, `qr_hmac_key` | api | Hex keys, already in `infra/secrets/auth.enc.env` (from the auth work) |
| `acs_access_key` | api | Azure Communication Services access key, added by Ionut (step 3) |
| `migration_database_url` | `migrate` service | URL of the migration role (DDL rights) |
| `database_url` | api | Changes to the URL of the app role (no DDL) |

Non-secret settings go in `infra/.env` on the VM: `FLOORWARS_MAIL_BACKEND=acs`,
`FLOORWARS_ACS_ENDPOINT`, `FLOORWARS_MAIL_FROM`, `FLOORWARS_ALLOWED_EMAIL_DOMAINS=student.upt.ro`
(see `infra/.env.example`).

**Order.** Steps 1 to 3 are on your PC, step 4 on the VM, step 5 is the deploy, step 6 the check.
Steps 1 and 2 go together: the same two passwords go into the encrypted URLs and into the roles,
and the `acs_access_key` is added in the same SOPS session so one merge carries all secrets.
Nothing here is typed as a command-line argument, echoed, or kept in shell history.

**1. Choose the two passwords on your PC.** In a second local terminal run `openssl rand -hex 24`
twice and keep the two values in that terminal only (do not write them to a file). Call them
`<APP_PW>` and `<MIG_PW>`.

**2. Edit the encrypted secrets** (`@postgres:5432/floorwars` is the compose host name):

```sh
sops infra/secrets/app.enc.env      # opens the decrypted file in $EDITOR, re-encrypts on save
#   database_url=postgresql+psycopg://floorwars_app:<APP_PW>@postgres:5432/floorwars   (replace the line)
#   migration_database_url=postgresql+psycopg://floorwars_migrator:<MIG_PW>@postgres:5432/floorwars   (new line)
git diff infra/secrets/             # must show only ENC[...] values
```

Do not define a key in two files (`deploy.sh` stops with `secret <key> defined twice`). Commit on a
branch and merge; the VM reads the files from the repo. Nothing changes on the VM until step 5.

**3. Add `acs_access_key`.** Create the Communication Services resource and an Email Communication
Service with a verified (or Azure-managed) sender domain, copy a key from Keys, then
`sops infra/secrets/auth.enc.env` and add `acs_access_key=<key>` (one line). Fill
`FLOORWARS_ACS_ENDPOINT` and `FLOORWARS_MAIL_FROM` in `/srv/floorwars/repo/infra/.env` on the VM.
Create the sender domain and resource before step 5; the deploy refuses to start without the key.

**4. Create the extension and the roles on the VM.** The stack is running (postgres up, Week 1
schema from migration `0001`). Enter the passwords hidden, then pipe them in on stdin together with
`roles.sql` (never as `-v` arguments; `roles.sql` switches statement logging off for its session):

```sh
cd /srv/floorwars/repo && sudo git fetch origin main && sudo git checkout --detach <SHA>
read -rsp 'app password: ' APP_PW; echo
read -rsp 'migrator password: ' MIG_PW; echo
PG=floorwars-postgres-1     # check with: docker ps --format '{{.Names}}'
# extensions are a superuser step; the migrator cannot create them (needed by the check-in migration)
docker exec -i $PG psql -U postgres -d floorwars -v ON_ERROR_STOP=1 -c 'CREATE EXTENSION IF NOT EXISTS btree_gist'
{ printf '\set app_password %s\n\set migrator_password %s\n' "$APP_PW" "$MIG_PW"
  cat infra/sql/roles.sql; } | docker exec -i $PG psql -U postgres -d floorwars -v ON_ERROR_STOP=1
unset APP_PW MIG_PW
```

Plain `docker exec` is used because `docker compose` would need every new secret file to exist.
The deploy in step 5 checks out the release again; this checkout only makes `infra/sql/roles.sql`
available. `roles.sql` is idempotent (re-running rotates the two passwords; update the SOPS URLs
to match). It creates `floorwars_migrator` (owns the schema, runs DDL) and `floorwars_app`
(SELECT/INSERT/UPDATE/DELETE and sequence USAGE only; no access to `alembic_version`), moves the
existing tables to the migrator, and sets default privileges so tables created by later migrations
get the app grants. It also sets `search_path = pg_catalog, public` for the `postgres` role in this
database. It was tested locally with `infra/sql/check_roles.sh`.

**Never run DML (INSERT, UPDATE, DELETE) on the app tables as `postgres`.** The `postgres` role
bypasses the app's grants and any later row-level policy, and a superuser session on app tables
is how mistakes become data loss. For a data fix, write a migration or use `floorwars_app` itself.
Superuser sessions are for roles, extensions, backups and read-only inspection.

**5. Redeploy.** `sudo /srv/floorwars/deploy.sh <SHA>` (re-install the reviewed copy first, since
`deploy.sh` changed: see section 6). The deploy now runs `alembic upgrade head` through the
`migrate` service (migration role) and starts the API with the app role. A rollback still never
migrates. The `app` network gets a fixed subnet (`APP_SUBNET`, default `172.29.40.0/24`) so the API
trusts `X-Forwarded-For` only from Caddy; compose recreates the network and containers once. If the
subnet clashes with another network on the VM, set `APP_SUBNET` in `infra/.env`.

If `migrate` cannot start with only its one secret (the API settings require another), the log
names the missing setting: report it, do not widen the mount by hand.

**6. Check after the deploy:** `docker exec floorwars-postgres-1 psql -U postgres -d floorwars -c '\du floorwars_*'`
lists both roles, and the API log shows no `permission denied`.

## 12. Staging

Decision (2026-10-31): **staging is the same VM and the same compose project as production, for now.**
`https://api.floorwars.me` is staging until the first real users exist; there is no second stack, no
second database and no separate `infra/.env`. Reason: one VM on student credit (about $28 a month,
`docs/cost.md`); a second VM or a second Postgres and Valkey would double the cost and the
upkeep for a team of two with no users yet. Consequences to keep in mind:

- A staging deploy is a production deploy. Expand-only migrations (plan 7.7) and the automatic
  re-pin on a failed health check are the safety net; there is no place to rehearse a risky migration.
- Test accounts and the seed data live in the same database that real users will use. Clear them
  before the first real users.
- Revisit when real users exist or a migration needs a rehearsal: a second compose project
  (`-p floorwars-staging`, own data directory, own secrets, hostname `staging.floorwars.me`)
  or a second small VM (plan 7.1, 9.2).

## 13. Week 3 deploy

- The deploy runs migration `0004_segments` through the `migrate` service (migration role), like earlier migrations. It creates `climb_segment` partitions for the current month and the next two.
- The same `migrate` run applies `0005_fk_indexes`: three indexes (`climb_segment(checkin_id)`, `segment_receipt(user_id)`, `fraud_flag(user_id)`), built in the migration's transaction, so writes to those tables wait until it commits.
- Caddy reads its config once at start. The `infra/caddy` folder is mounted (not the single file, which kept the old file after a checkout), and `deploy.sh` ends each release with `caddy reload`. That applies a changed Caddyfile without dropping connections and does nothing when it is unchanged. An invalid Caddyfile fails the reload and the release, and Caddy keeps serving its previous config.
- The first deploy with the folder mount recreates Caddy once (its mounts changed), which also applies the 1MB body cap. Afterwards check that a POST over 1MB gets 413 and that normal requests still work.
- After editing the Caddyfile by hand on the VM: `docker compose ... exec caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile`.
- `btree_gist` already exists (created in the superuser setup, `infra/sql/roles.sql`); the migration does not create extensions.
- New partitions are created by the migrator, not the app role. Run it monthly until Celery beat does it (Week 5):
  `docker compose ... run --rm migrate python -m app.segments.partitions`
- Rejected-row retention: `app.segments.repository.purge_rejected(db, now)` is not scheduled yet (Week 5 retention job, plan 7.6). Until then, run the equivalent by hand with the migration role if the tables grow (verified receipts are kept):
  `DELETE FROM segment_receipt WHERE status <> 'verified' AND created_at < now() - interval '30 days';`
  `DELETE FROM fraud_flag WHERE (resolved_at IS NOT NULL AND created_at < now() - interval '30 days') OR (resolved_at IS NULL AND created_at < now() - interval '365 days');`
- Leaderboards (`server/app/leaderboards.py`): a season's boards are trusted only while its marker `fw:lb:s{season}:built` exists (1 h expiry). After a Valkey restart or data loss, a failed board update, or an upload that overlapped a rebuild, the marker is missing and the next read rebuilds the season from the database; uploads skip a season without the marker. A rebuild holds `fw:lb:s{season}:lock` (30 s expiry); reads that find it held are computed from the database. While Valkey is unreachable, reads are computed from the database. To force a rebuild: `DEL fw:lb:s{season}:built` in `valkey-cli`. Keep Valkey at `maxmemory-policy noeviction` (the default; `CONFIG GET maxmemory-policy`): an evicted board key with a live marker reads as an empty board.

**Wednesday check (Ionut):**

1. Deploy the Week 3 tag as in section 7 and check health (section 8).
2. Seed: `python tools/seed/seed.py` (idempotent, `tools/seed/README.md`).
3. Do one real climb in the app after a check-in.
4. Run three read-only queries with Run command, as `postgres` inside the postgres container
   (`docker exec floorwars-postgres-1 psql -U postgres -d floorwars -c '<query>'`). `SELECT` only, no DML on app tables:
   - `SELECT status, count(*) FROM climb_segment GROUP BY status;`
   - `SELECT * FROM building_claim;`
   - `SELECT * FROM team_building_score ORDER BY points DESC;`

## 14. Week 4 deploy (Ionut, on the VM)

Not run yet. The Week 3 fixes (#69 to #71) are probably not live either (last known deploy `fbe9c18`); they go out with this one.

1. Back up the database first (section 11 or the backup job; check the dump is non-empty).
2. Pull the Week 4 tag/commit as in section 7.
3. New migration `0006_landing_scan` (landing scans table, expand-only; its downgrade drops all scans) runs through the `migrate` service with the migrator role, as in section 13: `docker compose ... run --rm migrate alembic upgrade head`. Local stack (PR #85): `docker compose -f docker-compose.yml -f compose.local.yml --profile tools run --rm --no-deps -T migrate alembic upgrade head`.
4. Partitions: `docker compose ... run --rm migrate python -m app.segments.partitions`.
5. Deploy (section 7), **both API replicas together**: an old replica publishes events without `season_id`, which a new hub drops (the 15-minute poll covers the gap). `deploy.sh` reloads Caddy. Caddy deletes the `access_token` query parameter from its log; check that a socket opened through Caddy works.
6. `curl.exe -i https://api.floorwars.me/healthz` returns 200.
7. Four checks without a token (401, not 404): `GET /v1/seasons`, `GET /v1/me/events`, `POST /v1/landing-scans`, plus `GET /v1/me/segments`.
8. `python tools/e2e/e2e_check.py --email <you> --qr-token-file <token> --upload` (see `tools/e2e/README.md`).
9. Print the landing stickers (`python tools/qr/make_entrance_qr.py --landing ...`).

**TODO (Week 5): `game_event` retention.** All rows are kept this week. The Week 5 retention job drops rows older than the season end plus 30 days.

## Cost hygiene

Deallocate the VM when not working on it during development, delete unused disks, IPs and
snapshots. Estimates are in `docs/cost.md`.

## 15. Week 5: admin panel (Ionut, on the VM)

Facts from `w5-admin` (branch `feat/w5-admin`); not yet run on the VM. The Week 4 deploy (section 14) comes first.

1. Before the deploy, add `admin_session_key=<output of openssl rand -hex 32>` to a SOPS file in `infra/secrets`. `deploy.sh` reads every top-level compose secret, so it fails without it. `make-local-secrets.sh` writes it locally.
2. In `infra/.env` on the VM (not committed) set `ADMIN_DOMAIN` and `ADMIN_ALLOWED_IPS` (space-separated CIDRs). The defaults are `admin.invalid` and `192.0.2.1/32`, which lets nobody in (403). Add an A record `admin.<domain>` to the VM IP (a DNS action for Ionut).
3. Make an admin: the user signs in once in the app, then run `UPDATE "user" SET is_admin = true WHERE email = '<address>';`. Clearing the flag ends access at once.
4. Rollback of `0008_w5_admin` drops `is_admin`, `paused`, `resolution_note` and `classifier_config` (threshold versions, admin flags and notes are lost).
5. The two Caddy values default in compose (`${ADMIN_DOMAIN:-admin.invalid}`, `${ADMIN_ALLOWED_IPS:-192.0.2.1/32}`), because an empty value makes Caddy refuse the whole Caddyfile, API site included. Changing them needs `docker compose up -d caddy` (recreate), not `caddy reload`. Give the admin domain an A record only, no AAAA: `remote_ip` sees the real client only over IPv4 through Docker's port forward, so an IPv6 client would get 403 (fails closed, but looks like a bug).
6. Local sign-in (local stack only, never on the VM, which uses ACS; checked against a test database, the local stack run is still pending). The `log` mail backend sends no code, so plant one. Sign in once through the app or tools, then from `infra/`:
   - `docker compose -f docker-compose.yml -f compose.local.yml exec -T postgres psql -U postgres -d floorwars -c "UPDATE \"user\" SET is_admin = true WHERE email = '<email>'"`
   - `docker compose -f docker-compose.yml -f compose.local.yml exec -T admin python - <email>` with this script on stdin:
   ```python
   import sys
   from datetime import UTC, datetime, timedelta
   from app.auth import otp, repository
   from app.config import get_settings
   from app.db.session import make_engine, make_sessionmaker
   email, now = sys.argv[1], datetime.now(UTC)
   with make_sessionmaker(make_engine(get_settings().database_url.get_secret_value()))() as db:
       salt = otp.new_salt()
       cid = repository.add_pending_challenge(db, email, otp.hash_code(salt, "123456"), salt, now + timedelta(minutes=10), now)
       repository.activate_challenge(db, email, cid, now)
       db.commit()
   print("code 123456 planted")
   ```
   - Open `https://admin.localhost:8443/admin/` (accept Caddy's internal CA), enter the e-mail and code `123456`.

Sections for backup, restore and rollback wait for `w5-ops-sec`; monitoring for `w5-ops-monitor`.

## 16. Week 5: security, backups, restore drill and rollback rehearsal (Ionut, on the VM)

Done on the VM on 2026-12-06 (ops log below). The full step lists are in `infra/backup/README.md`; this section is the summary and the order.

- **Setup, once:** an Azure storage account in a second allowed EU region (Standard, StorageV2, LRS, public blob access off, TLS 1.2) with a private container `floorwars-backup`; a cipher passphrase from `openssl rand -base64 48`, also kept in your password manager (the backups cannot be read without it); `sops infra/secrets/backup.enc.env` with `PGBACKREST_AZURE_KEY` and `PGBACKREST_CIPHER_PASS`; `BACKUP_AZURE_ACCOUNT` in `infra/.env` on the VM; deploy as usual, then straight away `stanza-create`, `check`, a first full with `infra/backup/backup.sh full`, install `floorwars-backup.cron` into `/etc/cron.d`, and `pgbackrest info`. The Week 5 deploy refuses to start without both secrets.
- **Schedule and targets:** weekly full and daily differential from host cron; retention 3 fulls and 7 differentials; WAL archiving every 60 s at most (RPO about a minute, target 5 minutes); alert when the last success is older than 26 hours (it fires until the first backup succeeds).
- **Restore drill:** `time sudo /srv/floorwars/repo/infra/backup/restore-drill.sh` restores into a throw-away container (1 GiB cap, no port) and never touches the live database; it prints files restored, WAL replayed and total seconds. RTO target under 3600 s. Paste the output, date and commit into the ops log below. Point in time: `restore-drill.sh --type=time "--target=<UTC time>"`.
- **Real restore:** stop `api` and `postgres`, move the data directory aside, run `pgbackrest --stanza=floorwars restore` in a one-off container of the same image with the same mounts, start the stack. Rehearse with the drill first. **GDPR:** a restore brings back accounts deleted after the backup (W5-10, G1); before reopening, find the `account deleted` lines since the backup (logger `app.me.gdpr` in Loki, kept 7 days; `user` is `sha256(user id)[:32]`), match them against the restored `user.id` values and delete those users again with `app.me.gdpr.delete_user` in a one-off api container. Week 6 keeps these ids longer than the backup retention.
- **Rollback rehearsal:** note `/srv/floorwars/current` and `last_good`; `time ssh deploy@<VM_IP> <sha of main>`; check `/healthz` and `tools/e2e/e2e_check.py`; `time ssh deploy@<VM_IP> rollback` (re-pins the previous API tag, runs no migrations); check; roll forward; record the three durations. A rollback does not roll back the Caddy and Postgres images (they follow `:main`; pin with `CADDY_TAG` and `POSTGRES_TAG` in `infra/.env`) or migrations.
- **Downgrade note (0006_landing_scan):** downgrading it drops `landing_scan` but leaves the scan effects (points in `team_building_score`, `building_claim` owners, `game_event` rows). Restore from backup if a downgrade is ever needed.

### Ops log

| Date (UTC) | Commit | What | Result |
|---|---|---|---|
| 2026-12-06 13:59 | `42fdce6` | Week 5 deploy from `b228a11` (migrations 0008, 0009, 0010; `deploy.sh` re-installed from the release first) | Done; healthz 200, `alembic_version` `0010_checkin_pick` |
| 2026-12-06 14:12 | `7a4c3c2` | Deploy with the `backup` network (#119) | Done |
| 2026-12-06 14:15 | `7a4c3c2` | `stanza-create`, `check`, first full backup `20261206-141559F` | 61 s; database 61.8 MB, repository 6.8 MB (compressed, AES-256) |
| 2026-12-06 15:39 | `5246982` | Rollback rehearsal: deploy | 29.1 s, healthz 200 |
| 2026-12-06 15:40 | `7a4c3c2` | Rollback rehearsal: `deploy.sh rollback` (no migrations) | 22.5 s, healthz 200 |
| 2026-12-06 15:41 | `5246982` | Rollback rehearsal: roll forward | 23.3 s, healthz 200; `current` 5246982, `last_good` 7a4c3c2 |
| 2026-12-06 15:42 | `5246982` | Restore drill (`restore-drill.sh`, newest full plus WAL) | **59 s** (target under 3600 s): files 50 s, WAL replay done at 57 s; `user` 3, `climb_segment` 4, `team_building_score` 2, `game_event` 2; one harmless warning (`unknown group 'root' in backup manifest`) |
| 2026-12-06 16:35 | `e479374` | Deploy of the W5-10 / k6 fixes (#126, #127), started before CI had pushed the image | Image pull failed (`not found`); `deploy.sh` re-pinned `5246982` by itself, healthz 200 throughout. Wait for the server workflow to finish before deploying |
| 2026-12-06 16:43 | `e479374` | Same deploy, image present (no new migration) | Done in 37 s; healthz GET 200 and **HEAD 200** (was 405); `current` e479374, `last_good` 5246982 |
| 2026-12-06 16:43 | `e479374` | Restore drill, now with only the two `pgbackrest_*` secrets mounted | **58 s**: files 51 s, WAL replay done at 57 s; same row counts and checksums as at 15:42 |
| 2026-12-06 | `e479374` | Week 6 preflight: `curl.exe -sI https://api.floorwars.me/healthz`; `cat /srv/floorwars/current` | healthz 200; `current` `e47937432a71a31c58ff267aacf303c0671c8bdd` |
| 2026-12-07 15:12 (checked) | `f060ba2` | Week 6 deploy by Cristea: #134 (contract 0.12.0-draft, migration `0011_segment_label`), full SHA `f060ba235b3e3681586d1d4dde57042fc5f4daa9` | healthz 200; `/openapi.json` lists `/v1/me/segments/{segment_id}/label`; `PUT` on it without a token 401 |
| 2026-12-07 (evening) | `f060ba2` | GDPR check on a test user (Ionut): `e2e_check.py --export --delete` from `main` `c6d4620` | All steps OK: export 200 with every section (`segment_labels` included; 2 devices, 2 memberships, 1 check-in, 0 segments), `DELETE /me` 204, the same access token 401 afterwards; healthz 200 after the run |
| 2026-12-07 20:25 | `c6d4620` | Release `v1.0` (tag pushed by Cristea, run 47905548608) | Published on GitHub Releases. `app-release.apk`, 144 MB, SHA-256 `9de912e53d9aeab43a2940daea47bc73b3115fef9668addf7c7f9e2f3f54413d`; downloaded and checked: release certificate `c945d6e0...a186`, versionCode 1, versionName 1.0, not debuggable, no location permission |
| 2026-12-07 21:12 | `f060ba2` | Ionut's current address added to `ADMIN_ALLOWED_IPS` and `TEAM_IPS` (the panel answered 403 from a new home address), same release redeployed | Panel sign-in page 200, Grafana asks for its login, healthz 200 |
| 2026-12-07 21:23 | `f060ba2` | Threshold loop (plan 9.3) with `v1.0` on a Galaxy S20+ (SM-G985F/DS, Android 13): `rules-2` (`stairs_window_max_s` 170) activated in the panel before 21:17, app restarted | API log: `GET /v1/config` 200 at 21:23:36, after the activation and without a new build. `rules-1` active again (confirmed by Ionut) |
| 2026-12-07 21:33 | `c6d4620` | Freeze, rollback rehearsal: deploy of the `v1.0` commit, `deploy.sh rollback`, deploy again (`server/` and `infra/` are the same in `f060ba2` and `c6d4620`) | Deploy 22 s, rollback 21 s, deploy again 18 s (`deploy.log`); healthz 200 and Ranks loads in the app afterwards; `current` c6d4620, `last_good` f060ba2 |
| 2026-12-07 21:36 | `c6d4620` | Freeze, backup check: `backup.sh diff` by hand (the VM was off at 02:00 UTC, so there was no diff that night), `pgbackrest info` | 6 s; status ok; full `20261206-141559F`, diff `20261206-141559F_20261207-213623D` |
| 2026-12-07 21:37 | `c6d4620` | Freeze, restore drill | **60 s** (target under 3600 s): files 56 s, WAL replay done at 59 s; `user` 2, `climb_segment` 5, `team_building_score` 3, `game_event` 3 |

The runbook's `ssh deploy@<VM_IP>` form was replaced by `sudo /srv/floorwars/deploy.sh` on the VM (same script; the deploy key is not on Ionut's current PC).

## 17. Week 5: monitoring and the jobs worker (Ionut, on the VM)

Running on the VM since 2026-12-06. The step list for monitoring is `infra/monitoring/README.md`.

- **Monitoring steps:** put `discord_webhook_url`, `grafana_admin_password`, `grafana_basic_hash` and `exporter_db_password` in `infra/secrets/monitoring.enc.env`; create the `floorwars_monitor` database role with `pg_monitor` **and `GRANT CONNECT ON DATABASE floorwars`** (`roles.sql` revokes CONNECT from PUBLIC; without the grant postgres-exporter fails its health check and the deploy rolls back); add a DNS A record `grafana.<domain>` and set `GRAFANA_DOMAIN` and `TEAM_IPS` (space-separated CIDRs) in `infra/.env`; send a test alert with `amtool`; sign up the external uptime monitor on `/healthz` (Q17): an UptimeRobot **keyword** monitor (keyword `ok`), because the free plan's HTTP monitor sends HEAD and `/healthz` answers HEAD with 405. Secret file owners: alertmanager and postgres-exporter 65534, grafana 472, `grafana_basic_hash` root.
- **Expect noise:** the "backup older than 26 h" alert also fires while the metric is missing, so Discord will complain until the first backup succeeds (section 16).
- **Image pins:** the monitoring tags are pinned on the install day to the newest tag at least 14 days old (node-exporter 1.13.1 from 2026-12-03, cAdvisor 0.61.1 and postgres-exporter 0.21.1 from 2026-12-02).
- **Worker:** the `worker` service (Celery with beat, concurrency 1) starts after the migrations and uses the existing `migration_database_url` secret; no new secret. Season close runs at `ends_at`, partitions daily at 03:00 UTC, retention daily at 03:30 UTC. Until it has run, `purge_rejected` can still be run by hand (see the 2026-11-08 README decision).
- **Migration `0009_w5_jobs`:** expand-only, but adding `game_event.txid` rewrites that table once. Its downgrade drops `season_result`, `season.closed_at` and `game_event.txid`.
- **Load test:** k6 is local only, never the VM; numbers in `docs/evaluation.md`.

## 18. Week 6: release APK

`.github/workflows/release.yml` builds the signed release APK. A pushed `v*` tag builds, checks the signature and publishes the APK on GitHub Releases. **Run workflow** (`workflow_dispatch`) is a dry run: the same build and check, nothing published.

- **Where the key lives:** the release keystore (`floorwars`, RSA 4096, 10000 days) is Cristea's. Its four secrets are in the GitHub Environment `release`, not at repo level: `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`. Only `v*` tags and `main` may use that environment. Cristea keeps one offline copy of the keystore and its password. **If the key is lost, no update can install over `v1.0`.** The setup commands are in PR #130.
- **Without the secrets:** `app/android/app/build.gradle` signs `release` with the debug key, so a local `assembleRelease` still works. The workflow refuses to run if any of the four secrets is missing.
- **Dry run:** `gh workflow run release.yml --ref main`, then `gh run watch`.
- **Release:** Ionut picks the commit on `main`. Cristea pushes the tag (a tag ruleset lets only the repo admin create, move or delete `v*` tags): `git tag v1.0 <sha>` then `git push origin v1.0`.
- **Install:** the release key differs from the debug key, so uninstall a debug build from the phone first.
- **If the build fails:**
  - `secret ... is not set`: the environment or a secret is missing (`gh secret list --env release --repo AlexandruCL/FloorWars`, names only).
  - `the APK is not signed with the release key`: the Gradle signing config did not pick up `ANDROID_KEYSTORE_PATH`. Do not publish by hand.
  - A failed run publishes nothing. To retry the same tag, fix the cause on `main` and run the dry run first. Then Cristea deletes the tag (`git push origin :refs/tags/v1.0`) and pushes it again on the fixed commit.
  - `ninja: manifest 'build.ninja' still dirty after 100 tries` in a native module: this was seen on Ionut's Windows PC (2026-12-06) in `react-native-nitro-image` and `react-native-vision-camera`, not yet on CI.
