"""Tool output goes to the model: it must never carry record ids or user ids."""

import asyncio

import pytest

import app.modules
from app.application.registry import discover
from tests.fakes import seed_context

TOOLS = ["runway", "recurring_expenses", "can_afford", "split_bill", "savings_challenge"]
INPUTS: dict[str, dict[str, object]] = {
    "can_afford": {"price": 800_000},
    "split_bill": {"total": 1_200_000, "people": 4, "payer": "me"},
    "savings_challenge": {"action": "suggest"},
}


def _keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys(v)}
    return set()


@pytest.mark.parametrize("name", TOOLS)
@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_no_id_fields_reach_the_model(name: str, user_id: str) -> None:
    tool = discover(app.modules, [name])[name]

    raw = INPUTS.get(name, {})
    result = asyncio.run(tool.invoke(seed_context(user_id), raw))

    assert result.ok
    assert not {k for k in _keys(result.content) if k.lower().endswith("id")}
