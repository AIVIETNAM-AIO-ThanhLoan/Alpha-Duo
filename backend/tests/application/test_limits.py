import asyncio
from datetime import datetime

import pytest

from app.application.limits import RateLimitedError, RateLimiter
from app.domain.models import VN_TZ
from tests.fakes import FixedClock, InMemoryCounter

AT_0930_15 = datetime(2026, 11, 28, 9, 30, 15, tzinfo=VN_TZ)


def _check(limiter: RateLimiter, times: int) -> None:
    for _ in range(times):
        asyncio.run(limiter.check("minh"))


def test_eleventh_message_in_a_minute_is_refused_until_the_next_minute() -> None:
    counter = InMemoryCounter()
    limiter = RateLimiter(lambda uid: counter, FixedClock(AT_0930_15))
    _check(limiter, 10)

    with pytest.raises(RateLimitedError) as refused:
        _check(limiter, 1)

    assert (refused.value.window, refused.value.retry_after) == ("minute", 45)
    assert counter.hits["DAY#2026-11-28"] == 10  # the refused one did not use up the day


def test_new_minute_starts_from_zero() -> None:
    counter = InMemoryCounter()
    _check(RateLimiter(lambda uid: counter, FixedClock(AT_0930_15)), 10)

    _check(RateLimiter(lambda uid: counter, FixedClock(AT_0930_15.replace(minute=31))), 1)

    assert counter.hits["MIN#2026-11-28T09:31"] == 1


def test_day_limit_is_the_vietnam_calendar_day() -> None:
    counter = InMemoryCounter()
    late = datetime(2026, 11, 28, 23, 59, 30, tzinfo=VN_TZ)
    _check(RateLimiter(lambda uid: counter, FixedClock(late), per_day=3), 3)

    with pytest.raises(RateLimitedError) as refused:
        _check(RateLimiter(lambda uid: counter, FixedClock(late), per_day=3), 1)

    assert (refused.value.window, refused.value.retry_after) == ("day", 30)
    next_day = datetime(2026, 11, 29, 0, 0, 5, tzinfo=VN_TZ)
    _check(RateLimiter(lambda uid: counter, FixedClock(next_day), per_day=3), 1)
