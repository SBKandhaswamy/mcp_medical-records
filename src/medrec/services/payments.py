from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import inputs, mapping
from .. import schemas as s
from ..clock import Clock
from ..config import Settings
from ..domain import Payment, Treatment, Visit
from ..errors import RecordsError
from .treatments import TreatmentService


class PaymentService:
    def __init__(self, session: Session, clock: Clock, settings: Settings, treatments: TreatmentService) -> None:
        self.db = session
        self.clock = clock
        self.currency = settings.currency
        self.treatments = treatments

    def list(self, treatment: str) -> s.PaymentHistory:
        t = self.treatments.resolve(treatment)
        payments = self._payments(t.id)
        return s.PaymentHistory(
            treatment_id=t.id,
            treatment_name=t.name,
            payments=[mapping.payment_out(p) for p in payments],
            summary=mapping.summarize_payments(t, payments, self.currency),
        )

    def add(
        self,
        treatment: str,
        date: str,
        amount: float,
        description: str | None = None,
        method: str | None = None,
        visit_id: int | None = None,
        allow_duplicate: bool = False,
    ) -> s.PaymentResult:
        t = self.treatments.resolve(treatment)
        pay_date = inputs.parse_date(date, "date", self.clock)
        minor = inputs.to_minor_units(amount, "amount")
        desc = inputs.optional(description)

        if visit_id is not None:
            ok = self.db.scalar(select(Visit.id).where(Visit.id == visit_id, Visit.treatment_id == t.id))
            if ok is None:
                raise RecordsError(f"Visit #{visit_id} does not belong to treatment '{t.name}'.")

        if not allow_duplicate:
            same_day = self.db.scalars(
                select(Payment).where(Payment.treatment_id == t.id, Payment.date == pay_date)
            )
            for p in same_day:
                if p.amount_minor == minor and (p.description or "").lower() == (desc or "").lower():
                    raise RecordsError(
                        f"A payment of {mapping.money(minor)} on {pay_date} with the same description already "
                        f"exists (#{p.id}). If this is really a second payment, call again with allow_duplicate=true."
                    )

        payment = Payment(
            treatment_id=t.id, visit_id=visit_id, date=pay_date, amount_minor=minor,
            description=desc, method=inputs.optional(method),
        )
        self.db.add(payment)
        self.db.flush()
        return s.PaymentResult(payment=mapping.payment_out(payment), summary=self._summary_for(t))

    def update(
        self,
        payment_id: int,
        date: str | None = None,
        amount: float | None = None,
        description: str | None = None,
        method: str | None = None,
    ) -> s.PaymentResult:
        p = self._get(payment_id)
        if date and date.strip():
            p.date = inputs.parse_date(date, "date", self.clock)
        if amount is not None:
            p.amount_minor = inputs.to_minor_units(amount, "amount")
        if d := inputs.optional(description):
            p.description = d
        if m := inputs.optional(method):
            p.method = m
        self.db.flush()
        t = self.db.get(Treatment, p.treatment_id)
        return s.PaymentResult(payment=mapping.payment_out(p), summary=self._summary_for(t))

    def delete(self, payment_id: int) -> s.PaymentSummary:
        p = self._get(payment_id)
        t = self.db.get(Treatment, p.treatment_id)
        self.db.delete(p)
        self.db.flush()
        return self._summary_for(t)

    # ---- internals ----
    def _get(self, payment_id: int) -> Payment:
        p = self.db.get(Payment, payment_id)
        if p is None:
            raise RecordsError(f"Payment #{payment_id} not found.")
        return p

    def _payments(self, treatment_id: int) -> list[Payment]:
        return list(
            self.db.scalars(
                select(Payment).where(Payment.treatment_id == treatment_id).order_by(Payment.date, Payment.id)
            )
        )

    def _summary_for(self, t: Treatment) -> s.PaymentSummary:
        return mapping.summarize_payments(t, self._payments(t.id), self.currency)
