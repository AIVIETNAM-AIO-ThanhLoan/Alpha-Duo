"""Sinh bản ghi DynamoDB (bảng ViBan) cho các tài khoản mẫu.

Thứ tự: giao dịch (lương, khoản cố định, chi hằng ngày) -> chọn `balance` sao cho
đúng kịch bản (dùng công thức trong forecast.py) -> suy ra số dư đầu kỳ
= balance - (tổng thu - tổng chi). Nếu số dư đầu kỳ thấp hơn mức tối thiểu của
nhân vật, thêm một khoản chi lớn 35 ngày trước (ngoài cửa sổ 28 ngày nên không
đổi dailyVariable và kịch bản).
"""

import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from .forecast import clamp_day, daily_costs, daily_variable, is_due, next_payday
from .personas import Persona, Recurring

Item = dict[str, Any]

VN_TZ = timezone(timedelta(hours=7))
WINDOW_DAYS = 42
REMINDER_DAYS = 14
ONE_OFF_DAYS_AGO = 35
TX_COUNT_RANGE = (40, 43)


@dataclass(frozen=True)
class UserSeed:
    user_id: str
    items: list[Item]
    opening_balance: int


def stamp(day: date, hour: int, minute: int) -> str:
    return datetime.combine(day, time(hour, minute), VN_TZ).isoformat()


def days_between(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def keys(user_id: str, sk: str, entity: str) -> Item:
    return {"PK": f"USER#{user_id}", "SK": sk, "entityType": entity}


def recur_item(user_id: str, r: Recurring, today: date) -> Item:
    item = keys(user_id, f"RECUR#{r.recur_id}", "RECUR")
    item |= {
        "recurId": r.recur_id,
        "name": r.name,
        "amount": r.amount,
        "cycle": r.cycle,
    }
    if r.cycle == "weekly":
        item["dueWeekday"] = r.due_weekday
    else:
        tomorrow = today + timedelta(days=1)
        item["dueDay"] = tomorrow.day if r.due_tomorrow else r.due_day
    return item | {"category": r.category, "active": True}


def tx_draft(when: str, kind: str, amount: int, category: str, merchant: str) -> Item:
    return {
        "occurredAt": when,
        "type": kind,
        "amount": amount,
        "category": category,
        "merchant": merchant,
    }


def fixed_transactions(
    p: Persona, recurring: list[Item], start: date, today: date, rng: random.Random
) -> tuple[list[Item], tuple[Item, date] | None]:
    """Lương và khoản cố định đã đến hạn; trả về thêm khoản bị bỏ trả (quá hạn)."""
    days = days_between(start, today)
    drafts = [
        tx_draft(
            stamp(d, 7, 0), "income", p.monthly_income, "income", p.income_merchant
        )
        | {"note": p.income_note}
        for d in days
        if d == clamp_day(d.year, d.month, p.payday)
    ]
    overdue: tuple[Item, date] | None = None
    candidates = [
        (d, r) for r in recurring if r["recurId"] in p.overdue_recur_ids for d in days
    ]
    past = [(d, r) for d, r in candidates if d < today and is_due(r, d)]
    if past:
        d, r = max(past, key=lambda pair: pair[0])
        overdue = (r, d)
    for r in recurring:
        for d in days:
            if not is_due(r, d) or (overdue and overdue == (r, d)):
                continue
            when = stamp(d, 6, rng.randint(0, 59))
            draft = tx_draft(when, "expense", r["amount"], r["category"], r["name"])
            drafts.append(draft | {"recurId": r["recurId"]})
    return drafts, overdue


def habit_transactions(
    p: Persona, count: int, start: date, today: date, rng: random.Random
) -> list[Item]:
    days = days_between(start, today - timedelta(days=1))
    weekends = [d for d in days if d.weekday() >= 5]
    weights = [h.weight for h in p.habits]
    drafts = []
    for _ in range(count):
        h = rng.choices(p.habits, weights)[0]
        day = rng.choice(weekends if h.weekend_only else days)
        amount = rng.randint(h.min_amount // 1000, h.max_amount // 1000) * 1000
        when = stamp(day, rng.randint(*h.hours), rng.randint(0, 59))
        draft = tx_draft(when, "expense", amount, h.category, rng.choice(h.merchants))
        drafts.append(draft | ({"note": h.note} if h.note else {}))
    return drafts


def target_balance(
    p: Persona, recurring: list[Item], txs: list[Item], today: date
) -> int:
    payday = next_payday(p.payday, today)
    costs = daily_costs(recurring, daily_variable(txs, today), today, payday)
    cumulative = []
    running = 0
    for _, cost in costs:
        running += cost
        cumulative.append(running)
    if p.scenario.kind == "surplus":
        return cumulative[-1] + p.scenario.surplus
    tomorrow = today + timedelta(days=1)
    run_out = max(payday - timedelta(days=p.scenario.days_before_payday), tomorrow)
    index = (run_out - tomorrow).days
    low = cumulative[index - 1] if index > 0 else 0
    high = cumulative[index]
    if high <= low:
        raise ValueError(
            f"{p.user_id}: không có chi phí ngày {run_out}, không đặt được kịch bản"
        )
    return low + (high - low) // 2


def net_change(txs: list[Item]) -> int:
    return sum(t["amount"] if t["type"] == "income" else -t["amount"] for t in txs)


def finalize_transactions(user_id: str, drafts: list[Item]) -> list[Item]:
    ordered = sorted(drafts, key=lambda t: t["occurredAt"])
    items = []
    for n, t in enumerate(ordered, start=1):
        tx_id = f"tx-{n:03d}"
        item = keys(user_id, f"TX#{t['occurredAt']}#{tx_id}", "TX") | {"txId": tx_id}
        items.append(item | t | {"source": "seed", "status": "completed"})
    return items


def profile_item(
    p: Persona, balance: int, txs: list[Item], messages: list[Item]
) -> Item:
    expenses = [t for t in txs if t["type"] == "expense"]
    by_category: dict[str, int] = {}
    for t in expenses:
        by_category[t["category"]] = by_category.get(t["category"], 0) + t["amount"]
    top = sorted(by_category, key=lambda c: by_category[c], reverse=True)[:3]
    user_msgs = [m for m in messages if m["role"] == "user"]
    variable = [t["amount"] for t in expenses if "recurId" not in t]
    return keys(p.user_id, "PROFILE", "PROFILE") | {
        "displayName": p.display_name,
        "age": p.age,
        "occupation": p.occupation,
        "balance": balance,
        "payday": p.payday,
        "monthlyIncome": p.monthly_income,
        "isDemo": True,
        "writingStyle": {
            "tone": p.tone,
            "addressing": p.addressing,
            "usesEmoji": p.uses_emoji,
            "usesAbbreviations": p.uses_abbreviations,
            "avgMessageLength": sum(len(m["content"]) for m in user_msgs)
            // len(user_msgs),
            "typicalPhrases": list(p.typical_phrases),
        },
        "spendingHabits": {
            "topCategories": top,
            "avgDailySpend": sum(t["amount"] for t in expenses) // WINDOW_DAYS,
            "typicalMaxTx": max(variable),
            "activeHours": [
                min(h.hours[0] for h in p.habits),
                max(h.hours[1] for h in p.habits),
            ],
        },
        "recentMood": p.recent_mood,
        "moodUpdatedAt": user_msgs[-1]["createdAt"],
    }


def conversation_items(p: Persona, today: date) -> list[Item]:
    conv_id = "conv-001"
    day = today - timedelta(days=1)
    first = stamp(day, p.chat_hour, 0)
    items = [keys(p.user_id, f"CONV#{conv_id}", "CONV")]
    items[0] |= {"convId": conv_id, "title": p.conversation_title, "createdAt": first}
    for n, (role, content) in enumerate(p.conversation):
        created = stamp(day, p.chat_hour, n * 2)
        item = keys(p.user_id, f"CONV#{conv_id}#MSG#{created}", "MSG")
        items.append(
            item
            | {
                "convId": conv_id,
                "createdAt": created,
                "role": role,
                "content": content,
            }
        )
    return items


def reminder_items(
    user_id: str, recurring: list[Item], today: date, overdue: tuple[Item, date] | None
) -> list[Item]:
    due = [
        (d, r)
        for d in days_between(
            today + timedelta(days=1), today + timedelta(days=REMINDER_DAYS)
        )
        for r in recurring
        if is_due(r, d)
    ]
    if overdue:
        due.insert(0, (overdue[1], overdue[0]))
    items = []
    for d, r in due:
        item = keys(user_id, f"REMIND#{d.isoformat()}#{r['recurId']}", "REMIND")
        items.append(
            item
            | {
                "recurId": r["recurId"],
                "dueDate": d.isoformat(),
                "amount": r["amount"],
                "status": "pending",
            }
        )
    return items


def build_user(p: Persona, today: date) -> UserSeed:
    rng = random.Random(p.user_id)
    start = today - timedelta(days=WINDOW_DAYS - 1)
    recurring = [recur_item(p.user_id, r, today) for r in p.recurring]
    drafts, overdue = fixed_transactions(p, recurring, start, today, rng)
    count = rng.randint(*TX_COUNT_RANGE) - len(drafts)
    drafts += habit_transactions(p, count, start, today, rng)
    balance = target_balance(p, recurring, drafts, today)
    opening = balance - net_change(drafts)
    if opening < p.min_opening_balance:
        extra = -(-(p.min_opening_balance - opening) // 100_000) * 100_000
        when = stamp(today - timedelta(days=ONE_OFF_DAYS_AGO), 19, 30)
        o = p.one_off
        drafts.append(
            tx_draft(when, "expense", extra, o.category, o.merchant) | {"note": o.note}
        )
        opening += extra
    txs = finalize_transactions(p.user_id, drafts)
    conversation = conversation_items(p, today)
    messages = [i for i in conversation if i["entityType"] == "MSG"]
    items = [profile_item(p, balance, txs, messages), *recurring]
    items += reminder_items(p.user_id, recurring, today, overdue) + txs + conversation
    return UserSeed(p.user_id, items, opening)
