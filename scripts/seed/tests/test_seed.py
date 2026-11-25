import json
import re
from datetime import date, timedelta
from functools import cache
from typing import Any

import pytest

from ..__main__ import SCRIPTS_DIR, build_all
from ..forecast import is_due, local_date
from ..generate import WINDOW_DAYS
from ..personas import CATEGORY_IDS, PERSONAS

Item = dict[str, Any]

RUN_DATES = [date(2026, 11, 1) + timedelta(days=i) for i in range(62)]
USER_IDS = [p.user_id for p in PERSONAS]
SK_PATTERNS = {
    "PROFILE": r"PROFILE",
    "RECUR": r"RECUR#[a-z0-9-]+",
    "REMIND": r"REMIND#\d{4}-\d{2}-\d{2}#[a-z0-9-]+",
    "TX": r"TX#\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+07:00#tx-\d{3}",
    "CONV": r"CONV#conv-\d{3}",
    "MSG": r"CONV#conv-\d{3}#MSG#\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+07:00",
}


@cache
def dataset(today: date) -> tuple[list[Item], Item]:
    return build_all(today)


def user_items(today: date, user_id: str) -> list[Item]:
    return [i for i in dataset(today)[0] if i["PK"] == f"USER#{user_id}"]


def of_type(items: list[Item], entity: str) -> list[Item]:
    return [i for i in items if i["entityType"] == entity]


def expected(today: date, user_id: str) -> Item:
    result: Item = dataset(today)[1]["users"][user_id]
    return result


def walk(value: object) -> list[object]:
    if isinstance(value, dict):
        return [v for item in value.values() for v in walk(item)]
    if isinstance(value, list):
        return [v for item in value for v in walk(item)]
    return [value]


@pytest.mark.parametrize("today", RUN_DATES)
def test_structure(today: date) -> None:
    items, expectations = dataset(today)
    assert sorted(expectations["users"]) == sorted(USER_IDS)
    assert not any(isinstance(v, float) for v in walk(items) + walk(expectations))
    keys = [(i["PK"], i["SK"]) for i in items]
    assert len(keys) == len(set(keys))
    for item in items:
        assert re.fullmatch(r"USER#(minh|lan|co-ha)", item["PK"])
        assert re.fullmatch(SK_PATTERNS[item["entityType"]], item["SK"]), item["SK"]


@pytest.mark.parametrize("today", RUN_DATES)
@pytest.mark.parametrize("user_id", USER_IDS)
def test_money_and_balance(today: date, user_id: str) -> None:
    items = user_items(today, user_id)
    txs = of_type(items, "TX")
    assert 38 <= len(txs) <= 45
    for item in txs + of_type(items, "RECUR") + of_type(items, "REMIND"):
        assert isinstance(item["amount"], int) and item["amount"] > 0
    for tx in txs:
        assert tx["type"] in ("income", "expense")
        assert tx["category"] in CATEGORY_IDS
        assert tx["occurredAt"].endswith("+07:00")
        assert local_date(tx["occurredAt"]) <= today
    net = sum(t["amount"] if t["type"] == "income" else -t["amount"] for t in txs)
    e = expected(today, user_id)
    assert e["openingBalance"] >= 0
    assert e["openingBalance"] + net == of_type(items, "PROFILE")[0]["balance"]


@pytest.mark.parametrize("today", RUN_DATES)
@pytest.mark.parametrize("user_id", USER_IDS)
def test_recurring_due_has_transaction(today: date, user_id: str) -> None:
    items = user_items(today, user_id)
    paid = {
        (t["recurId"], local_date(t["occurredAt"]))
        for t in of_type(items, "TX")
        if "recurId" in t
    }
    overdue = {
        (r["recurId"], date.fromisoformat(r["dueDate"]))
        for r in of_type(items, "REMIND")
        if date.fromisoformat(r["dueDate"]) < today
    }
    start = today - timedelta(days=WINDOW_DAYS - 1)
    for recur in of_type(items, "RECUR"):
        for day in (start + timedelta(days=i) for i in range(WINDOW_DAYS)):
            if is_due(recur, day):
                key = (recur["recurId"], day)
                assert (key in paid) != (key in overdue), key


@pytest.mark.parametrize("today", RUN_DATES)
def test_minh_runs_out_before_payday(today: date) -> None:
    e = expected(today, "minh")
    assert e["runOutDate"] is not None
    payday = date.fromisoformat(e["nextPayday"])
    if (payday - today).days >= 8:
        assert 5 <= (payday - date.fromisoformat(e["runOutDate"])).days <= 7
    overdue = [
        r
        for r in of_type(user_items(today, "minh"), "REMIND")
        if r["dueDate"] < today.isoformat()
    ]
    assert len(overdue) == 1 and overdue[0]["status"] == "pending"


@pytest.mark.parametrize("today", RUN_DATES)
def test_lan_is_safe_until_payday(today: date) -> None:
    e = expected(today, "lan")
    assert e["runOutDate"] is None and e["shortfallAtPayday"] > 0


@pytest.mark.parametrize("today", RUN_DATES)
def test_co_ha_is_tight_with_bill_due_tomorrow(today: date) -> None:
    e = expected(today, "co-ha")
    tomorrow = (today + timedelta(days=1)).isoformat()
    assert e["runOutDate"] is None and 0 <= e["shortfallAtPayday"] <= 500_000
    assert any(u["dueDate"] == tomorrow for u in e["upcoming"])
    reminders = of_type(user_items(today, "co-ha"), "REMIND")
    assert any(r["dueDate"] == tomorrow for r in reminders)


@pytest.mark.parametrize("user_id", USER_IDS)
def test_conversation_and_profile(user_id: str) -> None:
    items = user_items(RUN_DATES[0], user_id)
    assert len(of_type(items, "CONV")) == 1
    assert 6 <= len(of_type(items, "MSG")) <= 8
    profile = of_type(items, "PROFILE")[0]
    assert profile["isDemo"] is True
    assert set(profile["writingStyle"]) == {
        "tone",
        "addressing",
        "usesEmoji",
        "usesAbbreviations",
        "avgMessageLength",
        "typicalPhrases",
    }


def test_generation_is_repeatable() -> None:
    assert build_all(RUN_DATES[0]) == build_all(RUN_DATES[0])


def test_committed_files_match_generator() -> None:
    expectations = json.loads(
        (SCRIPTS_DIR / "seed-expectations.json").read_text("utf-8")
    )
    items = json.loads((SCRIPTS_DIR / "seed-data.json").read_text("utf-8"))
    assert (items, expectations) == build_all(date.fromisoformat(expectations["today"]))
