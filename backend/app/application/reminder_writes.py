"""Create, edit and delete reminders (RECUR records) for the API only.

Tools never get this service or its writer port: they keep the read-only FinanceReader.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import date, timedelta

from app.application.chat import REQUEST_BUDGET_SECONDS, ChatTimeoutError, Clock
from app.application.limits import RateLimiter
from app.application.ports import (
    FinanceReader,
    RecurringWriter,
    ReminderNotFoundError,
    RequestLedger,
)
from app.application.safety import IDEMPOTENCY_TTL, POLL_SECONDS
from app.domain.models import ExpenseKind, RecurringExpense
from app.domain.recurring import MAX_ACTIVE, check_due_date, new_expense, reschedule, shown_dates
from app.domain.schedule import DuePayment

# User-made ids carry this prefix; their deleted records may be purged by the table's TTL.
USER_ID_PREFIX = "u-"
TOMBSTONE_TTL = timedelta(days=30)


class ReminderLimitError(Exception):
    """The user already has MAX_ACTIVE reminders."""


@dataclass(frozen=True, slots=True)
class ReminderChange:
    name: str | None = None
    amount: int | None = None
    due_date: date | None = None


@dataclass(frozen=True, slots=True)
class WriteScope:
    finance: FinanceReader
    writer: RecurringWriter
    ledger: RequestLedger


def _dump(p: DuePayment) -> str:
    return json.dumps([p.recur_id, p.name, p.due_date.isoformat(), p.amount, p.kind.value])


def _load(text: str) -> DuePayment:
    # Results stored before `kind` existed have four items.
    recur_id, name, due, amount, *rest = json.loads(text)
    kind = ExpenseKind(rest[0]) if rest else ExpenseKind.PAY
    return DuePayment(recur_id, name, date.fromisoformat(due), amount, kind)


class ReminderWriteService:
    def __init__(
        self,
        scope_for: Callable[[str], WriteScope],
        clock: Clock,
        limiter: RateLimiter,
        wait_seconds: float = REQUEST_BUDGET_SECONDS,
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self._scope_for = scope_for
        self._clock = clock
        self._limiter = limiter
        self._wait = wait_seconds
        self._poll = poll_seconds

    async def _once(
        self, user_id: str, scope: WriteScope, key: str, work: Callable[[], Awaitable[str]]
    ) -> str:
        """Same rules as POST /chat: replay when done, wait while running, rerun after failure.

        `key` names the operation too, because the app reuses one requestId for saving and
        deleting from the same sheet.
        """
        await scope.finance.get_profile()  # an unknown user must not leave any record behind
        loop = asyncio.get_running_loop()
        give_up_at = loop.time() + self._wait
        while True:
            now = self._clock.now()
            entry = await scope.ledger.begin(key, now, now + IDEMPOTENCY_TTL)
            if entry is None:
                break
            if entry.status == "done" and entry.result is not None:
                return entry.result
            if loop.time() >= give_up_at:
                raise ChatTimeoutError("duplicate request is still running")
            await asyncio.sleep(self._poll)
        try:
            await self._limiter.check(user_id)
            result = await work()
            # Inside the try: every write below can be repeated safely with the same requestId.
            await scope.ledger.finish_with(key, result)
        except Exception:
            await scope.ledger.fail(key)
            raise
        return result

    async def create(
        self,
        user_id: str,
        request_id: str,
        name: str,
        amount: int,
        due: date,
        *,
        monthly: bool,
        kind: ExpenseKind = ExpenseKind.PAY,
    ) -> DuePayment:
        scope = self._scope_for(user_id)

        async def work() -> str:
            # The id comes from requestId, so a rerun after a crash finds its own record.
            recur_id = f"{USER_ID_PREFIX}{request_id}"
            check_due_date(due, self._clock.today())
            expense = new_expense(recur_id, name, amount, due, monthly=monthly, kind=kind)
            existing = [e for e in await scope.finance.list_recurring() if e.active]
            if all(e.recur_id != recur_id for e in existing):
                if len(existing) >= MAX_ACTIVE:
                    raise ReminderLimitError(user_id)
                await scope.writer.create(expense)
            return _dump(DuePayment(recur_id, name, due, amount, kind))

        return _load(await self._once(user_id, scope, f"{request_id}#create", work))

    async def update(
        self, user_id: str, request_id: str, recur_id: str, change: ReminderChange
    ) -> DuePayment:
        scope = self._scope_for(user_id)

        async def work() -> str:
            expense = await _find(scope.finance, recur_id)
            shown = shown_dates(expense, await scope.finance.list_reminders(), self._clock.today())
            moved = expense
            # The card always sends the date; one it already shows must not move the schedule.
            if change.due_date is not None and change.due_date not in shown:
                check_due_date(change.due_date, self._clock.today())
                moved = reschedule(expense, change.due_date)
            edited = replace(
                moved,
                name=expense.name if change.name is None else change.name,
                amount=expense.amount if change.amount is None else change.amount,
            )
            await scope.writer.update(expense, edited)
            due = change.due_date or next(iter(shown), self._clock.today())
            return _dump(DuePayment(recur_id, edited.name, due, edited.amount, edited.kind))

        return _load(await self._once(user_id, scope, f"{request_id}#update#{recur_id}", work))

    async def delete(self, user_id: str, request_id: str, recur_id: str) -> str:
        scope = self._scope_for(user_id)

        async def work() -> str:
            # Only user-made records expire: a purged sample one would bring its REMIND back.
            purge_at = self._clock.now() + TOMBSTONE_TTL
            expires_at = purge_at if recur_id.startswith(USER_ID_PREFIX) else None
            await scope.writer.deactivate(recur_id, request_id, expires_at)
            return recur_id

        return await self._once(user_id, scope, f"{request_id}#delete#{recur_id}", work)


async def _find(finance: FinanceReader, recur_id: str) -> RecurringExpense:
    for expense in await finance.list_recurring():
        if expense.recur_id == recur_id and expense.active:
            return expense
    raise ReminderNotFoundError(recur_id)
