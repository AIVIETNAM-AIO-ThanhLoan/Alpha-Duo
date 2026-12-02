"""split_bill for minh (today = 2026-11-25). The tool only computes; it never writes."""

import asyncio
from datetime import date

import pytest

import app.modules
from app.application.registry import discover
from app.application.reply_filter import is_serious
from app.application.tools import ReminderSuggestion, ToolResult
from app.domain.models import ExpenseKind
from tests.fakes import seed_context


def _call(raw: dict[str, object]) -> ToolResult:
    tool = discover(app.modules, ["split_bill"])["split_bill"]
    return asyncio.run(tool.invoke(seed_context("minh"), raw))


def test_four_friends_and_the_user_paid() -> None:
    result = _call({"total": 1_200_000, "people": 4, "payer": "me", "label": "đi ăn"})

    c = result.content
    assert result.ok
    assert (c["share"], c["remainder"], c["toCollect"], c["toPay"]) == (300_000, 0, 900_000, 0)
    assert c["splitLabel"] == "Chia 1.200.000đ cho 4 người: mỗi người 300.000đ"
    assert c["moneyLabel"] == "Cần đòi 3 người, mỗi người 300.000đ, tổng 900.000đ"
    assert c["reminderLabel"] == "Bấm nút bên dưới để tạo lời nhắc đòi tiền ngày 26/11"
    assert c["suggestedReminder"] == {
        "name": "Đòi tiền đi ăn",
        "amount": 900_000,
        "dueDate": "2026-11-26",
        "kind": "collect",
    }
    assert result.suggestion == ReminderSuggestion(
        "Đòi tiền đi ăn", 900_000, date(2026, 11, 26), ExpenseKind.COLLECT
    )


def test_a_friend_paid_so_the_user_owes_their_part() -> None:
    result = _call(
        {"total": 3_000_000, "people": 3, "payer": "someone_else", "settleOn": "2026-11-30"}
    )

    c = result.content
    assert (c["share"], c["toCollect"], c["toPay"]) == (1_000_000, 0, 1_000_000)
    assert c["moneyLabel"] == "Phần cần gửi lại cho người đã trả: 1.000.000đ"
    assert c["reminderLabel"] == "Bấm nút bên dưới để tạo lời nhắc gửi tiền ngày 30/11"
    assert result.suggestion == ReminderSuggestion(
        "Trả tiền chia tiền nhóm", 1_000_000, date(2026, 11, 30), ExpenseKind.PAY
    )


def test_the_payer_absorbs_the_odd_dong() -> None:
    c = _call({"total": 1_000_000, "people": 3, "payer": "me"}).content

    assert (c["share"], c["remainder"], c["toCollect"]) == (333_333, 1, 666_666)
    assert c["splitLabel"].endswith("(người trả bao phần lẻ 1đ)")  # type: ignore[union-attr]


def test_labels_are_not_read_as_bad_news() -> None:
    for payer in ("me", "someone_else"):
        c = _call({"total": 1_200_000, "people": 4, "payer": payer}).content
        labels = (c["splitLabel"], c["moneyLabel"], c["reminderLabel"])
        assert not any(is_serious(str(label), serious_mode=False) for label in labels)


def test_a_past_settle_date_is_a_tool_error_the_ai_can_fix() -> None:
    result = _call({"total": 1_200_000, "people": 4, "payer": "me", "settleOn": "2026-11-24"})

    assert not result.ok
    assert result.suggestion is None
    assert "settleOn" in str(result.content["error"])


@pytest.mark.parametrize(
    "raw",
    [
        {"total": 1_200_000, "people": 4},
        {"total": "1tr2", "people": 4, "payer": "me"},
        {"total": 1_200_000.5, "people": 4, "payer": "me"},
        {"total": 0, "people": 4, "payer": "me"},
        {"total": 1_200_000, "people": 1, "payer": "me"},
        {"total": 1_200_000, "people": 51, "payer": "me"},
        {"total": 1_200_000, "people": 4, "payer": "lan"},
        {"total": 1_200_000, "people": 4, "payer": "me", "settleOn": 1764115200},
        {"total": 1_200_000, "people": 4, "payer": "me", "label": "x" * 41},
        {"total": 1_200_000, "people": 4, "payer": "me", "label": "a\nb"},
        {"total": 1_200_000, "people": 4, "payer": "me", "userId": "lan"},
    ],
)
def test_bad_input_is_rejected(raw: dict[str, object]) -> None:
    result = _call(raw)

    assert not result.ok
    assert "Invalid input" in str(result.content["error"])
