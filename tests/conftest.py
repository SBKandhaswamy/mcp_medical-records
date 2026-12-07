from __future__ import annotations

import datetime as dt

import pytest

from medrec.clock import Clock
from medrec.config import Settings
from medrec.db import Database
from medrec.services import Services


class FixedClock(Clock):
    def __init__(self, today: dt.date) -> None:
        super().__init__("UTC")
        self._today = today

    def today(self) -> dt.date:
        return self._today


TODAY = dt.date(2026, 12, 7)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(db_url=f"sqlite:///{tmp_path}/test.db")


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(TODAY)


@pytest.fixture
def db(settings) -> Database:
    return Database(settings)


@pytest.fixture
def svc(db, clock, settings):
    """A Services bundle on a fresh database; commits when the test ends."""
    with db.session() as session:
        yield Services(session, clock, settings)
