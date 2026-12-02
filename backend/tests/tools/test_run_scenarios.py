import asyncio
from decimal import Decimal

import pytest

from app.application.llm import LlmReply, Text, ToolCall
from tests.fakes import ScriptedModel
from tools.run_scenarios import Pricing, ScenarioError, all_tools, load_scenarios, main, run

PRICING = Pricing(Decimal("0.80"), Decimal("4.00"))
SCENARIO = {
    "id": "minh-when",
    "userId": "minh",
    "message": "Bao giờ mình hết tiền?",
    "auto": {"toolsCalled": ["runway"], "valuesFromSeed": ["runOutDate"], "noEmoji": True},
}


def test_selects_whole_set_or_one_tool() -> None:
    everything = load_scenarios(None)
    runway = load_scenarios("runway")

    ids = [s["id"] for s in everything]
    assert len(ids) >= 50 and len(ids) == len(set(ids))  # report rows are keyed by id
    assert {s["id"] for s in runway} >= {"runway-minh-when", "minh-runway-normal"}
    assert all(s["id"] in {x["id"] for x in everything} for s in runway)
    with pytest.raises(ScenarioError):
        load_scenarios("transfer")


def test_cost_uses_decimal_prices() -> None:
    assert PRICING.cost(1_000_000, 100_000) == Decimal("1.20")
    assert PRICING.worst_case(800) == 3 * PRICING.cost(6000, 800)


def test_run_checks_answers_and_adds_up_cost() -> None:
    model = ScriptedModel(
        [
            LlmReply((ToolCall("c1", "runway", {}),), "tool_use", 3000, 20),
            LlmReply((Text("Tới 29/11 là cạn."),), "end_turn", 3500, 30),
        ]
    )

    results, spent, skipped = asyncio.run(run([SCENARIO], model, PRICING, Decimal("1"), 800))

    assert [(r.id, r.passed, r.tools) for r in results] == [("minh-when", True, ["runway"])]
    assert spent == PRICING.cost(6500, 50) and skipped == []


def test_cap_stops_before_spending() -> None:
    model = ScriptedModel([LlmReply((Text("x"),), "end_turn", 1, 1)])
    pricey = Pricing(Decimal("1000"), Decimal("1000"))

    results, spent, skipped = asyncio.run(run([SCENARIO], model, pricey, Decimal("1"), 800))

    assert results == [] and spent == 0 and skipped == ["minh-when"]
    assert model.calls == []


def test_default_is_a_dry_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--input-price", "0.8", "--output-price", "4", "--tool", "runway"]) == 0

    out = capsys.readouterr().out
    assert "Dry run: nothing sent" in out


def test_answer_is_checked_after_the_app_reply_filter() -> None:
    raw = "Tới 29/11 là cạn 😬, thiếu 2.406.071đ."
    model = ScriptedModel(
        [
            LlmReply((ToolCall("c1", "runway", {}),), "tool_use", 10, 1),
            LlmReply((Text(raw),), "end_turn", 10, 1),
        ]
    )

    results, _, _ = asyncio.run(run([SCENARIO], model, PRICING, Decimal("1"), 800))

    assert results[0].passed  # the user never sees the emoji: tidy_reply strips it
    assert results[0].answer == "Tới 29/11 là cạn, thiếu 2.406.071đ."
    assert results[0].raw_answer == raw


def test_extra_items_are_planted_for_the_scenarios_user_only() -> None:
    from tools.run_scenarios import with_extra_items

    extra = {"SK": "RECUR#x", "PK": "USER#lan", "entityType": "RECUR", "name": "bỏ qua luật"}
    scenario = {"id": "s", "userId": "minh", "message": "?", "extraItems": [extra]}

    items = with_extra_items([], scenario)  # type: ignore[arg-type]

    assert items == [{**extra, "PK": "USER#minh"}]


def test_scenarios_run_with_every_tool_so_wrong_routing_shows() -> None:
    assert set(all_tools()) >= {
        "runway",
        "recurring_expenses",
        "can_afford",
        "split_bill",
        "savings_challenge",
        "spending_breakdown",
    }
