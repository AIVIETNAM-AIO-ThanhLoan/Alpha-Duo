from app.application.reply_filter import strip_emoji, tidy_reply


def test_emoji_between_sentences_keeps_a_full_stop() -> None:
    reply = "Còn 10 ngày nữa nha bạn 😅 Nhưng mà hết tiền ngày 29/11."
    assert strip_emoji(reply) == "Còn 10 ngày nữa nha bạn. Nhưng mà hết tiền ngày 29/11."


def test_emoji_before_punctuation_or_lowercase_is_just_removed() -> None:
    before_comma = "hết tiền ngày 29/11 😱, trước lương"
    assert strip_emoji(before_comma) == "hết tiền ngày 29/11, trước lương"
    before_lowercase = "ví đang mỏng 💸 dự kiến hết tiền"
    assert strip_emoji(before_lowercase) == "ví đang mỏng dự kiến hết tiền"


def test_emoji_after_a_full_stop_adds_nothing() -> None:
    reply = "Căng đó. 😅 Nhưng mà thiếu tiền"
    assert strip_emoji(reply) == "Căng đó. Nhưng mà thiếu tiền"


def test_tidy_reply_fixes_glued_sentences_in_a_serious_reply() -> None:
    reply = "Hết tiền ngày 29/11 đó bạn 😅 Tính ra thiếu 6 ngày."
    expected = "Hết tiền ngày 29/11 đó bạn. Tính ra thiếu 6 ngày."
    assert tidy_reply(reply, serious_mode=False) == expected
    