"""Savings challenge with a daily streak ("không trà sữa"). Pure rules, no I/O.

Open-ended by default, like a TikTok streak: it counts from start_date until the user stops
it, and a miss only sends the streak back to 0. With target_days ("7 ngày không trà sữa")
it runs on that many days and completes when every one is held. Each day is kept, missed
or rescued (a miss forgiven by the one rescue); a past day with no record counts as missed.
"""

import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum

from app.domain.models import Transaction, TxType

MIN_DAYS = 3
MAX_DAYS = 30
MIN_DAILY = 1_000
MAX_DAILY = 1_000_000
RESCUES = 1
# Long enough to see a weekly habit a few times, short enough to still be the user's habit.
SUGGEST_WINDOW_DAYS = 42
MIN_MATCHES = 3
# Only habits worth giving up are suggested. Family events (weddings, memorials), health
# (medicine) and bills are never suggested; the user may still pick them on purpose.
SUGGESTED_CATEGORIES = frozenset({"food", "transport", "shopping", "entertainment"})


class DayResult(StrEnum):
    KEPT = "kept"
    MISSED = "missed"
    RESCUED = "rescued"


class ChallengeStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    STOPPED = "stopped"


class DayState(StrEnum):
    """How a calendar day of the challenge looks today (adds the two unrecorded states)."""

    KEPT = "kept"
    MISSED = "missed"
    RESCUED = "rescued"
    PENDING = "pending"  # today, not recorded yet
    UPCOMING = "upcoming"


class InvalidChallengeError(ValueError):
    """Days, amount or keyword out of range."""


@dataclass(frozen=True, slots=True)
class Challenge:
    challenge_id: str
    title: str
    keyword: str  # user text: data only
    daily_amount: int
    target_days: int | None  # None: open-ended streak
    start_date: date
    status: ChallengeStatus
    rescues_left: int
    created_at: datetime

    def __post_init__(self) -> None:
        if self.target_days is not None and not MIN_DAYS <= self.target_days <= MAX_DAYS:
            raise InvalidChallengeError("target_days out of range")
        if not MIN_DAILY <= self.daily_amount <= MAX_DAILY:
            raise InvalidChallengeError("daily_amount out of range")
        if self.rescues_left < 0:
            raise InvalidChallengeError("rescues_left must not be negative")

    @property
    def end_date(self) -> date | None:
        if self.target_days is None:
            return None
        return self.start_date + timedelta(days=self.target_days - 1)

    def dates(self, today: date) -> list[date]:
        """Every day of a fixed challenge; for an open-ended one, start through today."""
        last = self.end_date or today
        return [
            self.start_date + timedelta(days=n) for n in range((last - self.start_date).days + 1)
        ]


@dataclass(frozen=True, slots=True)
class ChallengeDay:
    day: date
    result: DayResult


def challenge_title(keyword: str, target_days: int | None) -> str:
    if target_days is None:
        return f"Không {keyword}"
    return f"{target_days} ngày không {keyword}"


def _by_day(days: Iterable[ChallengeDay]) -> dict[date, DayResult]:
    # The first record of a day wins; the store never overwrites one either.
    found: dict[date, DayResult] = {}
    for d in days:
        found.setdefault(d.day, d.result)
    return found


def _held(result: DayResult | None) -> bool:
    return result in (DayResult.KEPT, DayResult.RESCUED)


def current_streak(days: Iterable[ChallengeDay], today: date) -> int:
    """Consecutive held days ending today, or yesterday while today is not recorded yet."""
    results = _by_day(days)
    day = today if today in results else today - timedelta(days=1)
    streak = 0
    while _held(results.get(day)):
        streak += 1
        day -= timedelta(days=1)
    return streak


def best_streak(days: Iterable[ChallengeDay]) -> int:
    results = _by_day(days)
    best = run = 0
    previous: date | None = None
    for day in sorted(results):
        if not _held(results[day]):
            run, previous = 0, None
            continue
        run = run + 1 if previous == day - timedelta(days=1) else 1
        previous = day
        best = max(best, run)
    return best


def held_days(days: Iterable[ChallengeDay]) -> int:
    return sum(1 for r in _by_day(days).values() if _held(r))


def saved_amount(days: Iterable[ChallengeDay], daily_amount: int) -> int:
    """Kept and rescued days each save daily_amount; a missed day saves nothing."""
    return held_days(days) * daily_amount


def today_status(days: Iterable[ChallengeDay], today: date) -> DayState:
    result = _by_day(days).get(today)
    if result is None:
        return DayState.PENDING
    return DayState.MISSED if result is DayResult.MISSED else DayState.KEPT


def day_states(c: Challenge, days: Iterable[ChallengeDay], today: date) -> list[DayState]:
    """One state per challenge day, in order. Past days without a record are missed."""
    results = _by_day(days)
    states: list[DayState] = []
    for day in c.dates(today):
        result = results.get(day)
        if result is not None:
            states.append(DayState(result.value))
        elif day < today:
            states.append(DayState.MISSED)
        elif day == today:
            states.append(DayState.PENDING)
        else:
            states.append(DayState.UPCOMING)
    return states


def days_left(c: Challenge, days: Iterable[ChallengeDay], today: date) -> int | None:
    """Days from today on that still need a check-in; None for an open-ended streak."""
    if c.target_days is None:
        return None
    results = _by_day(days)
    return sum(1 for d in c.dates(today) if d >= today and d not in results)


def is_completed(c: Challenge, days: Iterable[ChallengeDay]) -> bool:
    """Every day of a fixed challenge was kept or rescued. An open-ended one never ends."""
    if c.target_days is None:
        return False
    results = _by_day(days)
    return all(_held(results.get(d)) for d in c.dates(c.start_date))


def is_running(c: Challenge, today: date) -> bool:
    """Still open for check-ins: active, started and (if fixed) not past its last day."""
    end = c.end_date
    return (
        c.status is ChallengeStatus.ACTIVE
        and c.start_date <= today
        and (end is None or today <= end)
    )


def can_rescue_yesterday(c: Challenge, days: Iterable[ChallengeDay], today: date) -> bool:
    """Only the day before today, only if it belongs to the challenge and was not recorded."""
    yesterday = today - timedelta(days=1)
    return (
        c.status is ChallengeStatus.ACTIVE
        and c.rescues_left > 0
        and c.start_date <= yesterday
        and (c.end_date is None or yesterday <= c.end_date)
        and yesterday not in _by_day(days)
    )


# ---------- Suggestions from the user's own spending ----------


@dataclass(frozen=True, slots=True)
class SpendingItem:
    keyword: str
    count: int
    daily_amount: int


def fold(text: str) -> str:
    """Lowercase without Vietnamese marks, so 'tra sua' matches 'Trà sữa'."""
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn").strip()


def _label(t: Transaction) -> str | None:
    """What the user would call this spend: their note, else the merchant."""
    return (t.note or t.merchant or "").strip() or None


def _variable_spending(transactions: Iterable[Transaction], today: date) -> list[Transaction]:
    start = today - timedelta(days=SUGGEST_WINDOW_DAYS)
    return [
        t
        for t in transactions
        if t.type is TxType.EXPENSE and t.recur_id is None and start <= t.local_date < today
    ]


def _round_thousand(amount: float) -> int:
    return int(amount / 1_000 + 0.5) * 1_000


def _daily_average(matches: Sequence[Transaction]) -> int:
    """Average spend per day that had any spend on it, rounded to 1.000đ."""
    spend_days = {t.local_date for t in matches}
    return _round_thousand(sum(t.amount for t in matches) / len(spend_days))


def suggest_daily_amount(
    transactions: Iterable[Transaction], keyword: str, today: date
) -> int | None:
    """None when fewer than 3 recent transactions match the keyword."""
    wanted = fold(keyword)
    if not wanted:
        return None
    matches = [
        t
        for t in _variable_spending(transactions, today)
        if wanted in fold(t.note or "") or wanted in fold(t.merchant or "")
    ]
    if len(matches) < MIN_MATCHES:
        return None
    return min(max(_daily_average(matches), MIN_DAILY), MAX_DAILY)


def top_spending_items(
    transactions: Iterable[Transaction], today: date, limit: int = 5
) -> list[SpendingItem]:
    """The user's most frequent small habits, most frequent first, then by total spent."""
    groups: dict[str, list[Transaction]] = {}
    names: dict[str, str] = {}
    for t in _variable_spending(transactions, today):
        if t.category not in SUGGESTED_CATEGORIES:
            continue
        label = _label(t)
        if label is None:
            continue
        key = fold(label)
        groups.setdefault(key, []).append(t)
        names.setdefault(key, label)
    ranked = sorted(
        (g for g in groups.items() if len(g[1]) >= MIN_MATCHES),
        key=lambda g: (-len(g[1]), -sum(t.amount for t in g[1]), g[0]),
    )
    return [
        SpendingItem(names[key], len(txs), min(max(_daily_average(txs), MIN_DAILY), MAX_DAILY))
        for key, txs in ranked[:limit]
    ]
