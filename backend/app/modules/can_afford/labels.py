"""Ready-made Vietnamese sentences for a purchase check, so the model copies amounts and dates.

Good-news labels must not say "hết tiền" or "thiếu": reply_filter treats those words as a
serious situation and would strip the emoji from good news.
"""

from app.modules.can_afford.handler import PurchaseCheck


def _money(amount: int) -> str:
    return f"{abs(amount):,}".replace(",", ".") + "đ"


def _day(c: PurchaseCheck) -> str:
    d = c.after.next_payday
    return f"{d.day:02d}/{d.month:02d}"


def verdict_label(c: PurchaseCheck) -> str:
    price = _money(c.price)
    if not c.can_pay_now:
        return f"Số dư hiện có {_money(c.before.balance)}, chưa đủ để trả {price} ngay bây giờ"
    if c.after.enough:
        return f"Mua {price} xong vẫn đủ tiền tới ngày lương {_day(c)}"
    if c.before.enough:
        return f"Mua {price} thì sẽ thiếu tiền trước ngày lương {_day(c)}"
    return f"Chưa mua đã thiếu tiền trước ngày lương {_day(c)}, mua thêm {price} sẽ thiếu nhiều hơn"


def payday_label(c: PurchaseCheck) -> str:
    left = c.after.shortfall_at_payday
    if left >= 0:
        return f"Mua xong, dự kiến còn {_money(left)} khi tới ngày lương {_day(c)}"
    return f"Mua xong, tới ngày lương {_day(c)} dự kiến thiếu {_money(left)}"


def today_label(c: PurchaseCheck) -> str:
    daily = c.allowance_after.safe_daily_spend
    if daily == 0:
        return "Mua xong thì từ nay tới lương không nên tiêu thêm khoản nào ngoài khoản cố định"
    return (
        f"Mua xong, hôm nay còn tiêu được {_money(c.today_after.left_today)}; "
        f"mỗi ngày tới lương nên tiêu tối đa {_money(daily)}"
    )
