"""End-to-end check of the Week 2 flow against a running server, with no phone.

    python tools/e2e/e2e_check.py --base-url https://api.floorwars.me --email you@student.upt.ro \
        --qr-token-file tools/qr/out/1.token.txt

Steps: request the sign-in code, read it from the e-mail (you type it, hidden), sign in with a
device, list the teams, read the active season, join a team (an existing membership is fine),
check in with the entrance QR token, then refresh the tokens and test reuse detection (takes
about 25 s). Standard library only. Tokens and the code are never printed. It creates or
updates a real account, so use your own e-mail address.

Week 4: after joining it also reads GET /seasons, /me/season-stats, /me/segments and /me/events,
and opens WS /ws with replay (since=0); with --upload the socket stays open while the fake
segments go up and the building_flipped frames seen are counted.

With --upload (needs --qr-token-file) it also runs the Week 3 segment flow right after the
check-in: upload a valid fake segment (expect accepted with points), upload it again (accepted
without points), upload a segment with a bad steps-per-metre ratio (expect rejected as
pressure_steps_mismatch), then read GET /buildings/{id}/standings and show each team's points
before and after, so the team that gained shows even when it joined earlier. The fake segments
are synthetic test data and add real points to your team in that building.

Week 6: --export checks GET /me/export (prints only the section sizes); --delete deletes the
account with DELETE /me and checks the same access token gets 401 afterwards. --delete asks you to
type the e-mail again first; use a fresh test e-mail only.
"""

from __future__ import annotations

import argparse
import getpass
import json
import random
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

TIMEOUT_S = 20
FAKE_SEGMENTS_DIR = Path(__file__).resolve().parents[1] / "fake_segments"


def call(
    method: str,
    base: str,
    path: str,
    body: dict[str, Any] | None = None,
    token: str | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    if not base.startswith(("http://", "https://")):
        raise SystemExit("error: --base-url must start with http:// or https://")
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, method=method)  # noqa: S310
    request.add_header("Accept", "application/json")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    for name, value in (headers or {}).items():
        request.add_header(name, value)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310
            raw = response.read()
            status = response.status
    except urllib.error.HTTPError as error:
        raw = error.read()
        status = error.code
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, None


def problem(payload: Any) -> str:
    if isinstance(payload, dict):
        return f"{payload.get('type', '?')} - {payload.get('detail') or payload.get('title') or ''}"
    return "no body"


def step(ok: bool, name: str, detail: str = "") -> bool:
    print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    return ok


def team_points(standings: Any) -> dict[str, int]:
    """Points per team code from a BuildingStandings body."""
    if not isinstance(standings, dict):
        return {}
    return {t["code"]: t["points"] for t in standings.get("teams") or []}


def read_checks(base: str, access: str, season_id: Any) -> bool:
    """Week 4 read endpoints: seasons, season stats, own segments, event feed (contract 0.9.0)."""
    status, seasons = call("GET", base, "/seasons", token=access)
    ok = step(
        status == 200 and isinstance(seasons, list) and bool(seasons),
        "GET /seasons",
        f"{len(seasons)} seasons"
        if status == 200 and isinstance(seasons, list)
        else f"HTTP {status}",
    )
    status, stats = call("GET", base, f"/me/season-stats?season_id={season_id}", token=access)
    keys = {"team_id", "steps_verified", "ascent_m", "points", "rank", "landmarks"}
    good = status == 200 and isinstance(stats, dict) and keys <= stats.keys()
    ok &= step(
        good,
        "GET /me/season-stats",
        f"points {stats['points']}, {len(stats['landmarks'])} landmarks"
        if good
        else f"HTTP {status}",
    )
    status, page = call("GET", base, "/me/segments?limit=5", token=access)
    good = status == 200 and isinstance(page, dict) and isinstance(page.get("items"), list)
    ok &= step(
        good,
        "GET /me/segments",
        f"{len(page['items'])} items" if good else f"HTTP {status}",
    )
    status, feed = call("GET", base, "/me/events?since=0&limit=5", token=access)
    good = status == 200 and isinstance(feed, dict) and "last_event_id" in feed
    ok &= step(
        good,
        "GET /me/events",
        f"last_event_id {feed['last_event_id']}" if good else f"HTTP {status}",
    )
    return ok


EXPORT_SECTIONS = {
    "exported_at",
    "user",
    "devices",
    "memberships",
    "checkins",
    "segments",
    "landing_scans",
    "fraud_flags",
    "sessions",
    "receipts",
    "segment_labels",
}


def gdpr_checks(base: str, access: str, *, export: bool, delete: bool) -> bool:
    """Week 5 GDPR endpoints: GET /me/export, then DELETE /me and the dead token (contract 0.11)."""
    if export:
        status, data = call("GET", base, "/me/export", token=access)
        good = status == 200 and isinstance(data, dict) and data.keys() >= EXPORT_SECTIONS
        # Section sizes only: the export holds the e-mail and other personal data.
        sizes = (
            ", ".join(f"{k} {len(v)}" for k, v in data.items() if isinstance(v, list))
            if good
            else f"HTTP {status} {problem(data)}"
        )
        if not step(good, "GET /me/export", sizes):
            return False
    if not delete:
        return True
    board = "/leaderboards?scope=team"
    status, page = call("GET", base, board, token=access)
    if not step(
        status == 200 and isinstance(page, dict),
        "team leaderboard before the delete",
        f"{len(page.get('entries') or [])} teams" if isinstance(page, dict) else f"HTTP {status}",
    ):
        return False
    status, body = call("DELETE", base, "/me", token=access)
    detail = f"HTTP {status}" + ("" if status == 204 else f" {problem(body)}")
    if not step(status == 204, "DELETE /me", detail):
        return False
    status, _ = call("GET", base, board, token=access)
    return step(status == 401, "the same access token is refused afterwards", f"HTTP {status}")


def ws_url(base: str, since: int) -> str:
    return "ws" + base.removeprefix("http") + f"/ws?since={since}"


def ws_open(base: str, access: str, since: int = 0) -> Any:
    from websockets.sync.client import connect  # installed with uvicorn[standard]

    return connect(
        ws_url(base, since),
        additional_headers={"Authorization": f"Bearer {access}"},
        open_timeout=TIMEOUT_S,
    )


def ws_drain(sock: Any, wait_s: float) -> list[dict[str, Any]]:
    """Frames that arrive until nothing comes for wait_s seconds."""
    events: list[dict[str, Any]] = []
    while True:
        try:
            events.append(json.loads(sock.recv(timeout=wait_s)))
        except TimeoutError:
            return events


def ws_checks(base: str, access: str) -> Any:
    """Connect with replay from 0. Returns the open socket (or None on failure)."""
    try:
        sock = ws_open(base, access)
    except Exception as error:
        step(False, "WS /ws connect with replay", type(error).__name__)
        return None
    replay = ws_drain(sock, 2)
    ids = [e.get("event_id") for e in replay]
    step(ids == sorted(ids), "WS /ws replay is ascending", f"{len(replay)} events")
    return sock


def upload_checks(
    base: str,
    access: str,
    device_id: str,
    checkin: dict[str, Any],
    sock: Any = None,
) -> bool:
    """The Week 3 segment flow for a fresh check-in. Prints OK or FAIL lines, never a token."""
    sys.path.insert(0, str(FAKE_SEGMENTS_DIR))
    import fake_segments  # sibling tool, imported only for --upload

    building_id = checkin["building_id"]
    valid_from = datetime.fromisoformat(checkin["valid_from"])
    # Inside the check-in's validity, and not in the future beyond the server's 5 minute skew.
    started_at = max(datetime.now(UTC) - timedelta(seconds=5), valid_from + timedelta(seconds=1))
    rng = random.SystemRandom()

    def upload(segment: dict[str, Any]) -> tuple[int, Any]:
        return call(
            "POST",
            base,
            "/segments",
            {"device_id": device_id, "segments": [segment]},
            access,
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )

    def make(kind: str, at: datetime) -> dict[str, Any]:
        return fake_segments.make_segment(
            kind, rng, checkin_id=checkin["id"], building_id=building_id, started_at=at
        )

    def accepted_by_id(status: int, result: Any) -> dict[str, Any]:
        if status != 200 or not isinstance(result, dict):
            return {}
        return {a["id"]: a for a in result.get("accepted") or []}

    def rejected_by_id(status: int, result: Any) -> dict[str, str]:
        if status != 200 or not isinstance(result, dict):
            return {}
        return {r["id"]: r["reason"] for r in result.get("rejected") or []}

    def failure(status: int, result: Any, segment_id: str) -> str:
        reason = rejected_by_id(status, result).get(segment_id)
        return f"rejected as {reason}" if reason else f"HTTP {status} {problem(result)}"

    status, before = call("GET", base, f"/buildings/{building_id}/standings", token=access)
    if not step(status == 200, "standings before", f"HTTP {status}"):
        return False

    good = make("stairs", started_at)
    status, result = upload(good)
    first = accepted_by_id(status, result).get(good["id"])
    scored = first is not None and "points" in first
    if not step(
        scored,
        "upload a valid segment (fresh Idempotency-Key)",
        f"{first['steps_scored']} steps scored, {first['points']} points"
        if first is not None and scored
        else failure(status, result, good["id"]),
    ):
        return False

    status, result = upload(good)
    again = accepted_by_id(status, result).get(good["id"])
    if not step(
        again is not None and "points" not in again,
        "upload it again: accepted without points",
        f"HTTP {status}" + ("" if again is not None else f" {problem(result)}"),
    ):
        return False

    bad = make("bad_ratio", started_at + timedelta(seconds=1))
    status, result = upload(bad)
    rejected = rejected_by_id(status, result)
    if not step(
        rejected.get(bad["id"]) == "pressure_steps_mismatch",
        "upload a bad-ratio segment: rejected as pressure_steps_mismatch",
        f"reason {rejected.get(bad['id'])}" if status == 200 else f"HTTP {status}",
    ):
        return False

    status, after = call("GET", base, f"/buildings/{building_id}/standings", token=access)
    if not step(status == 200, "standings after", f"HTTP {status}"):
        return False
    if sock is not None:
        flips = [e for e in ws_drain(sock, 3) if e.get("type") == "building_flipped"]
        # A flip needs an owner change, which depends on the building's state: a note, not a FAIL.
        print(f"[INFO] building_flipped frames seen on the socket: {len(flips)}")
    owner = (after.get("owner") or {}).get("code", "nobody")
    old, new = team_points(before), team_points(after)
    gained = {code: (old.get(code, 0), pts) for code, pts in new.items() if pts != old.get(code, 0)}
    shown = ", ".join(f"{code} {was} -> {now}" for code, (was, now) in gained.items())
    return step(
        bool(gained),
        f"building {building_id} standings (owner: {owner})",
        shown or "no team gained points",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="https://api.floorwars.me")
    parser.add_argument("--email", required=True)
    parser.add_argument("--qr-token-file", type=Path, help="a tools/qr/out/<id>.token.txt file")
    parser.add_argument("--team-id", type=int, help="team to join (default: the first team)")
    parser.add_argument(
        "--upload",
        action="store_true",
        help="after the check-in, run the segment upload flow (needs --qr-token-file)",
    )
    parser.add_argument("--export", action="store_true", help="check GET /me/export")
    parser.add_argument(
        "--delete",
        action="store_true",
        help="DELETE /me at the end (deletes the account; use a fresh test e-mail)",
    )
    args = parser.parse_args()
    if args.upload and not args.qr_token_file:
        parser.error("--upload needs --qr-token-file: the segments belong to a check-in")
    if args.delete:
        typed = input(f"--delete removes the account {args.email}. Type the e-mail to confirm: ")
        if typed.strip() != args.email:
            print("Not confirmed, nothing done.")
            return 1
    base = args.base_url.rstrip("/") + "/v1"

    status, _ = call("POST", base, "/auth/otp", {"email": args.email})
    if not step(status == 202, "request sign-in code", f"HTTP {status}"):
        return 1
    code = getpass.getpass("6-digit code from the e-mail: ").strip()

    device = {"id": str(uuid.uuid4()), "model": "e2e-check", "has_barometer": False}
    status, tokens = call(
        "POST",
        base,
        "/auth/verify",
        {
            "email": args.email,
            "code": code,
            "device": device,
            "accept_terms": True,
            "confirm_adult": True,
        },
    )
    if not step(
        status == 200,
        "sign in",
        f"HTTP {status}" + ("" if status == 200 else f" {problem(tokens)}"),
    ):
        return 1
    access = tokens["access_token"]

    status, teams = call("GET", base, "/teams")
    if not step(status == 200 and bool(teams), "list teams", f"{len(teams or [])} teams"):
        return 1
    status, season = call("GET", base, "/seasons/active")
    if not step(
        status == 200,
        "active season",
        f"id {season.get('id')}" if status == 200 else problem(season),
    ):
        return 1

    team_id = args.team_id or teams[0]["id"]
    status, joined = call(
        "POST", base, f"/seasons/{season['id']}/join", {"team_id": team_id}, access
    )
    already = status == 409
    if not step(
        status == 201 or already,
        "join team",
        "already a member" if already else f"HTTP {status}",
    ):
        print("      " + problem(joined))
        return 1

    if not read_checks(base, access, season["id"]):
        return 1
    sock = ws_checks(base, access)
    if sock is None:
        return 1

    if args.qr_token_file:
        token = args.qr_token_file.read_text(encoding="utf-8").strip()
        status, checkin = call(
            "POST", base, "/checkins", {"method": "qr", "qr_token": token}, access
        )
        if not step(
            status == 201,
            "check in with the QR token",
            f"building {checkin.get('building_id')}, valid until {checkin.get('valid_until')}"
            if status == 201
            else f"HTTP {status} {problem(checkin)}",
        ):
            return 1
        if args.upload and not upload_checks(base, access, device["id"], checkin, sock):
            return 1

    if sock is not None:
        sock.close()
    if not gdpr_checks(base, access, export=args.export, delete=args.delete):
        return 1
    if args.delete:
        print("Done (the refresh checks are skipped: the account is gone).")
        return 0
    status, rotated = call(
        "POST", base, "/auth/refresh", {"refresh_token": tokens["refresh_token"]}
    )
    if not step(status == 200, "refresh tokens", f"HTTP {status}"):
        return 1
    # A token reused within the grace window (20 s by default) is refused without revoking the
    # family, so a retried request does not sign the user out. Wait it out to test real reuse.
    print("      waiting 22 s, past the refresh grace window ...")
    time.sleep(22)
    status, _ = call("POST", base, "/auth/refresh", {"refresh_token": tokens["refresh_token"]})
    step(status == 401, "reusing the old refresh token is refused", f"HTTP {status}")
    status, _ = call("POST", base, "/auth/refresh", {"refresh_token": rotated["refresh_token"]})
    step(status == 401, "...and the whole family is revoked", f"HTTP {status}")
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
