"""Ready-made Vietnamese sentences, so the model copies streaks and amounts.

No pronoun for the user: how to address them comes from the profile. None of these may
contain words reply_filter reads as serious ("thiếu", "hết tiền", "không đủ"...): a
challenge is never bad news, even a lost streak.
"""

from datetime import date

from app.application.challenges import ChallengeView
from app.application.tools import ChallengeDraft
from app.domain.challenge import SpendingItem


def _money(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def _day(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


def item_label(i: SpendingItem) -> str:
    return f"{i.keyword} · khoảng {_money(i.daily_amount)}/ngày"


def draft_label(d: ChallengeDraft) -> str:
    if d.target_days is None or d.saved_if_complete is None:
        return (
            f"{d.title}: mỗi ngày giữ được là tiết kiệm thêm {_money(d.daily_amount)}, "
            "chuỗi càng dài càng tốt"
        )
    return (
        f"{d.title}: mỗi ngày {_money(d.daily_amount)}, "
        f"giữ đủ {d.target_days} ngày sẽ tiết kiệm {_money(d.saved_if_complete)}"
    )


def streak_label(v: ChallengeView) -> str:
    c = v.challenge
    if v.phase == "completed":
        return f"Đã hoàn thành {v.held_days}/{c.target_days} ngày không {c.keyword}"
    if c.target_days is None:
        return f"Chuỗi hiện tại {v.streak} ngày ({c.title})"
    if v.phase == "ended":
        return f"Thử thách đã kết thúc: giữ được {v.held_days}/{c.target_days} ngày"
    return f"Chuỗi hiện tại {v.streak} ngày ({c.title})"


def saved_label(v: ChallengeView) -> str:
    c = v.challenge
    return (
        f"Không {c.keyword} từ {_day(c.start_date)} tới nay, đã tiết kiệm {_money(v.saved_so_far)}"
    )


def remaining_label(v: ChallengeView) -> str:
    c = v.challenge
    if v.phase != "running":
        return f"Chuỗi dài nhất {v.best_streak} ngày"
    if c.target_days is None or v.saved_if_complete is None:
        return (
            f"Mỗi ngày giữ được là thêm {_money(c.daily_amount)} · "
            f"chuỗi dài nhất {v.best_streak} ngày"
        )
    return (
        f"Giữ đủ {c.target_days} ngày sẽ được {_money(v.saved_if_complete)} "
        f"· còn {v.days_left} ngày"
    )
