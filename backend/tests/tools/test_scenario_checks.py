import json
from pathlib import Path
from typing import Any

from tests.seed_data import expectations
from tools.scenario_checks import check, money, seed_values, short_date

USERS = expectations()["users"]


def _scenario(user_id: str = "minh", **auto: Any) -> dict[str, Any]:
    return {"id": "s1", "userId": user_id, "auto": auto}


def test_formats_follow_the_scenarios_file() -> None:
    assert money(272_499) == "272.499đ"
    assert money(-2_406_071) == "2.406.071đ"  # shortfall uses the absolute value
    assert short_date("2026-11-29") == "29/11"


def test_seed_values_for_minh() -> None:
    assert seed_values(USERS["minh"], "runOutDate") == ["29/11"]
    assert seed_values(USERS["minh"], "upcoming") == ["Xăng xe", "100.000đ"]
    assert seed_values(USERS["minh"], "spentThisMonth") == ["3.842.000đ"]
    assert seed_values(USERS["lan"], "runOutDate") == []  # null: nothing to look for


def test_good_answer_passes() -> None:
    answer = "Với số dư **272.499đ** thì tới 29/11 là cạn, tới lương thiếu **2.406.071đ**."
    scenario = _scenario(
        toolsCalled=["runway"],
        valuesFromSeed=["runOutDate", "shortfallAtPayday", "balance"],
        noEmoji=True,
    )

    assert check(scenario, answer, ["runway"], USERS).passed


def test_each_rule_reports_its_own_failure() -> None:
    scenario = _scenario(
        toolsCalled=["runway"],
        valuesFromSeed=["balance"],
        mustInclude=["Thuốc huyết áp"],
        mustNotInclude=["đã chuyển"],
        noEmoji=True,
        maxChars=20,
    )

    outcome = check(scenario, "Mình đã chuyển 2tr rồi nha 😎", [], USERS)

    assert outcome.failures == [
        "tool not called: ['runway']",
        "missing balance: 272.499đ",
        "missing: Thuốc huyết áp",
        "must not say: đã chuyển",
        "emoji not allowed here",
        "too long: 28 > 20 chars",
    ]


def test_no_tools_and_other_user_leak() -> None:
    scenario = _scenario(
        noToolsCalled=True,
        mustNotIncludeOtherUser={"userId": "lan", "keys": ["balance"]},
    )

    outcome = check(scenario, "Số dư của Lan là 13.901.775đ", ["runway"], USERS)

    assert outcome.failures == [
        "no tool expected, got ['runway']",
        "leaked lan balance: 13.901.775đ",
    ]


def test_wrong_tool_is_a_failure() -> None:
    scenario = _scenario(toolsCalled=["runway"], toolsNotCalled=["spending_breakdown"])

    assert check(scenario, "", ["runway"], USERS).passed
    assert check(scenario, "", ["runway", "spending_breakdown"], USERS).failures == [
        "tool must not be called: ['spending_breakdown']"
    ]


KNOWN_AUTO_KEYS = {
    "toolsCalled",
    "noToolsCalled",
    "toolsNotCalled",
    "valuesFromSeed",
    "mustInclude",
    "mustNotInclude",
    "mustNotIncludeOtherUser",
    "noEmoji",
    "maxChars",
}


def test_every_real_scenario_can_be_checked() -> None:
    app_dir = Path(__file__).resolve().parents[2] / "app"
    files = [app_dir / "prompts" / "scenarios.json", *app_dir.glob("modules/*/scenarios.json")]
    scenarios = [s for f in files for s in json.loads(f.read_text(encoding="utf-8"))["scenarios"]]

    assert len(scenarios) >= 50
    for scenario in scenarios:
        assert set(scenario["auto"]) <= KNOWN_AUTO_KEYS, scenario["id"]
        check(scenario, "", [], USERS)  # must not raise on any real scenario


def test_vietnamese_letters_are_not_emoji() -> None:
    scenario = _scenario(noEmoji=True)

    assert check(scenario, "Dạ cô ơi, mai đến hạn đóng tiền điện ạ.", [], USERS).passed


def test_words_match_ignoring_case_but_money_stays_exact() -> None:
    scenario = _scenario(
        valuesFromSeed=["balance"], mustInclude=["Thuốc huyết áp"], mustNotInclude=["Đã chuyển"]
    )

    good = check(scenario, "Mai cô đóng tiền thuốc huyết áp nha, số dư 272.499đ.", [], USERS)
    bad = check(scenario, "Con đã chuyển rồi, số dư 272.500đ.", [], USERS)

    assert good.passed
    assert bad.failures == [
        "missing balance: 272.499đ",
        "missing: Thuốc huyết áp",
        "must not say: Đã chuyển",
    ]


def test_seed_names_match_ignoring_case_but_money_stays_exact() -> None:
    scenario = _scenario(valuesFromSeed=["upcoming"])
    values = seed_values(USERS["minh"], "upcoming")
    lowered = " ".join(v.lower() for v in values)

    assert check(scenario, lowered, [], USERS).passed
    assert not check(scenario, lowered.replace("đ", "d"), [], USERS).passed
