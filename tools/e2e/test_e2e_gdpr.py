"""Tests of the --export and --delete flow of e2e_check.py against an in-memory fake server.

Run: python -m pytest -q tools/e2e
"""

# Test file outside server/, so the server's per-file ignores do not apply (S101 assert).
# ruff: noqa: S101

from __future__ import annotations

from pathlib import Path
from typing import Any

import e2e_check
import pytest
import yaml

ACCESS = "ACCESS-TOKEN-VALUE"
EMAIL = "secret-person@example.test"
CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "openapi.yaml"


class FakeServer:
    """Answers like the Week 5 server: export, delete, then 401 for the deleted user's token."""

    def __init__(self, *, keep_token: bool = False) -> None:
        self.requests: list[tuple[str, str]] = []
        self.deleted = False
        self.keep_token = keep_token

    def __call__(
        self,
        method: str,
        base: str,
        path: str,
        body: dict[str, Any] | None = None,
        token: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, Any]:
        assert token == ACCESS
        self.requests.append((method, path))
        if self.deleted and not self.keep_token:
            return 401, {"type": "about:blank", "title": "Unauthorized"}
        if path == "/me/export":
            export = {k: [] for k in e2e_check.EXPORT_SECTIONS}
            export.update(exported_at="2026-12-06T00:00:00Z", user={"email": EMAIL})
            export["devices"] = [{"id": "d1", "model": "e2e-check"}]
            return 200, export
        if path.startswith("/leaderboards"):
            return 200, {"scope": "team", "season_id": 1, "entries": [{"points": 3}]}
        if method == "DELETE" and path == "/me":
            self.deleted = True
            return 204, None
        raise AssertionError(f"unexpected {method} {path}")


def run(server: FakeServer, monkeypatch: pytest.MonkeyPatch, **flags: bool) -> bool:
    monkeypatch.setattr(e2e_check, "call", server)
    return e2e_check.gdpr_checks("https://example.test/v1", ACCESS, **flags)


def test_export_and_delete_pass_against_a_correct_server(monkeypatch, capsys):
    server = FakeServer()
    assert run(server, monkeypatch, export=True, delete=True)
    assert server.requests == [
        ("GET", "/me/export"),
        ("GET", "/leaderboards?scope=team"),
        ("DELETE", "/me"),
        ("GET", "/leaderboards?scope=team"),
    ]
    out = capsys.readouterr().out
    assert out.count("[OK]") == 4
    assert "devices 1" in out


def test_the_expected_sections_are_the_contract_ones():
    schemas = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["components"]["schemas"]
    assert set(schemas["MyDataExport"]["required"]) == e2e_check.EXPORT_SECTIONS


def test_export_alone_does_not_delete(monkeypatch):
    server = FakeServer()
    assert run(server, monkeypatch, export=True, delete=False)
    assert server.requests == [("GET", "/me/export")]


def test_fails_when_the_token_still_works_after_the_delete(monkeypatch, capsys):
    assert not run(FakeServer(keep_token=True), monkeypatch, export=False, delete=True)
    assert "[FAIL] the same access token is refused afterwards: HTTP 200" in capsys.readouterr().out


def test_personal_data_and_tokens_are_never_printed(monkeypatch, capsys):
    run(FakeServer(), monkeypatch, export=True, delete=True)
    captured = capsys.readouterr()
    for secret in (EMAIL, ACCESS, "Bearer"):
        assert secret not in captured.out + captured.err


def test_delete_stops_unless_the_email_is_typed_again(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["e2e_check.py", "--email", EMAIL, "--delete"])
    monkeypatch.setattr("builtins.input", lambda _prompt: "someone-else@example.test")
    monkeypatch.setattr(e2e_check, "call", FakeServer())
    assert e2e_check.main() == 1
    assert "Not confirmed, nothing done." in capsys.readouterr().out
