"""Fixtures for the admin service: a started client on ``https://testserver`` (the session cookie
is ``Secure``, so plain http would never send it back) and a signed-in admin."""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.admin.main import create_admin_app
from tests.helpers import TEST_VALKEY_URL, insert_user, last_code, new_email, settings_for_tests

ADMIN_KEY = "22" * 32  # tests only


@pytest.fixture
def panel(clean: None) -> Iterator[TestClient]:
    if not TEST_VALKEY_URL:
        pytest.skip("FLOORWARS_TEST_VALKEY_URL not set")
    app = create_admin_app(settings_for_tests(admin_session_key=ADMIN_KEY))
    with TestClient(app, base_url="https://testserver", follow_redirects=False) as client:
        yield client


def add_user(client: TestClient, admin: bool) -> tuple[uuid.UUID, str]:
    email = new_email()
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        user_id = insert_user(db, email)
        db.execute(
            text('UPDATE "user" SET is_admin = :a WHERE id = :u'), {"a": admin, "u": user_id}
        )
        db.commit()
    return user_id, email


def sign_in(client: TestClient, email: str) -> None:
    sent = client.post("/admin/login", data={"username": email, "password": ""})
    assert sent.status_code == 302 and "sent=1" in sent.headers["location"]
    code = last_code(client.app, email)  # type: ignore[arg-type]
    done = client.post("/admin/login", data={"username": email, "password": code})
    assert done.status_code == 302, done.text
    assert done.headers["location"].rstrip("/").endswith("/admin")


@dataclass
class Admin:
    client: TestClient
    user_id: uuid.UUID
    email: str


@pytest.fixture
def admin(panel: TestClient) -> Admin:
    user_id, email = add_user(panel, admin=True)
    sign_in(panel, email)
    return Admin(panel, user_id, email)
