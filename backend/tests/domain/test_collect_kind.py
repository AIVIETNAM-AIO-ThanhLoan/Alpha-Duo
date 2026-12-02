"""Money friends owe the user (COLLECT) is a reminder only: it never changes a forecast."""

import asyncio
from dataclasses import replace
from datetime import date

import app.modules
from app.application.registry import discover
from app.application.reminder_writes import _dump, _load
from app.application.tools import JsonObject, ToolContext
from app.domain.forecast import forecast_runway
from app.domain.models import Cycle, ExpenseKind, Profile, RecurringExpense
from app.domain.schedule import DuePayment, monthly_fixed_total, upcoming
from tests.fakes import InMemoryFinance
from tests.seed_data import SeedUser, seed_today, seed_user

TODAY = date(2026, 11, 25)
PROFILE = Profile("u", "U", balance=1_000_000, payday=5)


def _once(kind: ExpenseKind, amount: int = 900_000) -> RecurringExpense:
    return RecurringExpense(
        "x", "Đòi tiền đi ăn", amount, Cycle.ONCE, "other", due_date=date(2026, 11, 27), kind=kind
    )


def test_forecast_ignores_money_to_collect() -> None:
    plain = forecast_runway(PROFILE, [], [], TODAY)
    collect = forecast_runway(PROFILE, [_once(ExpenseKind.COLLECT)], [], TODAY)
    pay = forecast_runway(PROFILE, [_once(ExpenseKind.PAY)], [], TODAY)

    assert collect.shortfall_at_payday == plain.shortfall_at_payday == 1_000_000
    assert pay.shortfall_at_payday == 100_000


def test_upcoming_keeps_the_kind_and_monthly_total_skips_collect() -> None:
    monthly = replace(_once(ExpenseKind.COLLECT), cycle=Cycle.MONTHLY, due_day=27, due_date=None)

    assert upcoming([_once(ExpenseKind.COLLECT)], TODAY)[0].kind is ExpenseKind.COLLECT
    assert monthly_fixed_total([monthly]) == 0


def test_recurring_expenses_tool_does_not_list_money_to_collect() -> None:
    user = seed_user("minh")
    with_collect = replace(user, expenses=[*user.expenses, _once(ExpenseKind.COLLECT)])

    assert _overview(with_collect) == _overview(user)


def _overview(user: SeedUser) -> JsonObject:
    tool = discover(app.modules, ["recurring_expenses"])["recurring_expenses"]
    ctx = ToolContext("minh", seed_today(), InMemoryFinance(user))
    return asyncio.run(tool.invoke(ctx, {})).content


def test_stored_write_results_from_before_kind_still_load() -> None:
    old = '["u-1", "Sinh nhật", "2026-11-28", 50000]'
    new = DuePayment("u-2", "Đòi tiền", date(2026, 11, 28), 1, ExpenseKind.COLLECT)

    assert _load(old).kind is ExpenseKind.PAY
    assert _load(_dump(new)) == new
