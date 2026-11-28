"""Idempotency for POST /chat: one requestId produces at most one answer (and one bill)."""

import asyncio
from collections.abc import Callable
from datetime import timedelta

from app.application.chat import (
    REQUEST_BUDGET_SECONDS,
    ChatReply,
    ChatService,
    ChatTimeoutError,
    Clock,
)
from app.application.limits import RateLimiter
from app.application.ports import LedgerEntry, RequestLedger

IDEMPOTENCY_TTL = timedelta(minutes=10)
POLL_SECONDS = 1.0


def _stored_reply(entry: LedgerEntry) -> ChatReply:
    if entry.reply is None or entry.conversation_id is None:
        raise LookupError("done request has no stored result")
    return ChatReply(entry.reply, entry.conversation_id)


class GuardedChat:
    """Wraps ChatService. Rules (decided 2026-11-28):

    - same requestId after it finished: return the stored result, run nothing;
    - same requestId while it still runs: wait for that result, up to the request budget;
    - same requestId after it failed: run it again.

    Rate limits are checked only when a request is really processed, so replays and
    waiting duplicates never count.
    """

    def __init__(
        self,
        chat: ChatService,
        ledger_for: Callable[[str], RequestLedger],
        clock: Clock,
        limiter: RateLimiter,
        wait_seconds: float = REQUEST_BUDGET_SECONDS,
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self._chat = chat
        self._ledger_for = ledger_for
        self._clock = clock
        self._limiter = limiter
        self._wait = wait_seconds
        self._poll = poll_seconds

    async def _run(
        self,
        ledger: RequestLedger,
        request_id: str,
        user_id: str,
        conversation_id: str | None,
        message: str,
        serious: bool,
    ) -> ChatReply:
        try:
            await self._limiter.check(user_id)
            result = await self._chat.reply(user_id, conversation_id, message, serious)
        except Exception:
            await ledger.fail(request_id)
            raise
        await ledger.finish(request_id, result.reply, result.conversation_id)
        return result

    async def reply(
        self,
        user_id: str,
        request_id: str,
        conversation_id: str | None,
        message: str,
        serious: bool,
    ) -> ChatReply:
        ledger = self._ledger_for(user_id)
        loop = asyncio.get_running_loop()
        give_up_at = loop.time() + self._wait
        while True:
            now = self._clock.now()
            entry = await ledger.begin(request_id, now, now + IDEMPOTENCY_TTL)
            if entry is None:
                return await self._run(
                    ledger, request_id, user_id, conversation_id, message, serious
                )
            if entry.status == "done":
                return _stored_reply(entry)
            if loop.time() >= give_up_at:
                raise ChatTimeoutError("duplicate request is still being answered")
            await asyncio.sleep(self._poll)
