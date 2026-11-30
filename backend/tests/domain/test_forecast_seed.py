"""Cross-check domain formulas against scripts/seed-expectations.json for all sample users."""

from datetime import date

import pytest

from app.domain.forecast import forecast_runway
from app.domain.schedule import overdue, upcoming
from tests.seed_data import expectations, seed_today, seed_user

USERS = ["minh", "lan", "co-ha"]


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


@pytest.mark.parametrize("user_id", USERS)
def test_runway_matches_expectations(user_id: str) -> None:
    user = seed_user(user_id)
    expected = expectations()["users"][user_id]

    result = forecast_runway(user.profile, user.expenses, user.transactions, seed_today())

    assert result.balance == expected["balance"]
    assert result.daily_variable == expected["dailyVariable"]
    assert result.next_payday.isoformat() == expected["nextPayday"]
    assert _iso(result.run_out_date) == expected["runOutDate"]
    assert result.shortfall_at_payday == expected["shortfallAtPayday"]
    spent = expected["questions"][2]["answer"]["spentThisMonth"]
    assert result.spent_this_month == spent


@pytest.mark.parametrize("user_id", USERS)
def test_upcoming_matches_expectations(user_id: str) -> None:
    user = seed_user(user_id)

    result = upcoming(user.expenses, seed_today())

    assert [
        {
            "recurId": p.recur_id,
            "name": p.name,
            "dueDate": p.due_date.isoformat(),
            "amount": p.amount,
        }
        for p in result
    ] == expectations()["users"][user_id]["upcoming"]


def test_minh_runs_out_six_days_before_payday() -> None:
    user = seed_user("minh")

    result = forecast_runway(user.profile, user.expenses, user.transactions, seed_today())

    assert not result.enough
    assert result.days_before_payday == 6
    assert result.days_until_broke == 4  # 25/11 -> 29/11


def test_days_until_broke_is_zero_when_money_lasts() -> None:
    user = seed_user("lan")

    result = forecast_runway(user.profile, user.expenses, user.transactions, seed_today())

    assert result.enough and result.run_out_date is None
    assert result.days_until_broke == 0 and result.days_before_payday is None


def test_only_minh_has_an_overdue_reminder() -> None:
    late = {u: overdue(seed_user(u).reminders, seed_today()) for u in USERS}

    assert [(r.recur_id, r.due_date.isoformat()) for r in late["minh"]] == [("wifi", "2026-11-10")]
    assert late["lan"] == [] and late["co-ha"] == []


@pytest.mark.parametrize("user_id", USERS)
def test_daily_balances_run_from_today_to_payday(user_id: str) -> None:
    user = seed_user(user_id)

    result = forecast_runway(user.profile, user.expenses, user.transactions, seed_today())

    days = result.days
    assert days[0].day == seed_today() and days[0].balance == result.balance and days[0].due == ()
    assert days[-1].day == result.next_payday
    assert days[-1].balance == result.shortfall_at_payday
    assert len(days) == result.days_to_payday + 1
    for before, after in zip(days, days[1:], strict=False):
        spent = result.daily_variable + sum(e.amount for e in after.due)
        assert after.balance == before.balance - spent
