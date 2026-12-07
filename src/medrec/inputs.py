"""Parsing/validation of raw values that arrive from the AI client."""
from __future__ import annotations

import datetime as dt
import math
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from typing import TypeVar

from .clock import Clock
from .errors import RecordsError

E = TypeVar("E", bound=Enum)


def required(value: str | None, field: str) -> str:
    if value is None or not value.strip():
        raise RecordsError(f"'{field}' is required.")
    return value.strip()


def optional(value: str | None) -> str | None:
    return value.strip() if value and value.strip() else None


def parse_date(value: str | None, field: str, clock: Clock) -> dt.date:
    v = required(value, field)
    if v.lower() == "today":
        return clock.today()
    if v.lower() == "yesterday":
        return clock.today() - dt.timedelta(days=1)
    try:
        return dt.datetime.strptime(v, "%Y-%m-%d").date()
    except ValueError:
        raise RecordsError(f"'{field}' must be in yyyy-MM-dd format (or 'today'), but got '{value}'.") from None


def parse_optional_date(value: str | None, field: str, clock: Clock) -> dt.date | None:
    return parse_date(value, field, clock) if value and value.strip() else None


def parse_enum(cls: type[E], value: str | None, field: str) -> E:
    lookup = {m.value.lower(): m for m in cls}  # type: ignore[attr-defined]
    key = (value or "").strip().lower()
    if key in lookup:
        return lookup[key]
    allowed = ", ".join(m.value for m in cls)  # type: ignore[attr-defined]
    raise RecordsError(f"'{field}' must be one of: {allowed}. Got '{value}'.")


def to_minor_units(amount: float | int | str, field: str) -> int:
    """Validate a positive money amount and convert it to integer paise/cents (exact arithmetic)."""
    try:
        d = Decimal(str(amount))
    except InvalidOperation:
        raise RecordsError(f"'{field}' is not a valid number.") from None
    if not d.is_finite() or (isinstance(amount, float) and not math.isfinite(amount)):
        raise RecordsError(f"'{field}' is not a valid number.")
    if d <= 0:
        raise RecordsError(f"'{field}' must be greater than zero.")
    return int((d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100).to_integral_value())
