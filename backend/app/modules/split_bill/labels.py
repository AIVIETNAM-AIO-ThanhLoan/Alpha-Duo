"""Ready-made Vietnamese sentences, so the model copies amounts instead of dividing.

No pronoun for the user here: how the assistant addresses them comes from their profile.
Avoid words reply_filter reads as serious ("thiếu", "chưa trả"...): splitting a bill is
not bad news.
"""

from datetime import date

from app.modules.split_bill.handler import Split


def _money(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def _day(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


def split_label(s: Split) -> str:
    text = f"Chia {_money(s.total)} cho {s.people} người: mỗi người {_money(s.share)}"
    if s.remainder:
        text += f" (người trả bao phần lẻ {_money(s.remainder)})"
    return text


def money_label(s: Split) -> str:
    if s.payer == "me":
        return f"Cần đòi {s.others} người, mỗi người {_money(s.share)}, tổng {_money(s.to_collect)}"
    return f"Phần cần gửi lại cho người đã trả: {_money(s.to_pay)}"


def reminder_label(s: Split) -> str:
    what = "đòi tiền" if s.payer == "me" else "gửi tiền"
    return f"Bấm nút bên dưới để tạo lời nhắc {what} ngày {_day(s.settle_on)}"
