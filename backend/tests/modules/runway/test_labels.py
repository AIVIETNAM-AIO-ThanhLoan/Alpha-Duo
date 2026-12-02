"""Labels for the demo users (today = 2026-11-25) and for the edge cases."""

import asyncio
import re
from datetime import date, timedelta

import pytest

import app.modules
from app.application.registry import discover
from app.application.reply_filter import is_serious
from app.application.tools import JsonObject
from app.domain.forecast import RunwayForecast, forecast_runway
from app.domain.models import Profile
from app.modules.runway.labels import broke_label, payday_label, shortfall_label
from tests.fakes import seed_context

TODAY = date(2026, 11, 25)
BROKE_TODAY = "Hôm nay (25/11) đã hết tiền"
SHORT_FROM_TODAY = "Thiếu tiền từ hôm nay tới kỳ lương"


def _content(user_id: str) -> JsonObject:
    tool = discover(app.modules, ["runway"])["runway"]
    return asyncio.run(tool.invoke(seed_context(user_id), {})).content


def _labels(user_id: str) -> list[str]:
    content = _content(user_id)
    return [str(content[k]) for k in ("paydayLabel", "brokeLabel", "shortfallLabel")]


def _forecast(
    broke_in: int | None, payday_in: int = 10, at_payday: int = -50_000, balance: int = 100_000
) -> RunwayForecast:
    return RunwayForecast(
        balance=balance,
        daily_variable=0,
        next_payday=TODAY + timedelta(days=payday_in),
        days_to_payday=payday_in,
        run_out_date=None if broke_in is None else TODAY + timedelta(days=broke_in),
        days_until_broke=broke_in or 0,
        days_before_payday=None if broke_in is None else payday_in - broke_in,
        shortfall_at_payday=at_payday,
        spent_this_month=0,
    )


def test_minh() -> None:
    assert _labels("minh") == [
        "Còn 10 ngày nữa tới lương (ngày 05/12)",
        "Dự kiến hết tiền ngày 29/11 (còn 4 ngày)",
        "Thiếu tiền 6 ngày trước kỳ lương, tổng thiếu 2.406.071đ",
    ]


def test_lan_lasts_until_payday() -> None:
    assert _labels("lan") == [
        "Còn 15 ngày nữa tới lương (ngày 10/12)",
        "Đủ tiền tới ngày lương 10/12",
        "Dự kiến còn 2.000.000đ khi tới ngày lương",
    ]


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_labels_agree_with_the_number_fields(user_id: str) -> None:
    c = _content(user_id)
    payday, broke, shortfall = _labels(user_id)
    amount = f"{abs(int(str(c['shortfallAtPayday']))):,}".replace(",", ".") + "đ"

    assert re.findall(r"\d+", payday)[0] == str(c["daysToPayday"])
    assert amount in shortfall
    if c["enough"]:
        assert "ngày trước kỳ lương" not in shortfall
    else:
        assert f"(còn {c['daysUntilBroke']} ngày)" in broke
        assert f" {c['shortfallDaysBeforePayday']} ngày" in shortfall


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        (0, "Hôm nay là ngày lương (25/11)"),
        (1, "Còn 1 ngày nữa tới lương (ngày 26/11)"),
        (45, "Còn 45 ngày nữa tới lương (ngày 09/01)"),
    ],
)
def test_payday_label(days: int, expected: str) -> None:
    assert payday_label(_forecast(None, payday_in=days)) == expected


@pytest.mark.parametrize(
    ("broke_in", "balance", "broke", "shortfall"),
    [
        (0, 1, BROKE_TODAY, SHORT_FROM_TODAY),
        (1, 0, BROKE_TODAY, SHORT_FROM_TODAY),
        (1, 1, "Dự kiến hết tiền ngày 26/11 (còn 1 ngày)", "Thiếu tiền 9 ngày trước kỳ lương"),
        (9, 1, "Dự kiến hết tiền ngày 04/12 (còn 9 ngày)", "Thiếu tiền 1 ngày trước kỳ lương"),
        (
            10,
            1,
            "Dự kiến hết tiền ngày 05/12 (còn 10 ngày)",
            "Thiếu tiền đúng ngày lương (trước khi lương về)",
        ),
    ],
)
def test_running_out(broke_in: int, balance: int, broke: str, shortfall: str) -> None:
    f = _forecast(broke_in, balance=balance)

    assert broke_label(f, TODAY) == broke
    assert shortfall_label(f, TODAY) == f"{shortfall}, tổng thiếu 50.000đ"


@pytest.mark.parametrize(
    ("left", "text"), [(0, "0đ"), (999, "999đ"), (1_000, "1.000đ"), (1_234_567, "1.234.567đ")]
)
def test_money_left_is_dotted_and_not_called_missing(left: int, text: str) -> None:
    label = shortfall_label(_forecast(None, at_payday=left), TODAY)

    assert label == f"Dự kiến còn {text} khi tới ngày lương"


def test_negative_balance_from_the_real_forecast_is_broke_today() -> None:
    f = forecast_runway(Profile("u", "U", balance=-20_000, payday=5), [], [], TODAY)

    assert broke_label(f, TODAY) == BROKE_TODAY
    assert shortfall_label(f, TODAY) == f"{SHORT_FROM_TODAY}, tổng thiếu 20.000đ"


def test_good_news_does_not_trigger_the_serious_filter() -> None:
    assert not is_serious(". ".join(_labels("lan")), serious_mode=False)
    assert is_serious(". ".join(_labels("minh")), serious_mode=False)


def test_description_tells_the_model_to_copy_labels() -> None:
    tool = discover(app.modules, ["runway"])["runway"]

    assert tool.version == "2.3.0"
    assert "05/12 là một ngày trong lịch, không phải 5 ngày" in tool.description
    for name in ("paydayLabel", "brokeLabel", "shortfallLabel"):
        assert name in tool.description
