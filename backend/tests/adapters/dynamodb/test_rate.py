import asyncio
from datetime import datetime

import pytest

from app.adapters.dynamodb.rate import DynamoRateCounter
from app.domain.models import VN_TZ
from tests.dynamo import moto_table

EXPIRES = datetime(2026, 11, 28, 9, 32, tzinfo=VN_TZ)


def test_counter_stops_at_the_limit_and_windows_are_separate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with moto_table(monkeypatch) as table:
        counter = DynamoRateCounter(table, "minh")

        hits = [asyncio.run(counter.hit("MIN#2026-11-28T09:30", 3, EXPIRES)) for _ in range(4)]

        assert hits == [True, True, True, False]
        assert asyncio.run(counter.hit("MIN#2026-11-28T09:31", 3, EXPIRES))
        item = table.get_item(Key={"PK": "USER#minh", "SK": "RATE#MIN#2026-11-28T09:30"})["Item"]
        assert item["hits"] == 3 and item["expiresAt"] == int(EXPIRES.timestamp())
