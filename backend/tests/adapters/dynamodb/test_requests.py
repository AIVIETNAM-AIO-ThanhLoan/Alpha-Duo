import asyncio
from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest

from app.adapters.dynamodb.requests import DynamoRequestLedger
from app.application.ports import LedgerEntry
from app.domain.models import VN_TZ
from tests.dynamo import moto_table

NOW = datetime(2026, 11, 28, 9, 30, tzinfo=VN_TZ)
LATER = NOW + timedelta(minutes=10)


@pytest.fixture
def ledger(monkeypatch: pytest.MonkeyPatch) -> Iterator[DynamoRequestLedger]:
    with moto_table(monkeypatch) as table:
        yield DynamoRequestLedger(table, "minh")


def test_claim_then_finish_then_replay(ledger: DynamoRequestLedger) -> None:
    assert asyncio.run(ledger.begin("r1", NOW, LATER)) is None
    assert asyncio.run(ledger.begin("r1", NOW, LATER)) == LedgerEntry("pending")

    asyncio.run(ledger.finish("r1", "Đủ nhé.", "conv-1"))

    assert asyncio.run(ledger.begin("r1", NOW, LATER)) == LedgerEntry("done", "Đủ nhé.", "conv-1")


def test_failed_request_can_be_claimed_again(ledger: DynamoRequestLedger) -> None:
    asyncio.run(ledger.begin("r1", NOW, LATER))
    asyncio.run(ledger.fail("r1"))

    assert asyncio.run(ledger.begin("r1", NOW, LATER)) is None


def test_expired_record_counts_as_gone_even_before_ttl_deletes_it(
    ledger: DynamoRequestLedger,
) -> None:
    asyncio.run(ledger.begin("r1", NOW, LATER))
    asyncio.run(ledger.finish("r1", "old", "conv-1"))

    eleven_minutes_later = NOW + timedelta(minutes=11)
    expires = eleven_minutes_later + timedelta(minutes=10)
    assert asyncio.run(ledger.begin("r1", eleven_minutes_later, expires)) is None
