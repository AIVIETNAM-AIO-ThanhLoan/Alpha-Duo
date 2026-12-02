"""savings_challenge on the seed data (today = 2026-11-25). The tool never writes."""

import asyncio
from datetime import date, datetime, timedelta

import pytest

import app.modules
from app.application.ports import ChallengeRecord
from app.application.registry import discover
from app.application.reply_filter import is_serious
from app.application.tools import ChallengeDraft, ToolContext, ToolResult
from app.domain.challenge import Challenge, ChallengeDay, ChallengeStatus, DayResult
from app.domain.models import VN_TZ
from tests.fakes import InMemoryFinance
from tests.seed_data import seed_today, seed_user

TODAY = seed_today()


def _running(*results: DayResult) -> ChallengeRecord:
    start = TODAY - timedelta(days=len(results))
    c = Challenge(
        "c-1", "7 ngày không trà sữa", "trà sữa", 45_000, 7, start, ChallengeStatus.ACTIVE, 1,
        datetime(2026, 11, 20, tzinfo=VN_TZ),
    )  # fmt: skip
    days = tuple(ChallengeDay(start + timedelta(days=n), r) for n, r in enumerate(results))
    return ChallengeRecord(c, days)


def _call(
    raw: dict[str, object], user: str = "minh", record: ChallengeRecord | None = None
) -> ToolResult:
    tool = discover(app.modules, ["savings_challenge"])["savings_challenge"]
    ctx = ToolContext(user, TODAY, InMemoryFinance(seed_user(user), record))
    return asyncio.run(tool.invoke(ctx, raw))


def test_suggest_uses_the_users_own_habits() -> None:
    minh = _call({"action": "suggest"}).content["suggestions"]
    lan = _call({"action": "suggest"}, user="lan").content["suggestions"]

    assert [s["keyword"] for s in minh][:2] == ["Game", "Trà sữa"]  # type: ignore[index]
    assert "Cà phê sáng" in [s["keyword"] for s in lan]  # type: ignore[union-attr, index]
    assert minh[1]["label"].startswith("Trà sữa · khoảng ")  # type: ignore[index]


def test_propose_from_history_is_a_draft_only() -> None:
    result = _call({"action": "propose", "keyword": "tra sua", "targetDays": 7})

    draft = result.content["draft"]
    assert isinstance(draft, dict) and draft["fromHistory"] is True
    assert draft["title"] == "7 ngày không tra sua"
    assert draft["savedIfComplete"] == draft["dailyAmount"] * 7
    assert isinstance(result.suggestion, ChallengeDraft)
    assert result.suggestion.daily_amount == draft["dailyAmount"]


def test_an_item_not_in_the_spending_needs_the_users_amount() -> None:
    asked = _call({"action": "propose", "keyword": "nhậu"})
    told = _call({"action": "propose", "keyword": "nhậu", "dailyAmount": 150_000})

    assert asked.content["needsAmount"] is True and asked.content["draft"] is None
    assert asked.suggestion is None
    draft = told.content["draft"]
    assert isinstance(draft, dict)
    assert (draft["dailyAmount"], draft["fromHistory"]) == (150_000, False)


def test_only_one_running_challenge() -> None:
    result = _call({"action": "propose", "keyword": "Grab"}, record=_running(DayResult.KEPT))

    assert result.content["blockedByRunning"] is True
    assert result.suggestion is None


def test_status_copies_numbers_from_code() -> None:
    record = _running(DayResult.KEPT, DayResult.KEPT, DayResult.RESCUED)
    current = _call({"action": "status"}, record=record).content["current"]

    assert isinstance(current, dict)
    assert (current["streak"], current["savedSoFar"], current["daysLeft"]) == (3, 135_000, 4)
    assert current["todayStatus"] == "pending"
    assert current["savedLabel"] == "Không trà sữa từ 22/11 tới nay, đã tiết kiệm 135.000đ"
    assert current["remainingLabel"] == "Giữ đủ 7 ngày sẽ được 315.000đ · còn 4 ngày"
    assert current["streakLabel"] == "Chuỗi hiện tại 3 ngày (7 ngày không trà sữa)"


def test_no_challenge_status_is_null() -> None:
    assert _call({"action": "status"}).content["current"] is None


def test_labels_never_read_as_bad_news_even_after_a_lost_streak() -> None:
    lost = _call({"action": "status"}, record=_running(DayResult.KEPT, DayResult.MISSED))
    current = lost.content["current"]
    assert isinstance(current, dict)

    for key in ("streakLabel", "savedLabel", "remainingLabel"):
        assert not is_serious(str(current[key]), serious_mode=False)


@pytest.mark.parametrize(
    "raw",
    [
        {},
        {"action": "start"},
        {"action": "propose"},
        {"action": "propose", "keyword": "trà sữa", "targetDays": 2},
        {"action": "propose", "keyword": "trà sữa", "targetDays": 31},
        {"action": "propose", "keyword": "trà sữa", "targetDays": "7n"},
        {"action": "propose", "keyword": "trà sữa", "dailyAmount": 999},
        {"action": "propose", "keyword": "trà sữa", "dailyAmount": 45_000.5},
        {"action": "propose", "keyword": "x" * 41},
        {"action": "status", "userId": "lan"},
        {"action": "status", "streak": 10},
    ],
)
def test_bad_input_is_rejected(raw: dict[str, object]) -> None:
    result = _call(raw)

    assert not result.ok
    assert "Invalid input" in str(result.content["error"])


def test_the_dates_are_today_based() -> None:
    assert _call({"action": "status"}).content["today"] == date(2026, 11, 25).isoformat()
