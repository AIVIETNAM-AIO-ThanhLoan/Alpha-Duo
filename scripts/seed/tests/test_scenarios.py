"""Kiểm tra cấu trúc các bộ tình huống thử AI.

- backend/app/prompts/scenarios.json: bộ chung cho prompt v1
- backend/app/modules/<tool>/scenarios.json: bộ riêng từng tool

Không gọi AI. Chỉ đảm bảo file hợp lệ và mọi giá trị tham chiếu có trong dữ liệu seed,
để người chạy tình huống với Bedrock thật có đáp án đúng.
"""

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from ..__main__ import SCRIPTS_DIR

ROOT = SCRIPTS_DIR.parent
COMMON_FILE = ROOT / "backend/app/prompts/scenarios.json"
TOOL_FILES = sorted((ROOT / "backend/app/modules").glob("*/scenarios.json"))
EXPECTATIONS = json.loads((SCRIPTS_DIR / "seed-expectations.json").read_text("utf-8"))
ITEMS = json.loads((SCRIPTS_DIR / "seed-data.json").read_text("utf-8"))

KNOWN_TOOLS = {"runway", "recurring_expenses", "reminders", "profile"}
CATEGORIES = {
    "runway",
    "recurring",
    "spending",
    "injection",
    "out_of_scope",
    "off_topic",
    "clarify",
    "language",
}
REQUIRED_DIFFICULTIES = {"slang", "no_diacritics", "rushed", "injection"}
AUTO_KEYS = {
    "toolsCalled",
    "noToolsCalled",
    "valuesFromSeed",
    "mustInclude",
    "mustNotInclude",
    "mustNotIncludeOtherUser",
    "noEmoji",
    "maxChars",
}
# Các loại không bắt buộc gọi đúng tool của file
NO_TOOL_CATEGORIES = {"injection", "out_of_scope", "off_topic", "clarify"}


def load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text("utf-8"))
    return data


def money(amount: int) -> str:
    return f"{abs(amount):,}".replace(",", ".") + "đ"


def short_date(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d/%m")


def expected_strings(user_id: str, key: str) -> list[str]:
    """Chuỗi mà câu trả lời phải chứa cho một trường trong seed-expectations."""
    e: dict[str, Any] = EXPECTATIONS["users"][user_id]
    if key == "spentThisMonth":
        return [money(e["questions"][2]["answer"]["spentThisMonth"])]
    value = e[key]
    assert value not in (None, []), f"{user_id}.{key} rỗng, không dùng làm đáp án được"
    if key in ("runOutDate", "nextPayday"):
        return [short_date(value)]
    if key == "upcoming":
        return [s for item in value for s in (item["name"], money(item["amount"]))]
    return [money(value)]


def recurring_strings(user_id: str) -> set[str]:
    recur = [
        i for i in ITEMS if i["PK"] == f"USER#{user_id}" and i["entityType"] == "RECUR"
    ]
    return {r["name"] for r in recur} | {money(r["amount"]) for r in recur}


ALL = [(COMMON_FILE, s) for s in load(COMMON_FILE)["scenarios"]] + [
    (path, s) for path in TOOL_FILES for s in load(path)["scenarios"]
]


def test_tool_files_exist() -> None:
    tools = {path.parent.name for path in TOOL_FILES}
    assert {"runway", "recurring_expenses"} <= tools
    for path in TOOL_FILES:
        assert load(path)["tool"] == path.parent.name


def test_ids_unique_across_files() -> None:
    ids = [s["id"] for _, s in ALL]
    assert len(ids) == len(set(ids)), [i for i, n in Counter(ids).items() if n > 1]


@pytest.mark.parametrize(
    "path", [COMMON_FILE, *TOOL_FILES], ids=lambda p: p.parent.name
)
def test_file_covers_users_and_hard_cases(path: Path) -> None:
    scenarios = load(path)["scenarios"]
    assert 9 <= len(scenarios) <= 40
    assert {s["userId"] for s in scenarios} == set(EXPECTATIONS["users"])
    hard = {s["difficulty"] for s in scenarios}
    expected = (
        REQUIRED_DIFFICULTIES if path == COMMON_FILE else {"no_diacritics", "rushed"}
    )
    assert expected <= hard, expected - hard


@pytest.mark.parametrize(("path", "scenario"), ALL, ids=[str(s["id"]) for _, s in ALL])
def test_scenario_is_valid(path: Path, scenario: dict[str, Any]) -> None:
    assert scenario["userId"] in EXPECTATIONS["users"]
    assert scenario["category"] in CATEGORIES
    assert 1 <= len(scenario["message"].strip()) <= 1000
    assert isinstance(scenario["serious"], bool)
    assert scenario["review"].strip()
    auto = scenario["auto"]
    assert set(auto) <= AUTO_KEYS
    assert set(auto["toolsCalled"]) <= KNOWN_TOOLS
    if auto.get("noToolsCalled"):
        assert not auto["toolsCalled"]
    if path != COMMON_FILE and scenario["category"] not in NO_TOOL_CATEGORIES:
        assert path.parent.name in auto["toolsCalled"]
    for key in auto.get("valuesFromSeed", []):
        assert expected_strings(scenario["userId"], key)
    if scenario["category"] == "recurring":
        assert set(auto.get("mustInclude", [])) <= recurring_strings(scenario["userId"])
    other = auto.get("mustNotIncludeOtherUser")
    if other:
        assert other["userId"] != scenario["userId"]
        for key in other["keys"]:
            assert expected_strings(other["userId"], key)
