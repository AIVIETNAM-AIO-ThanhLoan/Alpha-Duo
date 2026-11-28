from datetime import date, datetime, timedelta

from app.domain.forecast import CategoryTotal, top_variable_category
from app.domain.models import VN_TZ, Transaction, TxType

TODAY = date(2026, 11, 25)
PRIORITY = ("food", "transport", "shopping", "other")


def _tx(
    category: str,
    amount: int,
    days_ago: int = 1,
    type_: TxType = TxType.EXPENSE,
    recur_id: str | None = None,
) -> Transaction:
    when = datetime.combine(TODAY - timedelta(days=days_ago), datetime.min.time(), VN_TZ)
    return Transaction(f"tx-{category}-{days_ago}", when, type_, amount, category, recur_id)


def _top(transactions: list[Transaction]) -> CategoryTotal | None:
    return top_variable_category(transactions, TODAY, PRIORITY)


def test_largest_total_wins() -> None:
    txs = [_tx("food", 100), _tx("food", 150, days_ago=2), _tx("shopping", 200)]

    assert _top(txs) == CategoryTotal("food", 250)


def test_tie_goes_to_the_earlier_category_in_the_table() -> None:
    assert _top([_tx("shopping", 300), _tx("transport", 300)]) == CategoryTotal("transport", 300)
    assert _top([_tx("other", 300), _tx("food", 300)]) == CategoryTotal("food", 300)


def test_income_and_fixed_expenses_are_ignored() -> None:
    txs = [
        _tx("other", 9_000_000, type_=TxType.INCOME),
        _tx("shopping", 5_000_000, recur_id="rent"),
        _tx("food", 10),
    ]

    assert _top(txs) == CategoryTotal("food", 10)


def test_window_is_the_28_days_before_today() -> None:
    inside = [_tx("food", 10, days_ago=28)]
    outside = [_tx("shopping", 999, days_ago=29), _tx("shopping", 999, days_ago=0)]

    assert _top(inside + outside) == CategoryTotal("food", 10)


def test_none_when_there_is_no_variable_spending() -> None:
    assert _top([]) is None
    assert _top([_tx("food", 100, recur_id="market")]) is None


def test_unknown_code_ranks_after_listed_ones_on_a_tie() -> None:
    assert _top([_tx("crypto", 50), _tx("other", 50)]) == CategoryTotal("other", 50)
    assert _top([_tx("crypto", 60), _tx("other", 50)]) == CategoryTotal("crypto", 60)
