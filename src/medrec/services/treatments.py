from __future__ import annotations

import datetime as dt

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import inputs, mapping
from .. import schemas as s
from ..clock import Clock
from ..config import Settings
from ..domain import Treatment, TreatmentStatus, Visit
from ..errors import RecordsError


class TreatmentService:
    def __init__(self, session: Session, clock: Clock, settings: Settings) -> None:
        self.db = session
        self.clock = clock
        self.currency = settings.currency

    # ---- lookup ----
    def resolve(self, id_or_name: str) -> Treatment:
        """Find a treatment by numeric id, or by (partial) name/condition. Helpful error if none or several match."""
        key = inputs.required(id_or_name, "treatment")

        if key.isdigit() and (by_id := self.db.get(Treatment, int(key))):
            return by_id

        matches = list(
            self.db.scalars(
                select(Treatment).where(
                    or_(
                        Treatment.name.icontains(key, autoescape=True),
                        Treatment.condition.icontains(key, autoescape=True),
                    )
                )
            )
        )
        if len(matches) == 1:
            return matches[0]
        exact = [m for m in matches if m.name.lower() == key.lower()]
        if len(exact) == 1:
            return exact[0]
        if len(matches) > 1:
            listing = "; ".join(f"#{m.id} {m.name}" for m in matches)
            raise RecordsError(f"'{key}' matches several treatments: {listing}. Use the id.")

        known = [f"#{t.id} {t.name}" for t in self.db.scalars(select(Treatment).order_by(Treatment.id))]
        if not known:
            raise RecordsError("There are no treatments yet. Create one first.")
        raise RecordsError(f"No treatment matches '{key}'. Known treatments: {'; '.join(known)}.")

    # ---- queries ----
    def list(self, status: str | None = None) -> list[s.TreatmentListItem]:
        query = select(Treatment)
        if status and status.strip():
            query = query.where(Treatment.status == inputs.parse_enum(TreatmentStatus, status, "status"))
        treatments = list(self.db.scalars(query))

        order = {TreatmentStatus.Active: 0, TreatmentStatus.OnHold: 1, TreatmentStatus.Completed: 2}
        treatments.sort(key=lambda t: (order[t.status], -t.start_date.toordinal()))
        today = self.clock.today()

        return [
            s.TreatmentListItem(
                id=t.id, name=t.name, status=t.status.value, condition=t.condition,
                primary_doctor=t.primary_doctor, start_date=t.start_date,
                next_follow_up=mapping.next_follow_up(t.visits, today),
                total_paid=mapping.money(sum(p.amount_minor for p in t.payments)),
                currency=self.currency,
            )
            for t in treatments
        ]

    def summary(self, treatment: str) -> s.TreatmentSummary:
        return self._build_summary(self.resolve(treatment))

    def upcoming_follow_ups(self, within_days: int = 60) -> list[s.FollowUpItem]:
        if not 0 <= within_days <= 3650:
            raise RecordsError("'within_days' must be between 0 and 3650.")
        today = self.clock.today()
        end = today + dt.timedelta(days=within_days)

        rows = self.db.execute(
            select(Treatment.id, Treatment.name, Visit.next_follow_up, Visit.doctor)
            .join(Visit, Visit.treatment_id == Treatment.id)
            .where(
                Treatment.status != TreatmentStatus.Completed,
                Visit.next_follow_up.is_not(None),
                Visit.next_follow_up >= today,
                Visit.next_follow_up <= end,
            )
            .order_by(Visit.next_follow_up)
        ).all()

        return [
            s.FollowUpItem(
                treatment_id=r.id, treatment_name=r.name, date=r.next_follow_up,
                days_from_today=(r.next_follow_up - today).days, doctor=r.doctor,
            )
            for r in rows
        ]

    # ---- commands ----
    def create(
        self,
        name: str,
        condition: str | None = None,
        hospital: str | None = None,
        primary_doctor: str | None = None,
        start_date: str | None = None,
        estimated_total_cost: float | None = None,
        notes: str | None = None,
    ) -> s.TreatmentSummary:
        name = inputs.required(name, "name")
        if self.db.scalar(select(Treatment.id).where(func.lower(Treatment.name) == name.lower())):
            raise RecordsError(f"A treatment named '{name}' already exists.")

        t = Treatment(
            name=name,
            condition=inputs.optional(condition),
            hospital=inputs.optional(hospital),
            primary_doctor=inputs.optional(primary_doctor),
            start_date=inputs.parse_optional_date(start_date, "start_date", self.clock) or self.clock.today(),
            estimated_total_cost_minor=(
                None if estimated_total_cost is None
                else inputs.to_minor_units(estimated_total_cost, "estimated_total_cost")
            ),
            notes=inputs.optional(notes),
            status=TreatmentStatus.Active,
        )
        self.db.add(t)
        self.db.flush()
        return self._build_summary(t)

    def update(
        self,
        treatment: str,
        status: str | None = None,
        end_date: str | None = None,
        estimated_total_cost: float | None = None,
        primary_doctor: str | None = None,
        hospital: str | None = None,
        add_note: str | None = None,
    ) -> s.TreatmentSummary:
        t = self.resolve(treatment)

        if status and status.strip():
            t.status = inputs.parse_enum(TreatmentStatus, status, "status")
            if t.status == TreatmentStatus.Completed:
                t.end_date = t.end_date or self.clock.today()
            else:
                t.end_date = None  # reactivated

        if end_date and end_date.strip():
            t.end_date = inputs.parse_date(end_date, "end_date", self.clock)
        if estimated_total_cost is not None:
            t.estimated_total_cost_minor = inputs.to_minor_units(estimated_total_cost, "estimated_total_cost")
        if doctor := inputs.optional(primary_doctor):
            t.primary_doctor = doctor
        if clinic := inputs.optional(hospital):
            t.hospital = clinic
        if note := inputs.optional(add_note):
            stamped = f"[{self.clock.today()}] {note}"
            t.notes = f"{t.notes}\n{stamped}" if t.notes else stamped

        self.db.flush()
        return self._build_summary(t)

    # ---- internals ----
    def _build_summary(self, t: Treatment) -> s.TreatmentSummary:
        today = self.clock.today()
        self.db.refresh(t)  # make sure collections reflect rows flushed in this transaction
        return s.TreatmentSummary(
            id=t.id, name=t.name, status=t.status.value, condition=t.condition, hospital=t.hospital,
            primary_doctor=t.primary_doctor, start_date=t.start_date, end_date=t.end_date,
            payments=mapping.summarize_payments(t, t.payments, self.currency),
            last_visit_date=t.visits[-1].date if t.visits else None,
            next_follow_up=mapping.next_follow_up(t.visits, today),
            overdue_follow_up=mapping.overdue_follow_up(t.visits, today),
            visits=[mapping.visit_out(v) for v in t.visits],
            documents=[mapping.document_out(d) for d in t.documents],
            notes=t.notes,
        )
