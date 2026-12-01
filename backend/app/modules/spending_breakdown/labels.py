"""Ready-made Vietnamese sentences, so the model copies amounts and percentages.

These sentences avoid "thiếu", "cạn", "không đủ": reply_filter reads them as money running
out and strips the emoji from an ordinary answer.
"""

from datetime import date

from app.modules.runway.categories import label_for
from app.modules.spending_breakdown.breakdown import Breakdown, CategoryChange, Period


def money(amount: int) -> str:
    return f"{abs(amount):,}".replace(",", ".") + "đ"


def _day(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


def _span(p: Period) -> str:
    return _day(p.start) if p.start == p.end else f"{_day(p.start)}–{_day(p.end)}"


def _direction(change: int, percent: int | None) -> str:
    if change == 0:
        return "không đổi"
    word = "tăng" if change > 0 else "giảm"
    sign = "+" if change > 0 else "-"
    pct = f", tức {sign}{abs(percent)}%" if percent is not None else ""
    return f"{word} {money(change)}{pct}"


def category_line(c: CategoryChange) -> str:
    head = f"{label_for(c.category)}: {money(c.amount)}"
    if c.previous_amount == 0:
        return f"{head} (cùng kỳ tháng trước chưa tiêu)"
    return (
        f"{head} (cùng kỳ tháng trước {money(c.previous_amount)}, "
        f"{_direction(c.change, c.change_percent)})"
    )


def total_label(b: Breakdown) -> str:
    head = f"Từ {_span(b.current)} đã tiêu {money(b.total)}"
    prev = f"cùng kỳ tháng trước ({_span(b.previous)})"
    if b.previous_total == 0:
        return f"{head}; {prev} chưa có khoản chi nào"
    change = b.total - b.previous_total
    return (
        f"{head}; {prev} là {money(b.previous_total)}, {_direction(change, b.total_change_percent)}"
    )


def top_label(b: Breakdown) -> str:
    if b.total == 0:
        return "Tháng này chưa có khoản chi nào"
    top = b.categories[0]
    share = (top.amount * 200 + b.total) // (2 * b.total)
    return f"Tốn nhiều nhất: {label_for(top.category)} {money(top.amount)} ({share}% tổng chi)"


def increase_label(b: Breakdown) -> str:
    c = b.biggest_increase
    if c is None:
        return "Không nhóm nào tăng so với cùng kỳ tháng trước"
    return (
        f"Tăng mạnh nhất: {label_for(c.category)}, {money(c.amount)} so với "
        f"{money(c.previous_amount)} cùng kỳ tháng trước (tăng {money(c.change)}, "
        f"+{c.change_percent}%)"
    )


def new_categories_label(b: Breakdown) -> str | None:
    if not b.new_categories:
        return None
    items = ", ".join(f"{label_for(c.category)} {money(c.amount)}" for c in b.new_categories)
    return f"Mới phát sinh tháng này (cùng kỳ tháng trước chưa tiêu): {items}"
