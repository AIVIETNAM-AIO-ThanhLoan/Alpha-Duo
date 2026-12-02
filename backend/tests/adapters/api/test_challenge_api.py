"""Savings challenge API end to end on moto. Day 0 is the seed day, 2026-11-25."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.domain.models import VN_TZ
from app.main import build_services, create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import ScriptedModel
from tests.session_client import SessionClient

ORIGIN = "http://localhost:5173"
URL = "/users/minh/challenge"
START = date(2026, 11, 25)
TEA = {"keyword": "trà sữa", "targetDays": 7, "dailyAmount": 45_000}


@dataclass
class DayClock:
    """Moves through whole days; each call is 30 s later so rate limits stay out of the way."""

    day: date = START
    tick: int = 0

    def now(self) -> datetime:
        self.tick += 1
        return datetime.combine(self.day, datetime.min.time(), VN_TZ) + timedelta(
            hours=8, seconds=30 * self.tick
        )

    def today(self) -> date:
        return self.day


@dataclass
class Env:
    client: TestClient
    clock: DayClock
    table: Any

    def post(self, url: str, request_id: str | None = None, **body: Any) -> Any:
        body = {"requestId": request_id or str(uuid4()), **body}
        return self.client.post(url, json=body, headers={"Origin": ORIGIN})

    def start(self, **overrides: Any) -> Any:
        return self.post(URL, **(TEA | overrides))

    def checkin(self, result: str = "kept", **extra: Any) -> Any:
        return self.post(f"{URL}/checkin", result=result, **extra)

    def current(self) -> Any:
        return self.client.get(URL).json()["challenge"]

    def go_to(self, n: int) -> None:
        self.clock.day = START + timedelta(days=n)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN])
        clock = DayClock()
        services = build_services(settings, table, ScriptedModel([]), clock)
        yield Env(SessionClient(create_app(settings, services)), clock, table)


def _code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def test_no_challenge_yet(env: Env) -> None:
    assert env.client.get(URL).json() == {"challenge": None}
    assert _code(env.client.get("/users/nobody/challenge")) == (401, "UNAUTHORIZED")


def test_start_then_keep_two_days_then_rescue_a_miss(env: Env) -> None:
    created = env.start()
    assert created.status_code == 201
    c = created.json()
    assert (c["title"], c["startDate"], c["endDate"]) == (
        "7 ngày không trà sữa",
        "2026-11-25",
        "2026-12-01",
    )
    assert (c["streak"], c["savedSoFar"], c["savedIfComplete"], c["daysLeft"]) == (0, 0, 315_000, 7)
    assert (c["todayStatus"], c["rescuesLeft"]) == ("pending", 1)

    kept = env.checkin().json()
    assert (kept["streak"], kept["savedSoFar"], kept["todayStatus"]) == (1, 45_000, "kept")
    assert kept["message"]  # a short cheer from the API, no AI call
    env.go_to(1)
    assert env.checkin().json()["streak"] == 2

    env.go_to(2)
    rescued = env.checkin("missed", rescue=True).json()
    assert (rescued["streak"], rescued["savedSoFar"], rescued["rescuesLeft"]) == (3, 135_000, 0)
    assert [d["result"] for d in rescued["days"][:4]] == ["kept", "kept", "rescued", "upcoming"]
    assert [d["amount"] for d in rescued["days"][:3]] == [45_000] * 3

    env.go_to(3)
    assert _code(env.checkin("missed", rescue=True)) == (409, "NO_RESCUE_LEFT")
    lost = env.checkin("missed").json()
    assert (lost["streak"], lost["savedSoFar"], lost["bestStreak"]) == (0, 135_000, 3)
    assert "Không sao" in lost["message"]


def test_completing_on_the_last_day(env: Env) -> None:
    env.start(targetDays=3)
    for n in range(3):
        env.go_to(n)
        last = env.checkin().json()

    assert (last["phase"], last["heldDays"], last["savedSoFar"]) == ("completed", 3, 135_000)
    assert "3/3" in last["message"]
    assert env.start(keyword="cà phê").status_code == 201  # a finished one does not block


def test_forgotten_yesterday_can_be_rescued_once_when_the_app_opens(env: Env) -> None:
    env.start()
    env.checkin()
    env.go_to(2)  # day 1 was never checked in

    before = env.current()
    assert (before["streak"], before["canRescueYesterday"]) == (0, True)
    after = env.checkin("missed", rescue=True, day="yesterday").json()

    assert (after["streak"], after["canRescueYesterday"], after["todayStatus"]) == (
        2,
        False,
        "pending",
    )
    env.go_to(4)  # days 2 and 3 forgotten, no rescue left
    assert env.current()["canRescueYesterday"] is False


def test_yesterday_is_only_for_a_rescue(env: Env) -> None:
    env.start()
    env.go_to(1)

    assert _code(env.checkin("kept", day="yesterday")) == (400, "VALIDATION_ERROR")


def test_same_request_twice_checks_in_once_and_a_second_tap_changes_nothing(env: Env) -> None:
    env.start()
    rid = str(uuid4())

    first = env.post(f"{URL}/checkin", rid, result="kept").json()
    again = env.post(f"{URL}/checkin", rid, result="kept").json()
    other = env.checkin("missed").json()

    assert first["streak"] == again["streak"] == other["streak"] == 1
    assert other["todayStatus"] == "kept"
    days = [i for i in env.table.scan()["Items"] if i.get("entityType") == "CHALLENGE_DAY"]
    assert len(days) == 1


def test_only_one_running_challenge_and_the_same_request_creates_one(env: Env) -> None:
    rid = str(uuid4())

    assert env.post(URL, rid, **TEA).status_code == 201
    assert env.post(URL, rid, **TEA).status_code == 201  # replay, not a second challenge
    assert _code(env.start(keyword="cà phê")) == (409, "CHALLENGE_ALREADY_ACTIVE")
    challenges = [i for i in env.table.scan()["Items"] if i.get("entityType") == "CHALLENGE"]
    assert len(challenges) == 1


def test_stop_then_start_another(env: Env) -> None:
    env.start()

    assert env.post(f"{URL}/stop").json() == {"challenge": None}
    assert env.current() is None
    assert _code(env.checkin()) == (404, "CHALLENGE_NOT_FOUND")
    assert env.start(keyword="Grab").json()["title"] == "7 ngày không Grab"


def test_a_user_cannot_touch_another_users_challenge(env: Env) -> None:
    env.start()

    assert env.client.get("/users/lan/challenge").json() == {"challenge": None}
    other = env.post("/users/lan/challenge/checkin", result="kept")
    assert _code(other) == (404, "CHALLENGE_NOT_FOUND")
    assert env.current()["todayStatus"] == "pending"


@pytest.mark.parametrize(
    "body",
    [
        TEA | {"targetDays": 2},
        TEA | {"targetDays": 31},
        TEA | {"dailyAmount": 999},
        TEA | {"dailyAmount": 1_000_001},
        TEA | {"dailyAmount": "45000"},
        TEA | {"keyword": ""},
        TEA | {"keyword": "x" * 41},
        TEA | {"userId": "lan"},
    ],
)
def test_invalid_challenges_are_refused_in_vietnamese(env: Env, body: dict[str, Any]) -> None:
    response = env.post(URL, **body)

    assert _code(response) == (400, "VALIDATION_ERROR")
    assert "Thử thách chưa hợp lệ" in response.json()["error"]["message"]


def test_picker_suggests_two_of_the_users_own_habits(env: Env) -> None:
    items = env.client.get(f"{URL}/suggestions").json()["items"]

    assert [i["keyword"] for i in items] == ["Game", "Trà sữa"]
    assert all(i["dailyAmount"] % 1_000 == 0 for i in items)
    assert _code(env.client.get("/users/nobody/challenge/suggestions")) == (401, "UNAUTHORIZED")


def test_open_ended_streak_from_the_picker_uses_the_users_own_amount(env: Env) -> None:
    expected = env.client.get(f"{URL}/suggestions").json()["items"][1]["dailyAmount"]

    c = env.start(keyword="Trà sữa", targetDays=None, dailyAmount=None).json()

    assert (c["title"], c["targetDays"], c["endDate"]) == ("Không Trà sữa", None, None)
    assert (c["dailyAmount"], c["savedIfComplete"], c["daysLeft"]) == (expected, None, None)
    for n in range(10):
        env.go_to(n)
        last = env.checkin("missed" if n == 4 else "kept").json()
    assert (last["phase"], last["streak"], last["bestStreak"]) == ("running", 5, 5)
    assert last["savedSoFar"] == 9 * expected
    assert len(last["days"]) == 10


def test_a_typed_item_without_history_needs_an_amount(env: Env) -> None:
    missing = env.post(URL, keyword="nhậu")

    assert _code(missing) == (400, "AMOUNT_NEEDED")
    assert "số tiền mỗi ngày" in missing.json()["error"]["message"]
    assert env.post(URL, keyword="nhậu", dailyAmount=150_000).json()["dailyAmount"] == 150_000
