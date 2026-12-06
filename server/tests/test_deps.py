"""``current_user`` must not hold a pooled connection while the endpoint waits for a thread."""

from collections.abc import Callable

from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

from app.api.deps import current_user
from tests.helpers import insert_user, new_email


def test_current_user_returns_its_connection(make_app: Callable[..., TestClient]) -> None:
    """W5-8 k6: 20 requests held a connection after the user lookup while every thread waited
    for one, and the replica stalled. The lookup's transaction ends before the endpoint runs."""
    app = make_app().app
    with app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        uid = insert_user(db, new_email())
    token = app.state.access_tokens.issue(uid)  # type: ignore[attr-defined]
    with app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        user = current_user(
            db,
            app.state.access_tokens,  # type: ignore[attr-defined]
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
        )
        assert not db.in_transaction()
        assert user.id == uid and user.email  # still loaded after the commit
