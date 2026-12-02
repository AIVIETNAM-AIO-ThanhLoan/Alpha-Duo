"""split_bill end to end on moto (today 2026-11-25): chat proposes, the user creates.

The chat turn writes no reminder; the app's POST with kind=collect does, and that reminder
shows on the card without lowering any forecast.
"""

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import modules as tool_modules
from app.adapters.dynamodb.finance import DynamoFinanceReader
from app.application.llm import LlmReply, Text, ToolCall
from app.application.registry import discover
from app.application.tools import ToolContext
from app.config import Settings
from app.domain.models import VN_TZ
from app.main import build_services, create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import FixedClock, ScriptedModel
from tests.seed_data import seed_today
from tests.session_client import SessionClient

ORIGIN = "http://localhost:5173"
SPLIT = {"total": 1_200_000, "people": 4, "payer": "me", "label": "đi ăn"}
SUGGESTED = {
    "name": "Đòi tiền đi ăn",
    "amount": 900_000,
    "dueDate": "2026-11-26",
    "kind": "collect",
}


class MovingClock(FixedClock):
    def now(self) -> datetime:
        object.__setattr__(self, "moment", self.moment + timedelta(seconds=30))
        return self.moment


@dataclass
class Env:
    client: TestClient
    table: Any

    def post(self, url: str, body: dict[str, Any]) -> Any:
        return self.client.post(url, json=body, headers={"Origin": ORIGIN})

    def chat(self) -> Any:
        body = {"userId": "minh", "message": "đi ăn 4 đứa 1tr2, t trả hết"}
        return self.post("/chat", body | {"requestId": str(uuid4())})

    def tool(self, name: str) -> Any:
        ctx = ToolContext("minh", seed_today(), DynamoFinanceReader(self.table, "minh"))
        return asyncio.run(discover(tool_modules, [name])[name].invoke(ctx, {})).content

    def recur_count(self) -> int:
        items = self.table.scan(ConsistentRead=True)["Items"]
        return sum(1 for i in items if i["PK"] == "USER#minh" and i["SK"].startswith("RECUR#"))


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    model = ScriptedModel(
        [
            LlmReply((ToolCall("c1", "split_bill", SPLIT),), "tool_use", 900, 20),
            LlmReply((Text("Mỗi người 300.000đ nha."),), "end_turn", 1100, 40),
        ]
    )
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN], enabled_tools=["split_bill", "runway"])
        clock = MovingClock(datetime(2026, 11, 25, 0, 30, tzinfo=VN_TZ))
        services = build_services(settings, table, model, clock, new_id=lambda: "conv-new")
        yield Env(SessionClient(create_app(settings, services)), table)


def test_chat_proposes_the_reminder_and_saves_nothing(env: Env) -> None:
    before = env.recur_count()

    response = env.chat()

    assert response.status_code == 200
    assert response.json()["suggestedReminder"] == SUGGESTED
    assert env.recur_count() == before


def test_confirmed_collect_reminder_shows_on_the_card_but_not_in_forecasts(env: Env) -> None:
    runway = env.tool("runway")
    payments = env.tool("recurring_expenses")
    card = env.client.get("/users/minh/reminders").json()
    body = {k: SUGGESTED[k] for k in ("name", "amount", "dueDate", "kind")}

    created = env.post("/users/minh/reminders", body | {"requestId": str(uuid4())})

    assert created.status_code == 201
    assert created.json() == SUGGESTED | {"recurId": created.json()["recurId"]}
    after = env.client.get("/users/minh/reminders").json()
    assert created.json() in after["upcoming"]
    assert after["upcomingTotal"] == card["upcomingTotal"]
    assert env.tool("runway") == runway
    assert env.tool("recurring_expenses") == payments


def test_only_collect_reminders_store_a_kind(env: Env) -> None:
    for kind in ("pay", "collect"):
        body = {"name": kind, "amount": 1_000, "dueDate": "2026-11-28", "kind": kind}
        assert env.post("/users/minh/reminders", body | {"requestId": str(uuid4())}).is_success

    items = env.table.scan(ConsistentRead=True)["Items"]
    kinds = {i["name"]: i.get("kind") for i in items if i["PK"] == "USER#minh" and "name" in i}
    assert (kinds["pay"], kinds["collect"]) == (None, "collect")


def test_unknown_kind_is_refused(env: Env) -> None:
    body = {"name": "x", "amount": 1_000, "dueDate": "2026-11-28", "kind": "gift"}

    response = env.post("/users/minh/reminders", body | {"requestId": str(uuid4())})

    assert response.status_code == 400


def test_chat_proposes_a_challenge_card_and_saves_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    propose = {"action": "propose", "keyword": "trà sữa", "targetDays": 7}
    model = ScriptedModel(
        [
            LlmReply((ToolCall("c1", "savings_challenge", propose),), "tool_use", 900, 20),
            LlmReply((Text("Bấm Bắt đầu nha."),), "end_turn", 1100, 40),
        ]
    )
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN], enabled_tools=["savings_challenge"])
        clock = MovingClock(datetime(2026, 11, 25, 0, 30, tzinfo=VN_TZ))
        client = SessionClient(create_app(settings, build_services(settings, table, model, clock)))
        body = {"userId": "minh", "message": "thử 7n ko ts", "requestId": str(uuid4())}

        reply = client.post("/chat", json=body, headers={"Origin": ORIGIN}).json()

        card = reply["suggestedChallenge"]
        assert (card["title"], card["targetDays"]) == ("7 ngày không trà sữa", 7)
        assert card["savedIfComplete"] == card["dailyAmount"] * 7
        assert "suggestedReminder" not in reply
        assert client.get("/users/minh/challenge").json() == {"challenge": None}
