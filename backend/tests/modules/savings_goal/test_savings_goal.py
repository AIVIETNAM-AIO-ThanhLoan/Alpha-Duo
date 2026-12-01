import asyncio
from datetime import date

import pytest

import app.modules
from app.application.registry import discover
from app.application.tools import ToolResult
from app.modules.savings_goal.deadline import DeadlineError, parse_deadline, resolve_deadline
from app.modules.savings_goal.plan import GoalStatus, plan_savings
from tests.fakes import seed_context

TODAY = date(2026, 11, 25)


def _call(user_id: str, raw: dict[str, object]) -> ToolResult:
    tool = discover(app.modules, ["savings_goal"])["savings_goal"]
    return asyncio.run(tool.invoke(seed_context(user_id), raw))


@pytest.mark.parametrize(
    ("amount", "days", "status", "cut", "percent"),
    [
        (500_000, 50, GoalStatus.FEASIBLE, 10_000, 10),
        (1_000_000, 30, GoalStatus.HARD, 34_000, 34),  # 33.334đ rounds up to 34.000đ
        (1_500_000, 30, GoalStatus.HARD, 50_000, 50),
        (3_000_000, 30, GoalStatus.UNREALISTIC, 100_000, 100),
    ],
)
def test_status_follows_the_share_of_daily_spending(
    amount: int, days: int, status: GoalStatus, cut: int, percent: int
) -> None:
    deadline = date.fromordinal(TODAY.toordinal() + days)

    p = plan_savings(amount, deadline, TODAY, 100_000, lasts_until_payday=True)

    assert (p.status, p.daily_cut, p.cut_percent, p.days_left) == (status, cut, percent, days)
    assert p.max_daily_spend == max(100_000 - cut, 0)


def test_hard_goal_suggests_a_later_deadline_or_a_smaller_sum() -> None:
    p = plan_savings(1_000_000, date(2026, 12, 25), TODAY, 100_000, lasts_until_payday=True)

    assert p.comfort_cut == 25_000
    assert p.suggested_deadline == date(2027, 1, 4)  # 40 days at 25.000đ
    assert p.achievable_amount == 750_000  # 30 days at 25.000đ


def test_feasible_goal_has_no_suggestion() -> None:
    p = plan_savings(300_000, date(2026, 12, 25), TODAY, 100_000, lasts_until_payday=True)

    assert p.status is GoalStatus.FEASIBLE
    assert p.suggested_deadline is None and p.achievable_amount is None


def test_small_goal_is_not_feasible_when_money_runs_out_before_payday() -> None:
    p = plan_savings(300_000, date(2026, 12, 25), TODAY, 100_000, lasts_until_payday=False)

    assert p.status is GoalStatus.HARD
    assert p.suggested_deadline is None  # the cut is already small; the problem is payday


@pytest.mark.parametrize(
    ("amount", "deadline", "spend", "status"),
    [
        (0, date(2026, 12, 25), 100_000, GoalStatus.INVALID_AMOUNT),
        (-5_000, date(2026, 12, 25), 100_000, GoalStatus.INVALID_AMOUNT),
        (100_000, TODAY, 100_000, GoalStatus.DEADLINE_PASSED),
        (100_000, date(2026, 11, 1), 100_000, GoalStatus.DEADLINE_PASSED),
        (100_000, date(2026, 12, 25), 0, GoalStatus.NO_SPENDING_DATA),
    ],
)
def test_goals_that_cannot_be_planned(
    amount: int, deadline: date, spend: int, status: GoalStatus
) -> None:
    p = plan_savings(amount, deadline, TODAY, spend, lasts_until_payday=True)

    assert p.status is status
    assert (p.daily_cut, p.suggested_deadline) == (0, None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("31/12", date(2026, 12, 31)),
        ("20/11", date(2027, 11, 20)),  # already past this year: the next one
        ("25/11", date(2027, 11, 25)),  # today is not a deadline
        ("6/2/2027", date(2027, 2, 6)),
        ("2027-02-06", date(2027, 2, 6)),
        ("01/11/2026", date(2026, 11, 1)),  # a past date with a year is kept as is
    ],
)
def test_parse_deadline(text: str, expected: date) -> None:
    assert parse_deadline(text, TODAY) == expected


@pytest.mark.parametrize("text", ["31/02", "Tết", "13/13/2026", ""])
def test_unreadable_deadline(text: str) -> None:
    with pytest.raises(DeadlineError):
        parse_deadline(text, TODAY)


def test_relative_deadlines() -> None:
    assert resolve_deadline(TODAY, None, 30, None) == date(2026, 12, 25)
    assert resolve_deadline(TODAY, None, None, "this_month") == date(2026, 11, 30)
    assert resolve_deadline(TODAY, None, None, "next_month") == date(2026, 12, 31)
    assert resolve_deadline(date(2026, 12, 3), None, None, "next_month") == date(2027, 1, 31)
    assert resolve_deadline(TODAY, None, None, "this_year") == date(2026, 12, 31)


def test_lan_goal_through_the_tool() -> None:
    result = _call("lan", {"amount": 5_000_000, "byEndOf": "this_year", "purpose": "du lịch"})

    assert result.ok
    c = result.content
    assert (c["status"], c["dailyVariable"], c["dailyCut"], c["deadline"]) == (
        "hard",
        366_785,
        139_000,
        "2026-12-31",
    )
    assert c["planLabel"] == (
        "Để dành 5.000.000đ trước 31/12 (còn 36 ngày): mỗi ngày bớt 139.000đ, khoảng 38% "
        "mức tiêu hằng ngày hiện nay (366.785đ), tức mỗi ngày chỉ tiêu tối đa 227.785đ. "
        "Mục tiêu này khá khó, phải giữ chi tiêu rất chặt"
    )
    assert c["suggestionLabel"] == (
        "Gợi ý: nếu mỗi ngày chỉ bớt 91.000đ (khoảng 25%) thì lùi hạn tới 19/01/2027, "
        "hoặc giảm mục tiêu còn 3.276.000đ trước 31/12"
    )
    assert c["paydayWarning"] is None


def test_minh_is_warned_that_money_does_not_last_until_payday() -> None:
    c = _call("minh", {"amount": 500_000, "deadline": "31/12"}).content

    assert c["status"] == "hard" and c["lastsUntilPayday"] is False
    assert c["paydayWarning"] == (
        "Lưu ý: với mức tiêu hiện nay, dự kiến hết tiền ngày 29/11, trước ngày lương 05/12; "
        "nên lo đủ tiêu tới lương trước"
    )


@pytest.mark.parametrize(
    "raw",
    [
        {"amount": 1_000_000},
        {"amount": 1_000_000, "deadline": "31/12", "withinDays": 30},
        {"amount": 1_000_000, "withinDays": 0},
        {"amount": 1_000_000, "deadline": "31/02"},
        {"amount": 1_000_000, "deadline": "31/12", "userId": "lan"},
    ],
)
def test_bad_input_is_a_tool_error_not_a_crash(raw: dict[str, object]) -> None:
    result = _call("minh", raw)

    assert not result.ok and "error" in result.content
