"""The card lists what is due today exactly once; today is pinned to 2026-11-25 (Wednesday)."""

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import modules as tool_modules
from app.adapters.dynamodb.finance import DynamoFinanceReader
from app.application.registry import discover
from app.application.tools import JsonObject, ToolContext
from app.config import Settings
from app.domain.models import VN_TZ
from app.main import build_services, create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import FixedClock, ScriptedModel
from tests.seed_data import seed_today
from tests.session_client import SessionClient

TODAY = "2026-11-25"
YESTERDAY = "2026-11-24"


@dataclass
class Env:
    client: TestClient
    table: Any

    def recur(self, **attributes: Any) -> None:
        base = {
            "PK": "USER#minh",
            "SK": "RECUR#x",
            "recurId": "x",
            "name": "Khoản X",
            "amount": 50_000,
            "category": "other",
            "active": True,
        }
        self.table.put_item(Item=base | attributes)

    def once(self, due: str, **attributes: Any) -> None:
        self.recur(cycle="once", dueDate=due, **attributes)

    def remind(self, due: str, status: str) -> None:
        self.table.put_item(
            Item={
                "PK": "USER#minh",
                "SK": f"REMIND#{due}#x",
                "recurId": "x",
                "dueDate": due,
                "amount": 50_000,
                "status": status,
            }
        )

    def pay(self, occurred_at: str, recur_id: str = "x", kind: str = "expense") -> None:
        self.table.put_item(
            Item={
                "PK": "USER#minh",
                "SK": f"TX#{occurred_at}#tx-x",
                "txId": "tx-x",
                "occurredAt": occurred_at,
                "type": kind,
                "amount": 50_000,
                "category": "other",
                "recurId": recur_id,
            }
        )

    def card(self, user: str = "minh") -> Any:
        response = self.client.get(f"/users/{user}/reminders")
        assert response.status_code == 200
        return response.json()

    def dates(self, part: str) -> list[str]:
        return [p["dueDate"] for p in self.card()[part] if p["recurId"] == "x"]

    def tool(self, name: str, user: str = "minh") -> JsonObject:
        ctx = ToolContext(user, seed_today(), DynamoFinanceReader(self.table, user))
        return asyncio.run(discover(tool_modules, [name])[name].invoke(ctx, {})).content


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=["http://localhost:5173"])
        clock = FixedClock(datetime(2026, 11, 25, 9, 30, tzinfo=VN_TZ))
        services = build_services(settings, table, ScriptedModel([]), clock)
        yield Env(SessionClient(create_app(settings, services)), table)


@pytest.mark.parametrize(
    "schedule",
    [
        {"cycle": "once", "dueDate": TODAY},
        {"cycle": "monthly", "dueDay": 25},
        {"cycle": "weekly", "dueWeekday": 2},
        {"cycle": "monthly", "dueDay": 25, "startsOn": TODAY},
    ],
)
def test_due_today_is_listed_first_and_once(env: Env, schedule: dict[str, Any]) -> None:
    total = env.card()["upcomingTotal"]
    env.recur(**schedule)

    card = env.card()

    assert card["upcoming"][0] == {
        "recurId": "x",
        "name": "Khoản X",
        "dueDate": TODAY,
        "amount": 50_000,
    }
    assert env.dates("upcoming").count(TODAY) == 1 and env.dates("overdue") == []
    assert card["upcomingTotal"] == sum(p["amount"] for p in card["upcoming"]) > total


@pytest.mark.parametrize("status", ["pending", "snoozed"])
def test_a_reminder_record_for_today_does_not_duplicate_it(env: Env, status: str) -> None:
    env.recur(cycle="monthly", dueDay=25)
    env.remind(TODAY, status)

    assert env.dates("upcoming") == [TODAY] and env.dates("overdue") == []


def test_an_older_overdue_occurrence_stays_separate_from_today(env: Env) -> None:
    env.recur(cycle="monthly", dueDay=25)
    env.remind("2026-10-25", "pending")

    assert env.dates("overdue") == ["2026-10-25"] and env.dates("upcoming") == [TODAY]


def test_due_yesterday_is_overdue_only(env: Env) -> None:
    env.once(YESTERDAY)

    assert env.dates("overdue") == [YESTERDAY] and env.dates("upcoming") == []


@pytest.mark.parametrize(
    ("due", "shown"),
    [("2026-11-26", True), ("2026-12-02", True), ("2026-12-03", False)],  # +1, +7, +8
)
def test_window_ends_seven_days_after_today(env: Env, due: str, shown: bool) -> None:
    env.once(due)

    assert env.dates("upcoming") == ([due] if shown else []) and env.dates("overdue") == []


def test_paid_or_deleted_or_not_started_is_hidden(env: Env) -> None:
    env.once(TODAY, active=False)
    assert env.dates("upcoming") == []

    env.recur(cycle="monthly", dueDay=25, startsOn="2026-11-26")
    assert env.dates("upcoming") == []

    env.once(TODAY)
    env.remind(TODAY, "done")
    assert env.dates("upcoming") == [] and env.dates("overdue") == []


@pytest.mark.parametrize("moment", ["00:00:00", "23:59:59"])
def test_a_payment_made_today_hides_it(env: Env, moment: str) -> None:
    env.once(TODAY)
    env.pay(f"{TODAY}T{moment}+07:00")

    assert env.dates("upcoming") == []


@pytest.mark.parametrize(
    ("occurred_at", "recur_id", "kind"),
    [
        (f"{YESTERDAY}T23:59:59+07:00", "x", "expense"),
        (f"{TODAY}T08:00:00+07:00", "fuel", "expense"),
        (f"{TODAY}T08:00:00+07:00", "x", "income"),
    ],
)
def test_other_transactions_do_not_hide_it(
    env: Env, occurred_at: str, recur_id: str, kind: str
) -> None:
    env.once(TODAY)
    env.pay(occurred_at, recur_id, kind)

    assert env.dates("upcoming") == [TODAY]


def test_lan_insurance_due_and_paid_today_stays_hidden(env: Env) -> None:
    # Seed: dueDay 25 and a transaction on 25/11, so the reference answers do not change.
    assert [p["recurId"] for p in env.card("lan")["upcoming"]] == ["gym"]


def test_created_today_survives_a_reload_and_can_be_edited_and_deleted(env: Env) -> None:
    ids = [f"7f1c1f6e-3c58-4d0b-9a39-5a1b1c3d2e4{n}" for n in range(3)]
    url = "/users/minh/reminders"
    body = {"requestId": ids[0], "name": "Trả bạn", "amount": 50_000, "dueDate": TODAY}

    created = env.client.post(url, json=body).json()
    assert env.card()["upcoming"][0] == created

    item = f"{url}/{created['recurId']}"
    env.client.patch(item, json=body | {"requestId": ids[1], "amount": 60_000})
    assert env.card()["upcoming"][0] == created | {"amount": 60_000}

    env.client.request("DELETE", item, json={"requestId": ids[2]})
    assert created["recurId"] not in [p["recurId"] for p in env.card()["upcoming"]]


def test_payday_runway_and_the_tool_window_do_not_change(env: Env) -> None:
    before = env.tool("runway"), env.tool("recurring_expenses")["upcoming"]
    env.once(TODAY)

    assert (env.tool("runway"), env.tool("recurring_expenses")["upcoming"]) == before
    assert before[0]["daysToPayday"] == 10
    assert env.tool("runway", "lan")["daysToPayday"] == 15
    summary = env.client.get("/users/minh/summary").json()
    assert summary["daysToPayday"] == 10
