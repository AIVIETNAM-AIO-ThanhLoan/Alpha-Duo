"""Ready-made Vietnamese sentences, so the model copies amounts and dates."""

from datetime import date

from app.modules.savings_goal.plan import COMFORT_PERCENT, GoalStatus, SavingsPlan


def money(amount: int) -> str:
    return f"{abs(amount):,}".replace(",", ".") + "đ"


def day(d: date, today: date) -> str:
    short = f"{d.day:02d}/{d.month:02d}"
    return short if d.year == today.year else f"{short}/{d.year}"


_VERDICT = {
    GoalStatus.FEASIBLE: "Mục tiêu này làm được",
    GoalStatus.HARD: "Mục tiêu này khá khó, phải giữ chi tiêu rất chặt",
    GoalStatus.UNREALISTIC: "Mục tiêu này khó thực hiện",
}


def plan_label(p: SavingsPlan, today: date) -> str:
    if p.status is GoalStatus.INVALID_AMOUNT:
        return "Số tiền muốn để dành phải lớn hơn 0đ, hãy cho biết một số tiền cụ thể"
    if p.status is GoalStatus.DEADLINE_PASSED:
        return (
            f"Hạn {day(p.deadline, today)} đã qua hoặc là hôm nay ({day(today, today)}), "
            "hãy chọn một ngày sau hôm nay"
        )
    if p.status is GoalStatus.NO_SPENDING_DATA:
        return (
            "Chưa có khoản chi nào trong 28 ngày qua nên chưa tính được mỗi ngày cần bớt bao nhiêu"
        )
    head = (
        f"Để dành {money(p.amount)} trước {day(p.deadline, today)} (còn {p.days_left} ngày): "
        f"mỗi ngày bớt {money(p.daily_cut)}"
    )
    if p.daily_cut >= p.daily_variable:
        body = f", nhiều hơn cả mức tiêu hằng ngày hiện nay ({money(p.daily_variable)})"
    else:
        body = (
            f", khoảng {p.cut_percent}% mức tiêu hằng ngày hiện nay ({money(p.daily_variable)}), "
            f"tức mỗi ngày chỉ tiêu tối đa {money(p.max_daily_spend)}"
        )
    return f"{head}{body}. {_VERDICT[p.status]}"


def suggestion_label(p: SavingsPlan, today: date) -> str | None:
    if p.suggested_deadline is None or p.achievable_amount is None:
        return None
    return (
        f"Gợi ý: nếu mỗi ngày chỉ bớt {money(p.comfort_cut)} (khoảng {COMFORT_PERCENT}%) "
        f"thì lùi hạn tới {day(p.suggested_deadline, today)}, hoặc giảm mục tiêu còn "
        f"{money(p.achievable_amount)} trước {day(p.deadline, today)}"
    )


def payday_warning(run_out_date: date | None, next_payday: date, today: date) -> str | None:
    if run_out_date is None:
        return None
    return (
        f"Lưu ý: với mức tiêu hiện nay, dự kiến hết tiền ngày {day(run_out_date, today)}, "
        f"trước ngày lương {day(next_payday, today)}; nên lo đủ tiêu tới lương trước"
    )
