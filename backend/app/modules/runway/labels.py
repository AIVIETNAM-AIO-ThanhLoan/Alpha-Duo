"""Ready-made Vietnamese sentences, so the model copies day counts and amounts instead of
reading them off dates.

Labels for someone whose money lasts must not say "hết tiền" or "thiếu": reply_filter treats
those words as a serious situation and would strip the emoji from good news.
"""

from datetime import date

from app.domain.forecast import RunwayForecast, SpendingAllowance, TodayAllowance


def _day(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


def _money(amount: int) -> str:
    return f"{abs(amount):,}".replace(",", ".") + "đ"


def spend_label(f: RunwayForecast) -> str:
    average = f"{_money(f.average_daily_variable)} mỗi ngày (trung bình 28 ngày gần nhất)"
    if f.what_if:
        return f"Tính với mức tiêu {_money(f.daily_variable)} mỗi ngày; thực tế đang tiêu {average}"
    return f"Tính với mức tiêu hiện tại: {average}"


def payday_label(f: RunwayForecast) -> str:
    if f.days_to_payday == 0:
        return f"Hôm nay là ngày lương ({_day(f.next_payday)})"
    return f"Còn {f.days_to_payday} ngày nữa tới lương (ngày {_day(f.next_payday)})"


def _already_broke(f: RunwayForecast, today: date) -> bool:
    # The simulation starts tomorrow, so an empty balance today gets brokeDate = tomorrow.
    return f.run_out_date is not None and (f.balance <= 0 or f.run_out_date <= today)


def broke_label(f: RunwayForecast, today: date) -> str:
    if f.run_out_date is None:
        return f"Đủ tiền tới ngày lương {_day(f.next_payday)}"
    if _already_broke(f, today):
        return f"Hôm nay ({_day(today)}) đã hết tiền"
    return f"Dự kiến hết tiền ngày {_day(f.run_out_date)} (còn {f.days_until_broke} ngày)"


def shortfall_label(f: RunwayForecast, today: date) -> str:
    if f.run_out_date is None or f.days_before_payday is None:
        return f"Dự kiến còn {_money(f.shortfall_at_payday)} khi tới ngày lương"
    total = f"tổng thiếu {_money(f.shortfall_at_payday)}"
    if _already_broke(f, today):
        return f"Thiếu tiền từ hôm nay tới kỳ lương, {total}"
    if f.days_before_payday == 0:
        return f"Thiếu tiền đúng ngày lương (trước khi lương về), {total}"
    return f"Thiếu tiền {f.days_before_payday} ngày trước kỳ lương, {total}"


def daily_budget_label(f: RunwayForecast, a: SpendingAllowance, t: TodayAllowance) -> str:
    """Answers "mỗi ngày tiêu bao nhiêu thì đủ": the most per day that still lasts to payday."""
    payday = _day(f.next_payday)
    if a.short_even_if_no_spending > 0:
        short = _money(a.short_even_if_no_spending)
        return f"Kể cả không tiêu gì vẫn thiếu {short} tới lương {payday}"
    if a.safe_daily_spend == 0:
        return f"Trừ các khoản cố định thì không còn tiền để tiêu thêm trước lương {payday}"
    text = (
        f"Mỗi ngày tiêu tối đa {_money(a.safe_daily_spend)} (ngoài các khoản cố định) "
        f"thì đủ tới lương {payday}"
    )
    if t.overspent_today > 0:
        return f"{text}; hôm nay đã tiêu quá {_money(t.overspent_today)}"
    return f"{text}; hôm nay còn tiêu được {_money(t.left_today)}"
