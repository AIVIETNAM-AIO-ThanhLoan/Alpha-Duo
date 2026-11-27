"""Công thức đáp án tham chiếu cho dữ liệu mẫu (chưa phải hàm `runway` thật).

Mọi ngày tính theo giờ Việt Nam (+07:00). `today` là ngày chạy.

1. dailyVariable = floor(tổng các khoản chi KHÔNG có recurId, phát sinh từ
   today-28 đến today-1 (28 ngày), chia 28).
2. nextPayday = ngày nhận lương đầu tiên SAU today (ngày lương lớn hơn số ngày
   của tháng thì lấy ngày cuối tháng; khoản cố định hằng tháng cũng vậy).
3. Bắt đầu từ balance hiện tại, duyệt từng ngày d từ today+1 đến hết nextPayday:
   balance -= dailyVariable + tổng khoản cố định đến hạn ngày d.
   Khoản cố định đến hạn đúng hôm nay coi như đã trả (đã có giao dịch).
   - runOutDate = ngày d đầu tiên balance < 0, hoặc null.
   - shortfallAtPayday = balance cuối ngày nextPayday, TRƯỚC khi cộng lương
     (âm = thiếu, dương = dư).
4. upcoming = các khoản cố định đến hạn từ today+1 đến today+7, theo ngày.
5. spentThisMonth = tổng mọi khoản chi (kể cả cố định) từ ngày 1 của tháng
   đến hết today.

Lời nhắc quá hạn chưa trả KHÔNG được trừ trong mô phỏng (giữ đúng công thức gốc).
"""

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

Item = dict[str, Any]

VARIABLE_WINDOW_DAYS = 28
UPCOMING_DAYS = 7


def clamp_day(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def local_date(iso: str) -> date:
    return datetime.fromisoformat(iso).date()


def is_due(recur: Item, day: date) -> bool:
    if not recur.get("active", True):
        return False
    if recur["cycle"] == "weekly":
        return day.weekday() == recur["dueWeekday"]
    return day == clamp_day(day.year, day.month, recur["dueDay"])


def next_payday(payday: int, today: date) -> date:
    candidate = clamp_day(today.year, today.month, payday)
    if candidate > today:
        return candidate
    year, month = (
        (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    )
    return clamp_day(year, month, payday)


def daily_variable(transactions: Iterable[Item], today: date) -> int:
    start = today - timedelta(days=VARIABLE_WINDOW_DAYS)
    total = sum(
        t["amount"]
        for t in transactions
        if t["type"] == "expense"
        and "recurId" not in t
        and start <= local_date(t["occurredAt"]) < today
    )
    return total // VARIABLE_WINDOW_DAYS


def daily_costs(
    recurring: list[Item], variable: int, today: date, until: date
) -> list[tuple[date, int]]:
    """Chi phí dự kiến của từng ngày từ today+1 đến hết `until`."""
    days = (until - today).days
    result = []
    for offset in range(1, days + 1):
        day = today + timedelta(days=offset)
        fixed = sum(r["amount"] for r in recurring if is_due(r, day))
        result.append((day, variable + fixed))
    return result


def upcoming(recurring: list[Item], today: date) -> list[Item]:
    items = []
    for offset in range(1, UPCOMING_DAYS + 1):
        day = today + timedelta(days=offset)
        for r in recurring:
            if is_due(r, day):
                items.append(
                    {
                        "recurId": r["recurId"],
                        "name": r["name"],
                        "dueDate": day.isoformat(),
                        "amount": r["amount"],
                    }
                )
    return items


def spent_this_month(transactions: Iterable[Item], today: date) -> int:
    return sum(
        t["amount"]
        for t in transactions
        if t["type"] == "expense"
        and (d := local_date(t["occurredAt"])) <= today
        and (d.year, d.month) == (today.year, today.month)
    )


@dataclass(frozen=True)
class Forecast:
    daily_variable: int
    next_payday: date
    run_out_date: date | None
    shortfall_at_payday: int
    upcoming: list[Item]


def forecast(
    profile: Item, recurring: list[Item], transactions: list[Item], today: date
) -> Forecast:
    variable = daily_variable(transactions, today)
    payday = next_payday(profile["payday"], today)
    balance = profile["balance"]
    run_out: date | None = None
    for day, cost in daily_costs(recurring, variable, today, payday):
        balance -= cost
        if balance < 0 and run_out is None:
            run_out = day
    return Forecast(variable, payday, run_out, balance, upcoming(recurring, today))


def expectations(items: list[Item], today: date, opening_balance: int) -> Item:
    """Đáp án kiểm tra cho một người, tính từ các bản ghi của người đó."""
    profile = next(i for i in items if i["entityType"] == "PROFILE")
    recurring = [i for i in items if i["entityType"] == "RECUR"]
    transactions = [i for i in items if i["entityType"] == "TX"]
    f = forecast(profile, recurring, transactions, today)
    week_total = sum(u["amount"] for u in f.upcoming)
    run_out = f.run_out_date.isoformat() if f.run_out_date else None
    return {
        "openingBalance": opening_balance,
        "balance": profile["balance"],
        "dailyVariable": f.daily_variable,
        "nextPayday": f.next_payday.isoformat(),
        "runOutDate": run_out,
        "shortfallAtPayday": f.shortfall_at_payday,
        "upcoming": f.upcoming,
        "questions": [
            {
                "question": "Còn đủ tiền tới lương không?",
                "answer": {
                    "enough": f.run_out_date is None,
                    "runOutDate": run_out,
                    "nextPayday": f.next_payday.isoformat(),
                    "shortfallAtPayday": f.shortfall_at_payday,
                },
            },
            {
                "question": "Tuần này phải trả gì?",
                "answer": {"items": f.upcoming, "total": week_total},
            },
            {
                "question": "Tháng này tôi tiêu bao nhiêu?",
                "answer": {"spentThisMonth": spent_this_month(transactions, today)},
            },
        ],
    }
