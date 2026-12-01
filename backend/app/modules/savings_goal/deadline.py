"""Turn what the user said about the deadline into a date. Pure functions.

The model does not know today's date, so it passes the user's words ("31/12", "trong 30
ngày", "cuối tháng") and code works out the date from ToolContext.today.
"""

import calendar
import re
from datetime import date, timedelta
from typing import Literal

EndOf = Literal["this_month", "next_month", "this_year"]

_DAY_MONTH = re.compile(r"^\s*(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}))?\s*$")


class DeadlineError(ValueError):
    """The deadline text is not a date we can read."""


def _month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def end_of(which: EndOf, today: date) -> date:
    if which == "this_month":
        return _month_end(today.year, today.month)
    if which == "next_month":
        year, month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        return _month_end(year, month)
    return date(today.year, 12, 31)


def parse_deadline(text: str, today: date) -> date:
    """'2026-12-31', '31/12/2026', or '31/12' (the next 31/12 after today)."""
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        pass
    m = _DAY_MONTH.match(text)
    if not m:
        raise DeadlineError(f"cannot read deadline {text!r}; use dd/mm, dd/mm/yyyy or YYYY-MM-DD")
    day, month = int(m[1]), int(m[2])
    try:
        if m[3]:
            return date(int(m[3]), month, day)
        candidate = date(today.year, month, day)
        return candidate if candidate > today else date(today.year + 1, month, day)
    except ValueError as exc:
        raise DeadlineError(f"{text!r} is not a real date") from exc


def resolve_deadline(
    today: date, deadline: str | None, within_days: int | None, by_end_of: EndOf | None
) -> date:
    if deadline is not None:
        return parse_deadline(deadline, today)
    if within_days is not None:
        return today + timedelta(days=within_days)
    if by_end_of is not None:
        return end_of(by_end_of, today)
    raise DeadlineError("give exactly one of deadline, withinDays, byEndOf")
