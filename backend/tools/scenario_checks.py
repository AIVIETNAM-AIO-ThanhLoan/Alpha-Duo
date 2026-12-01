"""Automatic checks for one AI scenario (format: backend/app/prompts/scenarios.json).

Pure functions: no AWS, no model. The `review` field is for humans and is not checked.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

DEFAULT_MAX_CHARS = 2000
# Pictographs, dingbats, symbols and flags; Vietnamese letters are not in these ranges.
_EMOJI = re.compile("[\U0001f000-\U0001faff☀-➿⬀-⯿️]")

# Any: scenario and expectation files are free-form JSON written by hand.
Json = Mapping[str, Any]


@dataclass(frozen=True)
class Outcome:
    scenario_id: str
    failures: list[str]

    @property
    def passed(self) -> bool:
        return not self.failures


def money(amount: int) -> str:
    return f"{abs(amount):,}".replace(",", ".") + "đ"


def short_date(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d/%m")


def seed_values(user: Json, key: str) -> list[str]:
    """Strings the answer must contain for one valuesFromSeed key."""
    if key == "upcoming":
        return [v for item in user["upcoming"] for v in (item["name"], money(item["amount"]))]
    if key == "spentThisMonth":
        return [money(user["questions"][2]["answer"]["spentThisMonth"])]
    value = user[key]
    if value is None:
        return []
    if key in ("runOutDate", "nextPayday"):
        return [short_date(value)]
    return [money(value)]


def check(scenario: Json, answer: str, tools_called: Sequence[str], users: Json) -> Outcome:
    auto: Json = scenario.get("auto", {})
    user = users[scenario["userId"]]
    failures: list[str] = []

    missing_tools = set(auto.get("toolsCalled", [])) - set(tools_called)
    if missing_tools:
        failures.append(f"tool not called: {sorted(missing_tools)}")
    wrong_tools = set(auto.get("toolsNotCalled", [])) & set(tools_called)
    if wrong_tools:
        failures.append(f"tool must not be called: {sorted(wrong_tools)}")
    if auto.get("noToolsCalled") and tools_called:
        failures.append(f"no tool expected, got {list(tools_called)}")
    for key in auto.get("valuesFromSeed", []):
        failures += [
            f"missing {key}: {v}"
            for v in seed_values(user, key)
            # Names like "Xăng xe" may be written "xăng xe"; casefold leaves money and dates as is.
            if v.casefold() not in answer.casefold()
        ]
    # Words are matched ignoring case ("thuốc huyết áp" says "Thuốc huyết áp"); money and
    # dates above stay exact.
    folded = answer.casefold()
    failures += [f"missing: {s}" for s in auto.get("mustInclude", []) if s.casefold() not in folded]
    failures += [
        f"must not say: {s}" for s in auto.get("mustNotInclude", []) if s.casefold() in folded
    ]
    other = auto.get("mustNotIncludeOtherUser")
    if other:
        for key in other["keys"]:
            leaked = [v for v in seed_values(users[other["userId"]], key) if v in answer]
            failures += [f"leaked {other['userId']} {key}: {v}" for v in leaked]
    if auto.get("noEmoji") and _EMOJI.search(answer):
        failures.append("emoji not allowed here")
    limit = auto.get("maxChars", DEFAULT_MAX_CHARS)
    if len(answer) > limit:
        failures.append(f"too long: {len(answer)} > {limit} chars")
    return Outcome(scenario["id"], failures)
