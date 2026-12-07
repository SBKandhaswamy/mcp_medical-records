from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import inputs, mapping
from .. import schemas as s
from ..clock import Clock
from ..domain import Visit
from ..errors import RecordsError
from .treatments import TreatmentService


class VisitService:
    def __init__(self, session: Session, clock: Clock, treatments: TreatmentService) -> None:
        self.db = session
        self.clock = clock
        self.treatments = treatments

    def list(self, treatment: str) -> list[s.VisitOut]:
        t = self.treatments.resolve(treatment)
        visits = self.db.scalars(
            select(Visit).where(Visit.treatment_id == t.id).order_by(Visit.date, Visit.id)
        )
        return [mapping.visit_out(v) for v in visits]

    def add(
        self,
        treatment: str,
        date: str,
        doctor: str | None = None,
        summary: str | None = None,
        next_follow_up: str | None = None,
    ) -> s.VisitOut:
        t = self.treatments.resolve(treatment)
        visit_date = inputs.parse_date(date, "date", self.clock)
        follow_up = inputs.parse_optional_date(next_follow_up, "next_follow_up", self.clock)
        if follow_up and follow_up < visit_date:
            raise RecordsError("'next_follow_up' cannot be earlier than the visit date.")

        doc = inputs.optional(doctor) or t.primary_doctor
        text = inputs.optional(summary)

        duplicate = self.db.scalar(
            select(Visit).where(
                Visit.treatment_id == t.id,
                Visit.date == visit_date,
                Visit.doctor.is_(doc) if doc is None else Visit.doctor == doc,
                Visit.summary.is_(text) if text is None else Visit.summary == text,
            )
        )
        if duplicate:
            raise RecordsError(
                f"This visit looks like a duplicate of visit #{duplicate.id}. Use update_visit to change it."
            )

        visit = Visit(
            treatment_id=t.id, date=visit_date, doctor=doc, summary=text, next_follow_up=follow_up
        )
        self.db.add(visit)
        self.db.flush()
        return mapping.visit_out(visit)

    def update(
        self,
        visit_id: int,
        doctor: str | None = None,
        summary: str | None = None,
        next_follow_up: str | None = None,
    ) -> s.VisitOut:
        visit = self._get(visit_id)
        if d := inputs.optional(doctor):
            visit.doctor = d
        if text := inputs.optional(summary):
            visit.summary = text

        if next_follow_up and next_follow_up.strip():
            if next_follow_up.strip().lower() == "none":
                visit.next_follow_up = None
            else:
                f = inputs.parse_date(next_follow_up, "next_follow_up", self.clock)
                if f < visit.date:
                    raise RecordsError("'next_follow_up' cannot be earlier than the visit date.")
                visit.next_follow_up = f

        self.db.flush()
        return mapping.visit_out(visit)

    def delete(self, visit_id: int) -> None:
        self.db.delete(self._get(visit_id))
        self.db.flush()

    def _get(self, visit_id: int) -> Visit:
        visit = self.db.get(Visit, visit_id)
        if visit is None:
            raise RecordsError(f"Visit #{visit_id} not found.")
        return visit
