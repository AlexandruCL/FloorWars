"""The admin service (W5-1): its own ASGI app with only SQLAdmin and ``/healthz``.

Same image as the API, its own container (``admin`` in compose), reachable only through Caddy from
the team IPs. The public API never mounts ``/admin``. Run: ``uvicorn app.admin.main:app``.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast

from pydantic import SecretStr
from sqladmin import Admin
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.admin.auth import AdminAuth
from app.admin.views import VIEWS, JsonAuditBackend
from app.auth.ratelimit import ValkeyRateLimiter
from app.config import ConfigError, Settings, get_settings
from app.db.session import make_engine, make_sessionmaker
from app.logging_config import configure_logging
from app.mail import build_mail_sender
from app.valkey import ValkeyClient

logger = logging.getLogger("floorwars.admin")

TEMPLATES = Path(__file__).parent / "templates"


def check_admin_settings(settings: Settings) -> None:
    """Refuse to start without what the panel needs. Names variables, never values."""
    for name in ("database_url", "valkey_url", "admin_session_key"):
        if getattr(settings, name) is None:
            raise ConfigError(f"the admin service needs FLOORWARS_{name.upper()}")
    if settings.env != "dev" and settings.mail_backend != "acs":
        raise ConfigError(f"FLOORWARS_ENV={settings.env} needs FLOORWARS_MAIL_BACKEND=acs")


async def healthz(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def create_admin_app(settings: Settings | None = None) -> Starlette:
    settings = settings or get_settings()
    check_admin_settings(settings)
    configure_logging(settings.log_level)
    database_url, valkey_url = (
        cast(SecretStr, settings.database_url),
        cast(SecretStr, settings.valkey_url),
    )
    engine = make_engine(database_url.get_secret_value())
    valkey = ValkeyClient(valkey_url.get_secret_value())
    sessions = make_sessionmaker(engine)

    @asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncIterator[None]:
        yield
        engine.dispose()
        valkey.close()

    app = Starlette(routes=[Route("/healthz", healthz)], lifespan=lifespan)
    app.state.settings = settings
    app.state.sessionmaker = sessions
    app.state.mail_sender = build_mail_sender(settings)
    app.state.rate_limiter = ValkeyRateLimiter(valkey)
    auth = AdminAuth(settings, sessions, app.state.rate_limiter, app.state.mail_sender)
    admin = Admin(
        app,
        session_maker=sessions,
        title="FloorWars admin",
        templates_dir=str(TEMPLATES),
        authentication_backend=auth,
        audit_backend=JsonAuditBackend(),
    )
    for view in VIEWS:
        admin.add_view(view)
    logger.info("admin app created", extra={"env": settings.env})
    return app


_app: Starlette | None = None


def __getattr__(name: str) -> Starlette:
    """``app.admin.main:app`` for uvicorn, built on first access (as ``app.main``)."""
    global _app
    if name != "app":
        raise AttributeError(name)
    if _app is None:
        _app = create_admin_app()
    return _app
