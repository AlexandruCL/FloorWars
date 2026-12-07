# End-to-end check

Walks the Week 2 flow against a running server without a phone: sign-in code, sign in, teams, active season, join, QR check-in, refresh and reuse detection.

```powershell
.venv\Scripts\python.exe tools\e2e\e2e_check.py --email you@student.upt.ro --qr-token-file tools\qr\out\1.token.txt
```

It asks for the 6-digit code from the e-mail (hidden). Use your own address: it creates or updates a real account on the server. Nothing secret is printed.

## `--upload` (Week 3)

```powershell
.venv\Scripts\python.exe tools\e2e\e2e_check.py --email you@student.upt.ro --qr-token-file tools\qr\out\1.token.txt --upload
```

Needs `--qr-token-file`, because the segments belong to the check-in. Right after the check-in it:

1. reads `GET /buildings/{id}/standings` (points before);
2. uploads a valid fake stairs segment with a fresh `Idempotency-Key` and expects it accepted with `points`;
3. uploads the same segment again (another fresh key) and expects it accepted without `points`;
4. uploads a `bad_ratio` segment and expects it rejected as `pressure_steps_mismatch`;
5. reads the standings again and shows each team's points before and after (the team that gained is yours, even if you joined it on an earlier run).

The fake segments come from `tools/fake_segments` and are synthetic test data, but the accepted one adds real points to your team in that building. Run it against the local test stack or the VM only on your own account.

Rerunning `--upload` on the same account too soon fails step 2, printed as `rejected as overlap`, because the new climb overlaps the verified one from the previous run. That climb lasts up to 3 minutes: wait that long, or use another account.

Tests of the flow against an in-memory fake of the endpoints: `python -m pytest -q tools/e2e`.

## Week 4 reads and the socket

After joining a team the script also calls `GET /seasons`, `GET /me/season-stats?season_id=`, `GET /me/segments` and `GET /me/events`, then opens `WS /v1/ws?since=0` (bearer header, `websockets`, installed with uvicorn) and checks the replay is ascending. With `--upload` the socket stays open during the uploads and the script prints how many `building_flipped` frames arrived; a flip needs an owner change, so zero is a note, not a failure.

## `--export` and `--delete` (Week 6, GDPR on a test user)

```powershell
.venv\Scripts\python.exe tools\e2e\e2e_check.py --email <test address>@student.upt.ro --export --delete
```

Use a fresh test e-mail, never a real player's account: `--delete` removes the account. It must be a real mailbox on an allowed domain (production: `student.upt.ro`; another domain gets 403). The server refuses `+` addresses with 422, so `name+test@` does not work: borrow a mailbox that has no FloorWars account, with its owner's consent. The script asks you to type the e-mail again before it starts. After the socket checks (and the check-in and upload, if asked) it:

1. `--export`: calls `GET /me/export` and expects 200 with every `MyDataExport` section; it prints only the size of each list, never the content;
2. `--delete`: reads `GET /leaderboards?scope=team` (200), calls `DELETE /me` (expects 204), then calls the board again with the same access token and expects 401. The refresh checks are skipped, because the account and its tokens are gone.

The deleted token cannot read the board afterwards, so check that the leaderboard still loads in the app (or with another account). Tests: `test_e2e_gdpr.py`.
