"""DEMO_TODAY pins the business date everywhere the user sees one, and nowhere else."""

import asyncio
from dataclasses import dataclass
from datetime import date, datetime

import app.modules
from app.adapters.clock import VietnamClock
from app.application.chat import business_now
from app.application.limits import RateLimiter
from app.application.registry import discover
from app.application.reminders import ReminderService
from app.application.summary import SummaryService
from app.application.tools import ToolContext
from app.domain.models import VN_TZ
from tests.fakes import InMemoryCounter, InMemoryFinance
from tests.seed_data import expectations, seed_user

DEMO_DAY = date(2026, 11, 25)
REAL_NOW = datetime(2026, 11, 28, 10, 15, 30, tzinfo=VN_TZ)


@dataclass(frozen=True)
class PinnedClock:
    """What VietnamClock does on Lambda with DEMO_TODAY=2026-11-25, three days later."""

    def now(self) -> datetime:
        return REAL_NOW

    def today(self) -> date:
        return DEMO_DAY


def _finance(user_id: str) -> InMemoryFinance:
    return InMemoryFinance(seed_user(user_id))


def test_summary_and_reminders_report_the_demo_date() -> None:
    summary = asyncio.run(SummaryService(_finance, PinnedClock()).summary("minh"))
    card = asyncio.run(ReminderService(_finance, PinnedClock()).card("minh"))

    expected_as_of = datetime(2026, 11, 25, 10, 15, 30, tzinfo=VN_TZ)
    assert summary.as_of == expected_as_of and card.as_of == expected_as_of
    assert summary.days_to_payday == 10 and summary.next_payday == date(2026, 12, 5)
    week = expectations()["users"]["minh"]["questions"][1]["answer"]["items"]
    assert [p.due_date.isoformat() for p in card.upcoming] == [i["dueDate"] for i in week]


def test_runway_tells_the_model_which_day_it_computed_for() -> None:
    tool = discover(app.modules, ["runway"])["runway"]

    content = asyncio.run(tool.invoke(ToolContext("minh", DEMO_DAY, _finance("minh")), {})).content

    assert content["today"] == "2026-11-25"
    assert (content["daysToPayday"], content["daysUntilBroke"]) == (10, 4)
    assert content["shortfallDaysBeforePayday"] == 6


def test_rate_limits_keep_using_the_real_clock() -> None:
    counter = InMemoryCounter()

    asyncio.run(RateLimiter(lambda uid: counter, PinnedClock()).check("minh"))

    assert set(counter.hits) == {"MIN#2026-11-28T10:15", "DAY#2026-11-28"}


def test_vietnam_clock_with_and_without_demo_today() -> None:
    pinned = VietnamClock(DEMO_DAY)
    real = VietnamClock(None)

    assert pinned.today() == DEMO_DAY
    assert business_now(pinned).date() == DEMO_DAY
    assert business_now(pinned).tzinfo is not None
    assert real.today() == real.now().date()
    # Empty DEMO_TODAY: business time is the real time (same date, within a second).
    gap = abs((business_now(real) - real.now()).total_seconds())
    assert business_now(real).date() == real.now().date() and gap < 1
