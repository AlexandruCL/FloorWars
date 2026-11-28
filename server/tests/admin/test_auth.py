"""Admin sign-in (W5-1, decision Q3): e-mail code, admins only, a strict session cookie."""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.service import request_otp
from app.config import Settings
from app.main import create_app
from tests.admin.conftest import Admin, add_user, sign_in
from tests.helpers import last_code


def _outbox(client: TestClient) -> list[str]:
    return [m.to for m in client.app.state.mail_sender.outbox]  # type: ignore[attr-defined]


def test_admin_signs_in_with_a_strict_cookie(panel: TestClient) -> None:
    _, email = add_user(panel, admin=True)
    assert panel.get("/admin/season/list").status_code == 302  # to the login page
    sent = panel.post("/admin/login", data={"username": email, "password": ""})
    code = last_code(panel.app, email)  # type: ignore[arg-type]
    assert sent.status_code == 302
    done = panel.post("/admin/login", data={"username": email, "password": code})
    assert done.status_code == 302
    cookie = done.headers["set-cookie"].lower()
    assert cookie.startswith("fw_admin_session=")
    for flag in ("secure", "httponly", "samesite=strict", "max-age=1800"):
        assert flag in cookie
    assert panel.get("/admin/season/list").status_code == 200
    assert panel.get("/admin/logout").status_code == 302
    assert panel.get("/admin/season/list").status_code == 302
    # The code was spent by the sign-in.
    assert panel.post("/admin/login", data={"username": email, "password": code}).status_code == 400


def test_non_admin_is_refused_even_with_a_correct_code(panel: TestClient) -> None:
    _, email = add_user(panel, admin=False)
    # The panel sends nothing to a non-admin, with the same answer as for an admin.
    sent = panel.post("/admin/login", data={"username": email, "password": ""})
    assert sent.status_code == 302 and "sent=1" in sent.headers["location"]
    assert email not in _outbox(panel)
    # A code the user asked for in the app does not open the panel, and stays usable.
    state = panel.app.state  # type: ignore[attr-defined]
    with state.sessionmaker() as db:
        request_otp(db, state.settings, state.rate_limiter, state.mail_sender, email, "t")
    code = last_code(panel.app, email)  # type: ignore[arg-type]
    refused = panel.post("/admin/login", data={"username": email, "password": code})
    assert refused.status_code == 400
    assert panel.get("/admin/season/list").status_code == 302
    with panel.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        consumed = db.execute(
            text("SELECT consumed_at FROM otp_challenge WHERE email = :e"), {"e": email}
        ).scalar_one()
    assert consumed is None


def test_wrong_code_and_bad_email_are_refused(panel: TestClient) -> None:
    _, email = add_user(panel, admin=True)
    panel.post("/admin/login", data={"username": email, "password": ""})
    code = last_code(panel.app, email)  # type: ignore[arg-type]
    wrong = "000000" if code != "000000" else "111111"
    refused = panel.post("/admin/login", data={"username": email, "password": wrong})
    assert refused.status_code == 400
    assert panel.post("/admin/login", data={"username": "nope", "password": ""}).status_code == 400
    assert panel.get("/admin/season/list").status_code == 302


def test_clearing_is_admin_ends_the_session(admin: Admin) -> None:
    assert admin.client.get("/admin/season/list").status_code == 200
    with admin.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        db.execute(text('UPDATE "user" SET is_admin = false WHERE id = :u'), {"u": admin.user_id})
        db.commit()
    assert admin.client.get("/admin/season/list").status_code == 302


def test_cookie_is_not_sent_over_plain_http(panel: TestClient) -> None:
    _, email = add_user(panel, admin=True)
    sign_in(panel, email)
    plain = TestClient(panel.app, base_url="http://testserver", follow_redirects=False)
    plain.cookies = panel.cookies
    assert plain.get("/admin/season/list").status_code == 302


def test_public_api_has_no_admin_route() -> None:
    app = create_app(Settings(env="dev", log_level="WARNING"))
    paths = [getattr(route, "path", "") for route in app.routes]
    assert not [p for p in paths if p.startswith("/admin")]
    assert TestClient(app).get("/admin/").status_code == 404
