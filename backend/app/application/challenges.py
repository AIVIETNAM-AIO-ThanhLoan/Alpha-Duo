"""Savings challenge for the API: read the current one, create, check in, stop.

Tools never get the writer: savings_challenge only reads and proposes a draft; the user
creates it from the card (same rule as reminders, ADR 0006).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.application.chat import REQUEST_BUDGET_SECONDS, Clock, business_now
from app.application.limits import RateLimiter
from app.application.once import OnceRunner
from app.application.ports import (
    ChallengeRecord,
    ChallengeWriter,
    FinanceReader,
    RequestLedger,
)
from app.application.safety import POLL_SECONDS
from app.domain.challenge import (
    RESCUES,
    SUGGEST_WINDOW_DAYS,
    Challenge,
    ChallengeDay,
    ChallengeStatus,
    DayResult,
    DayState,
    SpendingItem,
    best_streak,
    can_rescue_yesterday,
    challenge_title,
    current_streak,
    day_states,
    days_left,
    held_days,
    is_completed,
    is_running,
    saved_amount,
    suggest_daily_amount,
    today_status,
    top_spending_items,
)
from app.domain.models import Tone

ID_PREFIX = "c-"


class ChallengeNotFoundError(LookupError):
    """No challenge open for check-ins (404 CHALLENGE_NOT_FOUND)."""


class ChallengeActiveError(Exception):
    """A challenge is still running (409 CHALLENGE_ALREADY_ACTIVE)."""


class CannotRescueError(Exception):
    """Yesterday cannot be rescued (409 NO_RESCUE_LEFT)."""


class AmountNeededError(Exception):
    """No daily amount given and none in the user's recent spending (400 AMOUNT_NEEDED)."""


Phase = Literal["running", "completed", "ended"]


@dataclass(frozen=True, slots=True)
class DayView:
    day: date
    state: DayState
    amount: int  # saved that day: daily_amount when kept or rescued, else 0


@dataclass(frozen=True, slots=True)
class ChallengeView:
    challenge: Challenge
    phase: Phase
    streak: int
    best_streak: int
    held_days: int
    saved_so_far: int
    saved_if_complete: int | None  # None for an open-ended streak
    days_left: int | None
    today: DayState
    can_rescue_yesterday: bool
    days: tuple[DayView, ...]
    message: str | None = None

    @property
    def today_status(self) -> Literal["kept", "missed", "pending"]:
        """A rescued today counts as kept: the streak goes on."""
        if self.today is DayState.PENDING:
            return "pending"
        return "missed" if self.today is DayState.MISSED else "kept"


def build_view(record: ChallengeRecord, today: date, message: str | None = None) -> ChallengeView:
    c, days = record.challenge, record.days
    states = day_states(c, days, today)
    if c.status is ChallengeStatus.COMPLETED or is_completed(c, days):
        phase: Phase = "completed"
    elif is_running(c, today):
        phase = "running"
    else:
        phase = "ended"
    held = (DayState.KEPT, DayState.RESCUED)
    return ChallengeView(
        challenge=c,
        phase=phase,
        streak=current_streak(days, today),
        best_streak=best_streak(days),
        held_days=held_days(days),
        saved_so_far=saved_amount(days, c.daily_amount),
        saved_if_complete=c.daily_amount * c.target_days if c.target_days else None,
        days_left=days_left(c, days, today) if phase == "running" else None,
        today=today_status(days, today),
        can_rescue_yesterday=phase == "running" and can_rescue_yesterday(c, days, today),
        days=tuple(
            DayView(d, s, c.daily_amount if s in held else 0)
            for d, s in zip(c.dates(today), states, strict=True)
        ),
        message=message,
    )


# ---------- What the app says after a check-in (no AI call) ----------

_KEPT = {
    Tone.CASUAL: "Giữ chuỗi ngon lành! 🔥 {streak} ngày rồi đó",
    Tone.NEUTRAL: "Tuyệt, chuỗi đã lên {streak} ngày 🔥",
    Tone.POLITE: "Giỏi lắm, đã giữ được {streak} ngày liên tiếp rồi 🌸",
}
_RESCUED = {
    Tone.CASUAL: "Cứu chuỗi thành công 🛟 vẫn {streak} ngày nha",
    Tone.NEUTRAL: "Đã dùng lượt cứu chuỗi 🛟 chuỗi vẫn giữ {streak} ngày",
    Tone.POLITE: "Đã dùng lượt cứu chuỗi, chuỗi vẫn giữ được {streak} ngày 🛟",
}
# Losing a streak: always encouraging, never mocking, whatever the tone.
_MISSED = {
    Tone.CASUAL: "Không sao hết, mai làm lại từ đầu là được 💪",
    Tone.NEUTRAL: "Không sao, ngày mai bắt đầu lại nhé 💪",
    Tone.POLITE: "Không sao đâu, ngày mai bắt đầu lại từ từ là được ạ.",
}
_COMPLETED = {
    Tone.CASUAL: "Xong {held}/{target} ngày rồi 🎉 tiết kiệm {saved} luôn",
    Tone.NEUTRAL: "Hoàn thành {held}/{target} ngày 🎉 tiết kiệm {saved}",
    Tone.POLITE: "Đã hoàn thành {held}/{target} ngày, tiết kiệm được {saved} 🎉",
}


def _money(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def checkin_message(view: ChallengeView, result: DayResult, tone: Tone) -> str:
    if view.phase == "completed":
        c = view.challenge
        return _COMPLETED[tone].format(
            held=view.held_days, target=c.target_days, saved=_money(view.saved_so_far)
        )
    template = {DayResult.KEPT: _KEPT, DayResult.RESCUED: _RESCUED, DayResult.MISSED: _MISSED}
    return template[result][tone].format(streak=view.streak)


# ---------- Service ----------


@dataclass(frozen=True, slots=True)
class ChallengeScope:
    finance: FinanceReader
    writer: ChallengeWriter
    ledger: RequestLedger


class ChallengeService:
    def __init__(
        self,
        scope_for: Callable[[str], ChallengeScope],
        clock: Clock,
        limiter: RateLimiter,
        wait_seconds: float = REQUEST_BUDGET_SECONDS,
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self._scope_for = scope_for
        self._clock = clock
        self._once = OnceRunner(clock, limiter, wait_seconds, poll_seconds)

    async def current(self, user_id: str) -> ChallengeView | None:
        """Raises ProfileNotFoundError for an unknown user."""
        finance = self._scope_for(user_id).finance
        await finance.get_profile()
        record = await finance.latest_challenge()
        return build_view(record, self._clock.today()) if record else None

    async def _view(self, scope: ChallengeScope, message: str | None = None) -> ChallengeView:
        record = await scope.finance.latest_challenge()
        if record is None:
            raise ChallengeNotFoundError("no challenge")
        return build_view(record, self._clock.today(), message or None)

    async def suggestions(self, user_id: str, limit: int) -> list[SpendingItem]:
        """The user's most frequent small habits, with a daily amount computed by code."""
        finance = self._scope_for(user_id).finance
        await finance.get_profile()
        today = self._clock.today()
        start = today - timedelta(days=SUGGEST_WINDOW_DAYS)
        return top_spending_items(await finance.list_transactions(start, today), today, limit)

    async def create(
        self,
        user_id: str,
        request_id: str,
        keyword: str,
        target_days: int | None,
        daily_amount: int | None,
    ) -> ChallengeView:
        """No daily_amount: use the user's average spend on it, or AmountNeededError."""
        scope = self._scope_for(user_id)
        today = self._clock.today()
        if daily_amount is None:
            start = today - timedelta(days=SUGGEST_WINDOW_DAYS)
            spending = await scope.finance.list_transactions(start, today)
            daily_amount = suggest_daily_amount(spending, keyword, today)
            if daily_amount is None:
                raise AmountNeededError(keyword)
        amount = daily_amount

        async def work() -> str:
            # The id comes from requestId, so a rerun after a crash finds its own record.
            challenge_id = f"{ID_PREFIX}{request_id}"
            latest = await scope.finance.latest_challenge()
            blocking = latest.challenge if latest else None
            if blocking and blocking.challenge_id != challenge_id and is_running(blocking, today):
                raise ChallengeActiveError(user_id)
            challenge = Challenge(
                challenge_id,
                challenge_title(keyword, target_days),
                keyword,
                amount,
                target_days,
                today,
                ChallengeStatus.ACTIVE,
                RESCUES,
                business_now(self._clock),
            )
            await scope.writer.create(challenge)
            return ""

        await self._once.run(user_id, scope.finance, scope.ledger, f"{request_id}#challenge", work)
        return await self._view(scope)

    async def checkin(
        self,
        user_id: str,
        request_id: str,
        result: Literal["kept", "missed"],
        *,
        rescue: bool,
        yesterday: bool,
    ) -> ChallengeView:
        """`yesterday` only rescues a forgotten yesterday: result must be missed, rescue true."""
        scope = self._scope_for(user_id)
        today = self._clock.today()

        async def work() -> str:
            record = await scope.finance.latest_challenge()
            if record is None or not is_running(record.challenge, today):
                raise ChallengeNotFoundError(user_id)
            c = record.challenge
            day = today - timedelta(days=1) if yesterday else today
            if yesterday and not can_rescue_yesterday(c, record.days, today):
                raise CannotRescueError(user_id)
            if any(d.day == day for d in record.days):
                return ""  # already checked in: the first record of a day stays
            outcome = DayResult(result)
            if outcome is DayResult.MISSED and rescue:
                await scope.writer.use_rescue(c.challenge_id, day)
                outcome = DayResult.RESCUED
            now = business_now(self._clock)
            await scope.writer.record_day(c.challenge_id, day, outcome, request_id, now)
            after = ChallengeRecord(c, (*record.days, ChallengeDay(day, outcome)))
            view = build_view(after, today)
            if is_completed(c, after.days):
                await scope.writer.set_status(c.challenge_id, ChallengeStatus.COMPLETED)
            profile = await scope.finance.get_profile()
            return checkin_message(view, outcome, profile.style.tone)

        key = f"{request_id}#checkin"
        message = await self._once.run(user_id, scope.finance, scope.ledger, key, work)
        return await self._view(scope, message)

    async def stop(self, user_id: str, request_id: str) -> None:
        scope = self._scope_for(user_id)

        async def work() -> str:
            record = await scope.finance.latest_challenge()
            if record is None or record.challenge.status is not ChallengeStatus.ACTIVE:
                raise ChallengeNotFoundError(user_id)
            await scope.writer.set_status(record.challenge.challenge_id, ChallengeStatus.STOPPED)
            return record.challenge.challenge_id

        await self._once.run(user_id, scope.finance, scope.ledger, f"{request_id}#stop", work)
