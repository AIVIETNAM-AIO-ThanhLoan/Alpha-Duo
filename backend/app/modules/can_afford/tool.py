from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, StrictInt
from pydantic.alias_generators import to_camel

from app.application.tools import Risk, ToolContext
from app.modules.can_afford.handler import PurchaseCheck, check_purchase
from app.modules.can_afford.labels import payday_label, today_label, verdict_label

# One billion dong: far above any single purchase a user of this app asks about.
MAX_PRICE = 1_000_000_000


class CanAffordInput(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, validate_by_name=True)

    price: StrictInt = Field(
        ge=1,
        le=MAX_PRICE,
        description="Price of the one-time purchase in whole dong (VND), as the user said it: "
        "'800k' -> 800000, '1tr2' -> 1200000, '1,5 triệu' -> 1500000. Required; never a "
        "balance, an income or a daily amount.",
    )


class CanAffordOutput(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    today: date = Field(description="The date everything is computed for.")
    price: int = Field(description="The purchase price checked (dong).")
    balance_now: int = Field(description="Current balance before buying (dong).")
    can_pay_now: bool = Field(description="True when the balance covers the price today.")
    enough_before: bool = Field(description="True when money lasts to payday without buying.")
    enough_after: bool = Field(description="True when money still lasts to payday after buying.")
    next_payday: date = Field(description="Next payday (ISO date).")
    left_at_payday_after: int = Field(
        description="Balance at payday after buying, before salary (dong); negative = short."
    )
    broke_date_after: date | None = Field(
        description="Day the money runs out after buying, or null if it lasts until payday."
    )
    safe_daily_spend_after: int = Field(
        description="Most to spend per day until payday after buying (dong); 0 = nothing extra."
    )
    left_today_after: int = Field(
        description="What is left to spend today after buying (dong), never below 0."
    )
    verdict_label: str = Field(
        description="Vietnamese sentence: can the user buy it and still last to payday. "
        "Copy verbatim as the first sentence."
    )
    payday_label: str = Field(
        description="Vietnamese sentence: what is left or missing at payday after buying. "
        "Copy verbatim."
    )
    today_label: str = Field(
        description="Vietnamese sentence: what is left to spend today and per day after "
        "buying. Copy verbatim."
    )

    @classmethod
    def from_check(cls, today: date, c: PurchaseCheck) -> Self:
        return cls(
            today=today,
            price=c.price,
            balance_now=c.before.balance,
            can_pay_now=c.can_pay_now,
            enough_before=c.before.enough,
            enough_after=c.after.enough,
            next_payday=c.after.next_payday,
            left_at_payday_after=c.after.shortfall_at_payday,
            broke_date_after=c.after.run_out_date,
            safe_daily_spend_after=c.allowance_after.safe_daily_spend,
            left_today_after=c.today_after.left_today,
            verdict_label=verdict_label(c),
            payday_label=payday_label(c),
            today_label=today_label(c),
        )


class CanAffordTool:
    name: str = "can_afford"
    version: str = "1.0.0"
    description: str = (
        "Check whether the user can buy one thing now and still have money until payday. "
        "Call it when the user names a one-time purchase with a price: 'mua tai nghe 800k "
        "được không', 'có nên mua giày 1tr2 không', 'đủ tiền mua điện thoại 5 triệu ko'. "
        "Pass only the price in whole dong. If the user gives no price, ask for it and do "
        "not call. Do NOT use it for the balance, payday or when money runs out with no "
        "purchase (use runway), or for fixed bills (use recurring_expenses). Nothing is "
        "bought or recorded: never say the purchase was made or saved. "
        "Answer with verdictLabel first, then paydayLabel and todayLabel as the question "
        "needs; copy them word for word, changing nothing except adding ** around an amount. "
        "Never compute amounts or dates yourself. When enoughAfter is false, do not joke: "
        "suggest waiting until payday or a cheaper option."
    )
    input_model: type[CanAffordInput] = CanAffordInput
    output_model: type[CanAffordOutput] = CanAffordOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: CanAffordInput) -> CanAffordOutput:
        return CanAffordOutput.from_check(ctx.today, await check_purchase(ctx, data.price))


TOOL = CanAffordTool()
