import asyncio
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta

import pytest
from botocore.exceptions import ClientError

from app.adapters.dynamodb.conversations import DynamoConversationStore
from app.application.ports import StoredMessage
from app.domain.models import VN_TZ
from tests.dynamo import moto_table, put_seed_items

NOW = datetime(2026, 11, 28, 9, 30, 0, 123000, tzinfo=VN_TZ)
StoreFor = Callable[[str], DynamoConversationStore]


@pytest.fixture
def store_for(monkeypatch: pytest.MonkeyPatch) -> Iterator[StoreFor]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        yield lambda user_id: DynamoConversationStore(table, user_id)


def test_seed_conversation_exists_only_for_its_ids(store_for: StoreFor) -> None:
    store = store_for("minh")

    assert asyncio.run(store.exists("conv-001"))
    assert not asyncio.run(store.exists("conv-nope"))


def test_recent_returns_the_last_messages_oldest_first(store_for: StoreFor) -> None:
    messages = asyncio.run(store_for("minh").recent("conv-001", 3))

    assert len(messages) == 3
    assert messages == sorted(messages, key=lambda m: m.created_at)
    assert messages[0].content and messages[0].role in ("user", "assistant")


def test_users_never_see_each_others_messages(store_for: StoreFor) -> None:
    minh = asyncio.run(store_for("minh").recent("conv-001", 50))
    lan = asyncio.run(store_for("lan").recent("conv-001", 50))

    assert minh and lan
    assert {m.content for m in minh}.isdisjoint({m.content for m in lan})


def test_new_conversation_keeps_question_before_answer(store_for: StoreFor) -> None:
    store = store_for("lan")
    question = StoredMessage("user", "Còn đủ tiền tới lương không?", NOW)
    answer = StoredMessage("assistant", "Đủ nhé.", NOW + timedelta(milliseconds=1))

    asyncio.run(store.create("conv-new", "Còn đủ tiền", NOW))
    asyncio.run(store.append("conv-new", question))
    asyncio.run(store.append("conv-new", answer))

    assert asyncio.run(store.exists("conv-new"))
    assert asyncio.run(store.recent("conv-new", 20)) == [question, answer]


def test_nothing_is_ever_overwritten(store_for: StoreFor) -> None:
    store = store_for("lan")
    asyncio.run(store.create("conv-x", "t", NOW))
    asyncio.run(store.append("conv-x", StoredMessage("user", "a", NOW)))

    with pytest.raises(ClientError, match="ConditionalCheckFailed"):
        asyncio.run(store.append("conv-x", StoredMessage("user", "b", NOW)))
    with pytest.raises(ClientError, match="ConditionalCheckFailed"):
        asyncio.run(store.create("conv-x", "again", NOW))
