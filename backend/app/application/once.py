"""Run a write at most once per requestId (same rules as POST /chat, ADR 0005)."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.application.chat import ChatTimeoutError, Clock
from app.application.limits import RateLimiter
from app.application.ports import FinanceReader, RequestLedger
from app.application.safety import IDEMPOTENCY_TTL


@dataclass(frozen=True, slots=True)
class OnceRunner:
    clock: Clock
    limiter: RateLimiter
    wait_seconds: float
    poll_seconds: float

    async def run(
        self,
        user_id: str,
        finance: FinanceReader,
        ledger: RequestLedger,
        key: str,
        work: Callable[[], Awaitable[str]],
    ) -> str:
        """Replay when done, wait while running, rerun after failure.

        `key` names the operation too, because the app may reuse one requestId for two
        different writes from the same sheet.
        """
        await finance.get_profile()  # an unknown user must not leave any record behind
        loop = asyncio.get_running_loop()
        give_up_at = loop.time() + self.wait_seconds
        while True:
            now = self.clock.now()
            entry = await ledger.begin(key, now, now + IDEMPOTENCY_TTL)
            if entry is None:
                break
            if entry.status == "done" and entry.result is not None:
                return entry.result
            if loop.time() >= give_up_at:
                raise ChatTimeoutError("duplicate request is still running")
            await asyncio.sleep(self.poll_seconds)
        try:
            await self.limiter.check(user_id)
            result = await work()
            # Inside the try: every write in `work` must be safe to repeat with the same key.
            await ledger.finish_with(key, result)
        except Exception:
            await ledger.fail(key)
            raise
        return result
