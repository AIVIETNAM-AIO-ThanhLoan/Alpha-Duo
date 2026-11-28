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
