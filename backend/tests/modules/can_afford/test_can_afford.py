"""Purchase checks for the demo users (today = 2026-11-25).

Expected numbers are worked out by hand from the runway figures in seed-expectations:
lan (payday 10/12, 15 days) has 13.901.775đ, 6.400.000đ fixed before payday and
2.000.000đ left at payday; co-ha (payday 05/12, 10 days)
has 3.691.780đ, 2.650.000đ fixed and 200.000đ left; minh has 272.499đ and is short.
"""

import asyncio

import pytest

import app.modules
from app.application.registry import discover
from app.application.reply_filter import is_serious
from app.application.tools import JsonObject, ToolResult
from tests.fakes import seed_context

LABELS = ("verdictLabel", "paydayLabel", "todayLabel")


def _call(user_id: str, raw: dict[str, object]) -> ToolResult:
    tool = discover(app.modules, ["can_afford"])["can_afford"]
    return asyncio.run(tool.invoke(seed_context(user_id), raw))


def _content(user_id: str, price: int) -> JsonObject:
    result = _call(user_id, {"price": price})
    assert result.ok
    return result.content


def test_lan_buys_headphones_and_still_lasts() -> None:
    c = _content("lan", 800_000)

    assert c["canPayNow"] is True
    assert c["enoughBefore"] is True and c["enoughAfter"] is True
    assert c["leftAtPaydayAfter"] == 1_200_000
    assert c["brokeDateAfter"] is None
    assert c["safeDailySpendAfter"] == 446_785  # (13.901.775 - 800.000 - 6.400.000) // 15
    assert c["leftTodayAfter"] == 446_785  # nothing spent today in the seed
    assert c["verdictLabel"] == "Mua 800.000đ xong vẫn đủ tiền tới ngày lương 10/12"
    assert c["paydayLabel"] == "Mua xong, dự kiến còn 1.200.000đ khi tới ngày lương 10/12"
    assert c["todayLabel"] == (
        "Mua xong, hôm nay còn tiêu được 446.785đ; mỗi ngày tới lương nên tiêu tối đa 446.785đ"
    )


def test_good_news_is_not_read_as_serious() -> None:
    c = _content("lan", 800_000)

    assert not any(is_serious(str(c[k]), serious_mode=False) for k in LABELS)


def test_lan_big_purchase_makes_her_short() -> None:
    c = _content("lan", 3_000_000)

    assert c["enoughBefore"] is True and c["enoughAfter"] is False
    assert c["leftAtPaydayAfter"] == -1_000_000
    assert c["brokeDateAfter"] is not None
    assert c["verdictLabel"] == "Mua 3.000.000đ thì sẽ thiếu tiền trước ngày lương 10/12"
    assert c["paydayLabel"] == "Mua xong, tới ngày lương 10/12 dự kiến thiếu 1.000.000đ"
    assert is_serious(str(c["verdictLabel"]), serious_mode=False)


def test_co_ha_small_purchase_leaves_a_little() -> None:
    c = _content("co-ha", 150_000)

    assert c["enoughAfter"] is True
    assert c["leftAtPaydayAfter"] == 50_000
    assert c["safeDailySpendAfter"] == 89_178  # (3.691.780 - 150.000 - 2.650.000) // 10


def test_minh_cannot_pay_more_than_his_balance() -> None:
    c = _content("minh", 800_000)

    assert c["canPayNow"] is False
    assert c["balanceNow"] == 272_499
    assert c["verdictLabel"] == "Số dư hiện có 272.499đ, chưa đủ để trả 800.000đ ngay bây giờ"


def test_minh_already_short_before_buying() -> None:
    c = _content("minh", 100_000)

    assert c["canPayNow"] is True
    assert c["enoughBefore"] is False and c["enoughAfter"] is False
    assert c["safeDailySpendAfter"] == 0 and c["leftTodayAfter"] == 0
    assert str(c["verdictLabel"]).startswith("Chưa mua đã thiếu tiền trước ngày lương 05/12")
    assert "không nên tiêu thêm" in str(c["todayLabel"])


def test_the_purchase_is_not_saved() -> None:
    ctx = seed_context("lan")
    tool = discover(app.modules, ["can_afford"])["can_afford"]

    asyncio.run(tool.invoke(ctx, {"price": 800_000}))

    assert asyncio.run(ctx.finance.get_profile()).balance == 13_901_775


@pytest.mark.parametrize(
    "raw",
    [
        {},
        {"price": "800k"},
        {"price": 800_000.5},
        {"price": 0},
        {"price": -800_000},
        {"price": 1_000_000_001},
        {"price": 800_000, "userId": "lan"},
        {"price": 800_000, "balance": 100_000_000},
    ],
)
def test_bad_input_is_rejected(raw: dict[str, object]) -> None:
    result = _call("minh", raw)

    assert not result.ok
    assert "Invalid input" in str(result.content["error"])
