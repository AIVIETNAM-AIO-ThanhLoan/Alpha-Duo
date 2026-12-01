import pytest

from app.application.reply_filter import tidy_reply


def test_emoji_removed_when_money_runs_out() -> None:
    reply = (
        "Với số dư **272.499đ**, tiền sẽ hết vào **29/11** 😱 trước lương 6 ngày. Cố lên nha 💪🔥"
    )

    tidy = tidy_reply(reply, serious_mode=False)

    assert "😱" not in tidy and "💪" not in tidy and "🔥" not in tidy
    assert "**272.499đ**" in tidy and "**29/11**" in tidy


def test_emoji_kept_in_light_replies() -> None:
    reply = "Tháng này bạn quẹt **3.842.000đ** rồi đó 😆"

    assert tidy_reply(reply, serious_mode=False) == reply


def test_serious_mode_removes_emoji_everywhere() -> None:
    assert "😆" not in tidy_reply("Chào bạn 😆", serious_mode=True)


def test_headings_removed() -> None:
    tidy = tidy_reply("### Tình hình\nBạn còn **272.499đ**.", serious_mode=False)

    assert "#" not in tidy and "Tình hình" in tidy


def test_long_reply_cut_but_numbers_kept() -> None:
    reply = (
        "Câu một. Câu hai. Câu ba. Câu bốn. "
        "Tới lương bạn thiếu **2.406.071đ**. Câu sáu không có số. Câu bảy."
    )

    tidy = tidy_reply(reply, serious_mode=False)

    assert "**2.406.071đ**" in tidy
    assert "Câu sáu" not in tidy and "Câu bảy" not in tidy


def test_bullets_capped_unless_they_carry_numbers() -> None:
    reply = "Tuần này:\n- a\n- b\n- c\n- d\n- Xăng xe **100.000đ** 30/11"

    tidy = tidy_reply(reply, serious_mode=False)

    assert "- d" not in tidy and "100.000đ" in tidy


def test_empty_result_falls_back_to_original() -> None:
    assert tidy_reply("😱", serious_mode=True) == "😱"


def test_no_gap_left_before_punctuation() -> None:
    tidy = tidy_reply("Tiền sẽ hết vào **29/11** 😱, trước lương 6 ngày 😢.", serious_mode=False)

    assert tidy == "Tiền sẽ hết vào **29/11**, trước lương 6 ngày."


def test_bullets_hard_capped_with_overdue_first() -> None:
    reply = (
        "Tuần này:\n- Tiền trọ **1.800.000đ** 03/12\n- Gói nhạc **45.000đ** 15/12\n"
        "- Xăng xe **100.000đ** 30/11\n- Wifi **100.000đ** quá hạn từ 10/11\n- ghi chú thêm"
    )

    lines = [line for line in tidy_reply(reply, serious_mode=False).splitlines() if line]

    bullets = [line for line in lines if line.startswith("- ")]
    assert len(bullets) == 3
    assert any("quá hạn" in b for b in bullets)
    assert "- ghi chú thêm" not in bullets


def test_rushed_question_gets_two_plain_sentences_with_the_numbers() -> None:
    reply = (
        "Chào bạn nha. Mình xem rồi đây.\n- Số dư **272.499đ**.\n"
        "- Hết tiền **29/11**, trước lương 6 ngày.\nCố lên nhé."
    )

    tidy = tidy_reply(reply, serious_mode=False, question="nhanh nha bn tiền?? sắp hết chưa")

    assert "**272.499đ**" in tidy and "**29/11**" in tidy
    assert "- " not in tidy and "\n" not in tidy
    assert "Chào bạn" not in tidy


def test_not_rushed_without_hurry_words() -> None:
    reply = "Câu một. Câu hai. Câu ba."

    assert tidy_reply(reply, serious_mode=False, question="còn đủ tiền tới lương không") == reply


@pytest.mark.parametrize(
    "reply",
    [
        "Có nè, Wifi chia phòng 100.000đ trễ hạn rồi 😅",
        "Khoản Wifi chia phòng 100.000đ đã qua hạn 2 ngày 😅",
        "Bạn chưa đóng Wifi chia phòng 100.000đ nha 😅",
    ],
)
def test_overdue_wording_counts_as_serious(reply: str) -> None:
    assert "😅" not in tidy_reply(reply, serious_mode=False)
