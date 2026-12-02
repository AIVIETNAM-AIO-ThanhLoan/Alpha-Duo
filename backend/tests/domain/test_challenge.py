from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from app.domain.challenge import (
    Challenge,
    ChallengeDay,
    ChallengeStatus,
    DayResult,
    DayState,
    InvalidChallengeError,
    best_streak,
    can_rescue_yesterday,
    current_streak,
    day_states,
    days_left,
    fold,
    is_completed,
    is_running,
    saved_amount,
    suggest_daily_amount,
    today_status,
    top_spending_items,
)
from app.domain.models import VN_TZ, Transaction, TxType
from tests.seed_data import seed_today, seed_user

START = date(2026, 11, 28)
K, M, R = DayResult.KEPT, DayResult.MISSED, DayResult.RESCUED


def _challenge(start: date = START, target: int = 7, rescues: int = 1) -> Challenge:
    return Challenge(
        "c-1",
        "7 ngày không trà sữa",
        "trà sữa",
        45_000,
        target,
        start,
        ChallengeStatus.ACTIVE,
        rescues,
        datetime(2026, 11, 28, 8, tzinfo=VN_TZ),
    )


def _days(*results: DayResult | None, start: date = START) -> list[ChallengeDay]:
    """One result per day from `start`; None leaves that day unrecorded."""
    return [
        ChallengeDay(start + timedelta(days=n), r) for n, r in enumerate(results) if r is not None
    ]


def _on(n: int) -> date:
    return START + timedelta(days=n)


def test_streak_counts_today_once_recorded_and_yesterday_until_then() -> None:
    days = _days(K, K, K)

    assert current_streak(days, _on(2)) == 3  # today kept
    assert current_streak(days, _on(3)) == 3  # today not recorded yet: the streak still stands
    assert today_status(days, _on(3)) is DayState.PENDING


def test_a_miss_in_the_middle_breaks_the_streak() -> None:
    days = _days(K, K, M, K)

    assert current_streak(days, _on(3)) == 1
    assert best_streak(days) == 2
    assert saved_amount(days, 45_000) == 3 * 45_000


def test_a_rescued_day_keeps_the_streak_and_the_money() -> None:
    days = _days(K, R, K)

    assert current_streak(days, _on(2)) == 3
    assert saved_amount(days, 45_000) == 135_000
    assert today_status(_days(R), _on(0)) is DayState.KEPT


@pytest.mark.parametrize(("forgotten", "streak"), [(1, 0), (2, 0)])
def test_forgotten_days_count_as_missed(forgotten: int, streak: int) -> None:
    days = _days(K, K)  # nothing recorded after day 1
    today = _on(1 + forgotten + 1)

    assert current_streak(days, today) == streak
    states = day_states(_challenge(), days, today)
    assert states[2 : 2 + forgotten] == [DayState.MISSED] * forgotten
    assert states[2 + forgotten] is DayState.PENDING


def test_only_yesterday_can_be_rescued() -> None:
    c = _challenge()
    days = _days(K, K)

    assert can_rescue_yesterday(c, days, _on(3))  # day 2 forgotten
    # Two days forgotten: only day 3 (yesterday) can be rescued, so day 2 stays missed.
    assert can_rescue_yesterday(c, days, _on(4))
    rescued = [*days, ChallengeDay(_on(3), R)]
    assert day_states(c, rescued, _on(4))[2] is DayState.MISSED
    assert current_streak(rescued, _on(4)) == 1
    assert can_rescue_yesterday(c, _days(K, K, None, K), _on(4)) is False  # yesterday recorded
    assert not can_rescue_yesterday(_challenge(rescues=0), days, _on(3))
    assert not can_rescue_yesterday(c, [], _on(0))  # the day before the start


def test_checking_in_twice_the_same_day_keeps_the_first() -> None:
    days = [ChallengeDay(_on(0), K), ChallengeDay(_on(0), M)]

    assert current_streak(days, _on(0)) == 1
    assert saved_amount(days, 45_000) == 45_000


def test_a_streak_across_the_end_of_the_month() -> None:
    days = _days(K, K, K, K, K)  # 28/11 .. 02/12

    assert current_streak(days, date(2026, 12, 2)) == 5
    assert best_streak(days) == 5


def test_completed_exactly_on_the_last_day() -> None:
    c = _challenge()
    six = _days(K, K, K, R, K, K)
    seven = _days(K, K, K, R, K, K, K)

    assert not is_completed(c, six)
    assert days_left(c, six, _on(6)) == 1
    assert is_completed(c, seven)
    assert days_left(c, seven, _on(6)) == 0
    assert saved_amount(seven, c.daily_amount) == 315_000
    assert is_running(c, _on(6)) and not is_running(c, _on(7))


def test_day_states_show_every_challenge_day() -> None:
    states = day_states(_challenge(target=4), _days(K, M), _on(2))

    assert states == [DayState.KEPT, DayState.MISSED, DayState.PENDING, DayState.UPCOMING]


@pytest.mark.parametrize(
    ("target", "amount", "rescues"), [(2, 45_000, 1), (31, 45_000, 1), (7, 999, 1), (7, 45_000, -1)]
)
def test_out_of_range_challenges_are_refused(target: int, amount: int, rescues: int) -> None:
    with pytest.raises(InvalidChallengeError):
        Challenge(
            "c",
            "t",
            "k",
            amount,
            target,
            START,
            ChallengeStatus.ACTIVE,
            rescues,
            datetime.now(VN_TZ),
        )


# ---------- Suggestions (seed data, today = 2026-11-25) ----------


def test_minh_top_items_come_from_his_own_spending() -> None:
    items = top_spending_items(seed_user("minh").transactions, seed_today())

    assert [i.keyword for i in items][:2] == ["Game", "Trà sữa"]
    assert all(i.count >= 3 and i.daily_amount % 1_000 == 0 for i in items)
    assert 3 <= len(items) <= 5


def test_each_user_gets_different_suggestions() -> None:
    def keywords(user: str) -> set[str]:
        return {i.keyword for i in top_spending_items(seed_user(user).transactions, seed_today())}

    assert keywords("minh") != keywords("lan") != keywords("co-ha")
    assert "Cà phê sáng" in keywords("lan")


def test_daily_amount_matches_without_diacritics_and_rounds_to_1000() -> None:
    txs = seed_user("minh").transactions

    with_marks = suggest_daily_amount(txs, "trà sữa", seed_today())
    assert with_marks is not None and with_marks % 1_000 == 0
    assert suggest_daily_amount(txs, "tra sua", seed_today()) == with_marks
    assert fold("Trà Sữa Đêm") == "tra sua dem"


def _tx(day: int, amount: int, note: str) -> Transaction:
    at = datetime(2026, 11, day, 9, tzinfo=VN_TZ)
    return Transaction(f"t{day}{amount}", at, TxType.EXPENSE, amount, "food", note=note)


def test_daily_amount_is_per_spending_day_and_needs_three_transactions() -> None:
    today = date(2026, 11, 25)
    two = [_tx(20, 40_000, "Cà phê"), _tx(21, 50_000, "Cà phê")]
    three = [*two, _tx(21, 10_500, "cà phê sữa")]  # two spends on the 21st

    assert suggest_daily_amount(two, "cà phê", today) is None
    assert suggest_daily_amount(three, "cà phê", today) == 50_000  # 100.500 / 2 days
    assert suggest_daily_amount(three, "nhậu", today) is None


def test_family_health_and_bills_are_never_suggested() -> None:
    items = top_spending_items(seed_user("co-ha").transactions, seed_today())
    keywords = {i.keyword for i in items}

    assert "Mừng cưới" not in keywords and "Thuốc bổ" not in keywords
    assert "Quà sáng" in keywords


def test_the_user_may_still_pick_such_an_item() -> None:
    txs = [
        _tx(20, 400_000, "Mừng cưới"),
        _tx(21, 400_000, "Mừng cưới"),
        _tx(22, 400_000, "Mừng cưới"),
    ]
    txs = [replace(t, category="family") for t in txs]

    assert top_spending_items(txs, date(2026, 11, 25)) == []
    assert suggest_daily_amount(txs, "mừng cưới", date(2026, 11, 25)) == 400_000


def _open(start: date = START) -> Challenge:
    return Challenge(
        "c-2", "Không trà sữa", "trà sữa", 45_000, None, start, ChallengeStatus.ACTIVE, 1,
        datetime(2026, 11, 28, 8, tzinfo=VN_TZ),
    )  # fmt: skip


def test_an_open_ended_streak_runs_until_stopped_and_a_miss_only_resets_it() -> None:
    c = _open()
    days = _days(K, K, K, M, K, K)
    today = _on(40)

    assert is_running(c, today) and c.end_date is None
    assert not is_completed(c, _days(*[K] * 30))
    assert current_streak(days, _on(5)) == 2
    assert best_streak(days) == 3
    assert saved_amount(days, c.daily_amount) == 5 * 45_000
    assert days_left(c, days, _on(5)) is None


def test_open_ended_days_go_from_the_start_through_today() -> None:
    states = day_states(_open(), _days(K, M), _on(3))

    assert states == [DayState.KEPT, DayState.MISSED, DayState.MISSED, DayState.PENDING]
    assert can_rescue_yesterday(_open(), _days(K, K), _on(3))
