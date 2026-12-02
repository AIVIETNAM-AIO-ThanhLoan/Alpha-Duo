"""Minimal sessions: the user id comes from a token the backend issued, not from the request.

Choosing a sample account calls POST /session; every later call sends the token and the API
takes the user from it (docs/adr/0007-phien-toi-thieu.md).
"""

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.application.chat import Clock
from app.application.limits import RateLimiter
from app.application.ports import FinanceReader, SessionStore

SESSION_TTL = timedelta(hours=12)
TOKEN_BYTES = 32


class InvalidSessionError(Exception):
    """No token, an unknown one or an expired one (401 UNAUTHORIZED)."""


class ForbiddenUserError(Exception):
    """The request names another user than the session's (403 FORBIDDEN)."""


@dataclass(frozen=True, slots=True)
class Session:
    token: str
    user_id: str
    expires_at: datetime


def token_hash(token: str) -> str:
    """Only this is stored, so a leaked table row cannot be replayed as a token."""
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


class SessionService:
    def __init__(
        self,
        store: SessionStore,
        finance_for: Callable[[str], FinanceReader],
        clock: Clock,
        limiter: RateLimiter,
        make_token: Callable[[], str] = new_token,
    ) -> None:
        self._store = store
        self._finance_for = finance_for
        self._clock = clock
        self._limiter = limiter
        self._make_token = make_token

    async def start(self, user_id: str) -> Session:
        """Raises ProfileNotFoundError for a user that is not a sample account."""
        await self._finance_for(user_id).get_profile()
        await self._limiter.check(user_id)
        token = self._make_token()
        now = self._clock.now()
        session = Session(token, user_id, now + SESSION_TTL)
        await self._store.create(token_hash(token), user_id, now, session.expires_at)
        return session

    async def user_for(self, token: str | None) -> str:
        if not token:
            raise InvalidSessionError("no token")
        record = await self._store.find(token_hash(token))
        # DynamoDB TTL deletes late, so expiry is checked here too.
        if record is None or record.expires_at <= self._clock.now():
            raise InvalidSessionError("unknown or expired token")
        return record.user_id

    async def check(self, token: str | None, user_id: str) -> None:
        """The session must belong to `user_id`."""
        if await self.user_for(token) != user_id:
            raise ForbiddenUserError(user_id)
