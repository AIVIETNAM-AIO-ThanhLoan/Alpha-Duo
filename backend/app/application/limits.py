"""Per-user limits for POST /chat (decided 2026-11-28): 10 per clock minute, 200 per
calendar day in Vietnam. Both windows are fixed, not sliding."""

import math
from collections.abc import Callable
from datetime import datetime, time, timedelta
from typing import Literal

from app.application.chat import Clock
from app.application.ports import RateCounter

PER_MINUTE = 10
PER_DAY = 200


class RateLimitedError(Exception):
    def __init__(self, window: Literal["minute", "day"], retry_after: int) -> None:
        super().__init__(f"{window} limit reached, retry after {retry_after}s")
        self.window = window
        self.retry_after = retry_after


def _seconds_until(moment: datetime, now: datetime) -> int:
    return max(1, math.ceil((moment - now).total_seconds()))


class RateLimiter:
    def __init__(
        self,
        counter_for: Callable[[str], RateCounter],
        clock: Clock,
        per_minute: int = PER_MINUTE,
        per_day: int = PER_DAY,
    ) -> None:
        self._counter_for = counter_for
        self._clock = clock
        self._per_minute = per_minute
        self._per_day = per_day

    async def check(self, user_id: str) -> None:
        """Raises RateLimitedError. The minute is checked first, so a request refused
        for going too fast does not use up the day."""
        counter = self._counter_for(user_id)
        now = self._clock.now()
        next_minute = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
        minute_key = f"MIN#{now:%Y-%m-%dT%H:%M}"
        if not await counter.hit(minute_key, self._per_minute, next_minute + timedelta(minutes=1)):
            raise RateLimitedError("minute", _seconds_until(next_minute, now))
        midnight = datetime.combine(now.date() + timedelta(days=1), time(), now.tzinfo)
        if not await counter.hit(
            f"DAY#{now.date().isoformat()}", self._per_day, midnight + timedelta(days=1)
        ):
            raise RateLimitedError("day", _seconds_until(midnight, now))
