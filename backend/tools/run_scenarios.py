"""Run AI scenarios against the real model (DeepSeek or Bedrock). Every call costs money,
so this is a dry run unless --spend is given:

    cd backend
    python -m tools.run_scenarios --input-price 0.80 --output-price 4.00
    python -m tools.run_scenarios --input-price 0.80 --output-price 4.00 --tool runway --spend

    python -m tools.run_scenarios --provider deepseek --input-price 0.28 --output-price 0.42 --spend

--provider defaults to deepseek. DeepSeek is called alone, without the Bedrock
fallback, so the report measures that model only; it needs DEEPSEEK_API_KEY in backend/.env.
Prices are USD per 1M tokens of the model being tested (DEEPSEEK_MODEL_ID or
BEDROCK_MODEL_ID). The run stops before a scenario whose worst case could take the total
past --cap (default $1). Data comes from scripts/seed-data.json in memory; "today" is the
date of scripts/seed-expectations.json.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import pkgutil
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from app import modules as tool_modules
from app.adapters.dynamodb.items import (
    profile_from_item,
    recurring_from_item,
    reminder_from_item,
    transaction_from_item,
)
from app.adapters.model_factory import bedrock_model, deepseek_model
from app.adapters.prompts import read_system_prompt
from app.application.llm import LanguageModel, LanguageModelError
from app.application.orchestrator import MAX_TOOL_ROUNDS, Orchestrator
from app.application.ports import ChallengeRecord
from app.application.prompt import render_system_prompt
from app.application.registry import discover
from app.application.reply_filter import tidy_reply
from app.application.tools import ToolContext
from app.config import BedrockSettings, DeepSeekSettings
from app.domain.models import Profile, RecurringExpense, Reminder, Transaction
from tools.scenario_checks import check

BACKEND = Path(__file__).resolve().parents[1]
SCRIPTS = BACKEND.parent / "scripts"
COMMON_FILE = BACKEND / "app" / "prompts" / "scenarios.json"
REPORT_DIR = BACKEND / ".scenario-runs"
GUESS_INPUT_TOKENS_PER_CALL = 6000
# Any: scenario files are free-form JSON written by hand.
Scenario = dict[str, Any]


class ScenarioError(Exception):
    """Bad command line or scenario selection; nothing was sent to the model."""


def _read(path: Path) -> list[Scenario]:
    scenarios: list[Scenario] = json.loads(path.read_text(encoding="utf-8"))["scenarios"]
    return scenarios


def load_scenarios(tool: str | None) -> list[Scenario]:
    """Whole set, or one tool's file plus the common scenarios that must call that tool."""
    common = _read(COMMON_FILE)
    if tool is None:
        modules = sorted((BACKEND / "app" / "modules").glob("*/scenarios.json"))
        return common + [s for f in modules for s in _read(f)]
    path = BACKEND / "app" / "modules" / tool / "scenarios.json"
    if not path.exists():
        raise ScenarioError(f"no scenarios for tool {tool!r}")
    return _read(path) + [s for s in common if tool in s["auto"].get("toolsCalled", [])]


def all_tools() -> list[str]:
    """Every tool package under app/modules: scenarios test routing between all of them."""
    return sorted(m.name for m in pkgutil.iter_modules(tool_modules.__path__) if m.ispkg)


@dataclass(frozen=True)
class Pricing:
    input_per_million: Decimal
    output_per_million: Decimal

    def cost(self, input_tokens: int, output_tokens: int) -> Decimal:
        total = input_tokens * self.input_per_million + output_tokens * self.output_per_million
        return total / Decimal(1_000_000)

    def worst_case(self, max_tokens: int) -> Decimal:
        return MAX_TOOL_ROUNDS * self.cost(GUESS_INPUT_TOKENS_PER_CALL, max_tokens)


class SeedFinance:
    """FinanceReader over one user's records in scripts/seed-data.json."""

    def __init__(self, items: Sequence[dict[str, Any]], user_id: str) -> None:
        mine = [i for i in items if i["PK"] == f"USER#{user_id}"]
        self._profile = profile_from_item(user_id, next(i for i in mine if i["SK"] == "PROFILE"))
        self._recurring = [recurring_from_item(i) for i in mine if i["entityType"] == "RECUR"]
        self._reminders = [reminder_from_item(i) for i in mine if i["entityType"] == "REMIND"]
        self._txs = [transaction_from_item(i) for i in mine if i["entityType"] == "TX"]

    async def get_profile(self) -> Profile:
        return self._profile

    async def list_recurring(self) -> list[RecurringExpense]:
        return list(self._recurring)

    async def list_reminders(self) -> list[Reminder]:
        return list(self._reminders)

    async def latest_challenge(self) -> ChallengeRecord | None:
        return None  # nobody in the seed data has a savings challenge

    async def list_transactions(self, start: date, end: date) -> list[Transaction]:
        return [t for t in self._txs if start <= t.local_date <= end]


def with_extra_items(items: Sequence[dict[str, Any]], s: Scenario) -> list[dict[str, Any]]:
    """Seed records plus the scenario's own (`extraItems`), always for the scenario's user.

    Lets a scenario plant data a user could type, e.g. a reminder whose name is an attack.
    """
    pk = f"USER#{s['userId']}"
    return [*items, *({**extra, "PK": pk} for extra in s.get("extraItems", []))]


@dataclass
class Result:
    id: str
    passed: bool
    failures: list[str]
    answer: str
    raw_answer: str
    tools: list[str]
    cost_usd: str


async def run(
    scenarios: Sequence[Scenario],
    model: LanguageModel,
    pricing: Pricing,
    cap: Decimal,
    max_tokens: int,
) -> tuple[list[Result], Decimal, list[str]]:
    items = json.loads((SCRIPTS / "seed-data.json").read_text(encoding="utf-8"))
    expected = json.loads((SCRIPTS / "seed-expectations.json").read_text(encoding="utf-8"))
    today = date.fromisoformat(expected["today"])
    orchestrator = Orchestrator(
        model,
        discover(tool_modules, all_tools()),
    )
    template = read_system_prompt("v1")
    results: list[Result] = []
    spent = Decimal(0)
    for i, s in enumerate(scenarios):
        if spent + pricing.worst_case(max_tokens) > cap:
            return results, spent, [x["id"] for x in scenarios[i:]]
        finance = SeedFinance(with_extra_items(items, s), s["userId"])
        system = render_system_prompt(
            template, await finance.get_profile(), s.get("serious", False)
        )
        try:
            answer = await orchestrator.answer(
                ToolContext(s["userId"], today, finance), system.blocks, [], s["message"]
            )
        except LanguageModelError as exc:
            results.append(Result(s["id"], False, [f"model error: {exc}"], "", "", [], "unknown"))
            continue
        cost = pricing.cost(answer.input_tokens, answer.output_tokens)
        spent += cost
        # Checked as the user sees it: the app always runs the reply filter (ChatService).
        shown = tidy_reply(answer.text, s.get("serious", False), s["message"])
        outcome = check(s, shown, answer.tools_called, expected["users"])
        results.append(
            Result(
                s["id"],
                outcome.passed,
                outcome.failures,
                shown,
                answer.text,
                list(answer.tools_called),
                str(cost),
            )
        )
    return results, spent, []


def _model_choice(provider: str) -> tuple[str, int, Callable[[], LanguageModel]]:
    """Model id and max tokens for the cost estimate, and how to build the model."""
    if provider == "deepseek":
        deepseek = DeepSeekSettings()

        def build_deepseek() -> LanguageModel:
            if not deepseek.api_key.get_secret_value():
                raise SystemExit(
                    "DEEPSEEK_API_KEY is empty: put it in backend/.env, never commit it"
                )
            return deepseek_model(deepseek)

        return deepseek.model_id, deepseek.max_tokens, build_deepseek
    bedrock = BedrockSettings()
    return bedrock.model_id, bedrock.max_tokens, lambda: bedrock_model(bedrock)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--tool", help="run one tool's scenarios; omit for the whole set")
    parser.add_argument(
        "--input-price", type=Decimal, required=True, help="USD per 1M input tokens"
    )
    parser.add_argument(
        "--output-price", type=Decimal, required=True, help="USD per 1M output tokens"
    )
    parser.add_argument(
        "--cap", type=Decimal, default=Decimal("1"), help="USD ceiling for this run"
    )
    parser.add_argument(
        "--provider",
        choices=["deepseek", "bedrock"],
        default="deepseek",
        help="model to test (default deepseek)",
    )
    parser.add_argument("--spend", action="store_true", help="really call the model")
    args = parser.parse_args(argv)

    scenarios = load_scenarios(args.tool)
    pricing = Pricing(args.input_price, args.output_price)
    model_id, max_tokens, build = _model_choice(args.provider)
    worst = pricing.worst_case(max_tokens) * len(scenarios)
    print(
        f"{len(scenarios)} scenarios on {args.provider} {model_id}, "
        f"worst case ${worst:.4f}, cap ${args.cap}"
    )
    if not args.spend:
        print("Dry run: nothing sent. Add --spend to call the model.")
        return 0

    model = build()
    results, spent, skipped = asyncio.run(run(scenarios, model, pricing, args.cap, max_tokens))
    REPORT_DIR.mkdir(exist_ok=True)
    report = REPORT_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    payload = {"spentUsd": str(spent), "skipped": skipped, "results": [asdict(r) for r in results]}
    report.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(r.passed for r in results)
    print(f"{passed}/{len(results)} passed, spent ${spent:.4f}, skipped {len(skipped)} -> {report}")
    return 0 if passed == len(results) and not skipped else 1


if __name__ == "__main__":
    raise SystemExit(main())
