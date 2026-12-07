from __future__ import annotations

import functools
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any, TypeVar

from fastmcp.exceptions import ToolError
from pydantic import Field

from ..clock import Clock
from ..config import Settings
from ..db import Database
from ..errors import RecordsError
from ..services import Services

F = TypeVar("F", bound=Callable[..., Any])

READ_ONLY = {"readOnlyHint": True}
DESTRUCTIVE = {"destructiveHint": True}

# Reusable parameter descriptions: this text is what the AI client reads to decide how to call a tool.
TreatmentRef = Annotated[str, Field(description="Treatment id, or part of its name/condition, e.g. 'knee' or '2'")]


class Runtime:
    """Everything a tool needs. One DB session (= one transaction) per tool call."""

    def __init__(self, db: Database, clock: Clock, settings: Settings) -> None:
        self.db, self.clock, self.settings = db, clock, settings

    @contextmanager
    def services(self) -> Iterator[Services]:
        with self.db.session() as session:
            yield Services(session, self.clock, self.settings)


def guarded(fn: F) -> F:
    """Turn expected business errors into MCP tool errors whose message the AI client can read and act on."""

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except RecordsError as e:
            raise ToolError(str(e)) from None

    return wrapper  # type: ignore[return-value]
