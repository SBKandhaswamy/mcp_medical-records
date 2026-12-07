from __future__ import annotations

from sqlalchemy.orm import Session

from ..clock import Clock
from ..config import Settings
from .documents import DocumentService
from .payments import PaymentService
from .treatments import TreatmentService
from .visits import VisitService


class Services:
    """Bundle of services sharing one DB session (one per tool call)."""

    def __init__(self, session: Session, clock: Clock, settings: Settings) -> None:
        self.treatments = TreatmentService(session, clock, settings)
        self.visits = VisitService(session, clock, self.treatments)
        self.payments = PaymentService(session, clock, settings, self.treatments)
        self.documents = DocumentService(session, clock, self.treatments)


__all__ = ["Services"]
