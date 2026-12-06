"""Admin panel sign-in (W5-1, decision Q3): the e-mail code flow, admins only.

The stock SQLAdmin form has two fields; ours (``templates/sqladmin/login.html``) labels them
e-mail and code. E-mail without a code: a code is sent if the address is an admin (same page
either way, same ``otp:*`` rate limits as ``POST /v1/auth/otp``). E-mail with a code: checked like
``/v1/auth/verify`` (same attempt counter and ``verify:ip`` bucket); a non-admin's correct code
fails exactly like a wrong one and stays usable in the app.

The session is a signed cookie (``Secure``, ``HttpOnly``, ``SameSite=Strict``, 30 minutes idle);
every request re-reads ``is_admin``, so clearing the flag ends access at once. The API's access
token gains no admin claim: no API route is admin-only.
"""

import logging
import uuid
from datetime import UTC, datetime

import anyio
from pydantic import ValidationError
from sqladmin.authentication import AuthenticationBackend
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response

from app.api.problems import ProblemError
from app.auth import otp, repository
from app.auth.ratelimit import RateLimiter, client_bucket, hashed_subject
from app.auth.schemas import OtpRequest
from app.auth.service import _enforce_limits, request_otp
from app.config import Settings
from app.db.models import User
from app.mail import MailSender

logger = logging.getLogger("floorwars.admin")

SESSION_COOKIE = "fw_admin_session"


class AdminAuth(AuthenticationBackend):
    def __init__(
        self,
        settings: Settings,
        sessions: sessionmaker[Session],
        limiter: RateLimiter | None,
        mail: MailSender,
    ) -> None:
        if settings.admin_session_key is None:
            raise RuntimeError("FLOORWARS_ADMIN_SESSION_KEY is not set")
        super().__init__(
            secret_key=settings.admin_session_key.get_secret_value(),
            session_cookie=SESSION_COOKIE,
            max_age=settings.admin_session_ttl_s,
            same_site="strict",
            https_only=True,
        )
        self.settings = settings
        self.sessions = sessions
        self.limiter = limiter
        self.mail = mail

    async def login(self, request: Request) -> Response | bool:
        form = await request.form()
        try:
            email = OtpRequest(email=str(form.get("username", "")).strip().lower()).email
        except ValidationError:
            return False
        code = str(form.get("password", "")).strip()
        ip = request.client.host if request.client else "unknown"
        try:
            if not code:
                await anyio.to_thread.run_sync(self._send_code, email, ip)
                url = request.url_for("admin:login").include_query_params(sent="1")
                return RedirectResponse(url, status_code=302)
            user_id = await anyio.to_thread.run_sync(self._check_code, email, code, ip)
        except ProblemError as err:  # 429 or 503 from the limits or the mail backend
            logger.info("admin sign-in refused", extra={"status": err.problem.status})
            return False
        if user_id is None:
            logger.info("admin sign-in failed")
            return False
        request.session.clear()
        request.session["user_id"] = str(user_id)
        request.session["admin"] = hashed_subject(email)
        logger.info("admin signed in", extra={"admin": hashed_subject(email)})
        return True

    async def logout(self, request: Request) -> Response | bool:
        request.session.clear()
        return RedirectResponse(request.url_for("admin:login"), status_code=302)

    async def authenticate(self, request: Request) -> Response | bool:
        # W5-10: SameSite=Strict does not stop requests from sibling subdomains (api., grafana.
        # count as the same site), and SQLAdmin actions are GETs. Browsers send Sec-Fetch-Site;
        # only the panel's own pages and typed URLs may act.
        if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
            return False
        raw = request.session.get("user_id")
        if not raw:
            return False
        if not await anyio.to_thread.run_sync(self._is_admin, uuid.UUID(raw)):
            request.session.clear()
            return False
        return True

    def _is_admin(self, user_id: uuid.UUID) -> bool:
        with self.sessions() as db:
            return bool(db.scalar(select(User.is_admin).where(User.id == user_id)))

    def _send_code(self, email: str, ip: str) -> None:
        with self.sessions() as db:
            user = repository.get_user_by_email(db, email)
            is_admin = user is not None and user.is_admin
            db.rollback()
            if is_admin:
                request_otp(db, self.settings, self.limiter, self.mail, email, ip)

    def _check_code(self, email: str, code: str, ip: str) -> uuid.UUID | None:
        limits = [("verify:ip", client_bucket(ip), self.settings.verify_rate_per_ip_per_hour)]
        _enforce_limits(self.limiter, limits)
        now = datetime.now(UTC)
        with self.sessions() as db:
            challenge = repository.lock_active_challenge(db, email)
            if (
                challenge is None
                or challenge.attempts >= self.settings.otp_max_attempts
                or challenge.expires_at <= now
            ):
                db.rollback()
                return None
            # Counted before comparing, under the row lock, as in /v1/auth/verify.
            challenge.attempts += 1
            db.flush()
            user = repository.get_user_by_email(db, email)
            if (
                not otp.code_matches(challenge.salt, code, challenge.code_hash)
                or user is None
                or not user.is_admin
            ):
                db.commit()
                return None
            challenge.consumed_at = now
            db.commit()
            return user.id
