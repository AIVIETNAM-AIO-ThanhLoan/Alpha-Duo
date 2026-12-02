import asyncio
from dataclasses import dataclass
from datetime import date, timedelta

from app.application.challenges import ChallengeView, build_view
from app.application.tools import ChallengeDraft, ToolContext
from app.domain.challenge import (
    SUGGEST_WINDOW_DAYS,
    SpendingItem,
    challenge_title,
    is_running,
    suggest_daily_amount,
    top_spending_items,
)
from app.domain.models import Transaction


@dataclass(frozen=True, slots=True)
class Context:
    today: date
    transactions: list[Transaction]
    view: ChallengeView | None

    @property
    def running(self) -> ChallengeView | None:
        """The challenge still open for check-ins, if any."""
        if self.view and is_running(self.view.challenge, self.today):
            return self.view
        return None


async def load(ctx: ToolContext) -> Context:
    start = ctx.today - timedelta(days=SUGGEST_WINDOW_DAYS)
    transactions, record = await asyncio.gather(
        ctx.finance.list_transactions(start, ctx.today), ctx.finance.latest_challenge()
    )
    view = build_view(record, ctx.today) if record else None
    return Context(ctx.today, transactions, view)


def suggestions(c: Context, limit: int = 5) -> list[SpendingItem]:
    return top_spending_items(c.transactions, c.today, limit)


@dataclass(frozen=True, slots=True)
class Proposal:
    draft: ChallengeDraft | None
    # Why there is no draft: another challenge runs, or no amount to use.
    blocked: bool
    needs_amount: bool
    from_history: bool


def propose(
    c: Context, keyword: str, target_days: int | None, daily_amount: int | None
) -> Proposal:
    """The user's own amount wins; otherwise their average spend on it per spending day."""
    if c.running:
        return Proposal(None, blocked=True, needs_amount=False, from_history=False)
    amount = daily_amount or suggest_daily_amount(c.transactions, keyword, c.today)
    if amount is None:
        return Proposal(None, blocked=False, needs_amount=True, from_history=False)
    total = amount * target_days if target_days else None
    draft = ChallengeDraft(
        challenge_title(keyword, target_days), keyword, target_days, amount, total
    )
    return Proposal(draft, blocked=False, needs_amount=False, from_history=daily_amount is None)
