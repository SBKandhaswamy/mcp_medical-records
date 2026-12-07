from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo


class Clock:
    """Today's date in the user's time zone. Replaceable in tests."""

    def __init__(self, timezone: str = "Asia/Kolkata") -> None:
        try:
            self._zone = ZoneInfo(timezone)
        except Exception:
            self._zone = dt.timezone.utc

    def today(self) -> dt.date:
        return dt.datetime.now(self._zone).date()
