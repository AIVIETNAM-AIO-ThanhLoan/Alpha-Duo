from datetime import date, datetime

from app.domain.models import VN_TZ


class VietnamClock:
    """Lambda runs on UTC; every "today" in this app is the date in Vietnam."""

    def __init__(self, today_override: date | None = None) -> None:
        self._override = today_override

    def now(self) -> datetime:
        return datetime.now(VN_TZ)

    def today(self) -> date:
        return self._override or self.now().date()
