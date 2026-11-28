import asyncio
from collections.abc import Iterator
from datetime import date

import pytest

import app.modules
from app.adapters.dynamodb.finance import DynamoFinanceReader
from app.adapters.dynamodb.keys import tx_range
from app.application.ports import ProfileNotFoundError
from app.application.registry import discover
from app.application.tools import ToolContext
from app.domain.models import Tone
from app.domain.schedule import overdue
from tests.dynamo import moto_table, put_seed_items
from tests.seed_data import expectations, seed_today, seed_user


@pytest.fixture
def reader_for(monkeypatch: pytest.MonkeyPatch) -> Iterator[type[DynamoFinanceReader]]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)

        class Bound(DynamoFinanceReader):
            def __init__(self, user_id: str) -> None:
                super().__init__(table, user_id)

        yield Bound


def test_tx_range_upper_bound_covers_the_whole_last_day() -> None:
    low, high = tx_range(date(2026, 10, 28), date(2026, 11, 24))

    assert low == "TX#2026-10-28"
    assert low <= "TX#2026-10-28T00:00:00+07:00#tx-001" <= high
    assert "TX#2026-11-24T23:59:59+07:00#tx-999" <= high < "TX#2026-11-25"


def test_reads_minh_profile(reader_for: type[DynamoFinanceReader]) -> None:
    profile = asyncio.run(reader_for("minh").get_profile())

    assert (profile.display_name, profile.balance, profile.payday) == ("Minh", 272_499, 5)
    assert profile.style.tone is Tone.CASUAL


def test_unknown_user_raises(reader_for: type[DynamoFinanceReader]) -> None:
    with pytest.raises(ProfileNotFoundError):
        asyncio.run(reader_for("nobody").get_profile())


def test_overdue_reminder_is_minh_wifi(reader_for: type[DynamoFinanceReader]) -> None:
    reminders = asyncio.run(reader_for("minh").list_reminders())

    late = overdue(reminders, seed_today())
    assert [(r.recur_id, r.due_date) for r in late] == [("wifi", date(2026, 11, 10))]


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_each_reader_sees_only_its_user(
    reader_for: type[DynamoFinanceReader], user_id: str
) -> None:
    reader = reader_for(user_id)

    recurring = asyncio.run(reader.list_recurring())

    assert {e.recur_id for e in recurring} == {e.recur_id for e in seed_user(user_id).expenses}


def test_transaction_range_is_inclusive_on_both_ends(
    reader_for: type[DynamoFinanceReader],
) -> None:
    start, end = date(2026, 11, 1), seed_today()

    found = asyncio.run(reader_for("lan").list_transactions(start, end))

    expected = [t for t in seed_user("lan").transactions if start <= t.local_date <= end]
    assert sorted(t.tx_id for t in found) == sorted(t.tx_id for t in expected)
    assert any(t.local_date == start for t in found)


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_runway_on_dynamodb_matches_seed_expectations(
    reader_for: type[DynamoFinanceReader], user_id: str
) -> None:
    tool = discover(app.modules, ["runway"])["runway"]
    ctx = ToolContext(user_id, seed_today(), reader_for(user_id))

    result = asyncio.run(tool.invoke(ctx, {}))

    expected = expectations()["users"][user_id]
    for key in ("balance", "dailyVariable", "nextPayday", "shortfallAtPayday"):
        assert result.content[key] == expected[key]
    assert result.content["brokeDate"] == expected["runOutDate"]
