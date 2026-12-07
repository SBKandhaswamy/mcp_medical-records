from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

from . import schemas as s
from .domain import MedicalDocument, Payment, Treatment, Visit


def money(minor: int) -> float:
    return round(minor / 100, 2)


def visit_out(v: Visit) -> s.VisitOut:
    return s.VisitOut(id=v.id, date=v.date, doctor=v.doctor, summary=v.summary, next_follow_up=v.next_follow_up)


def payment_out(p: Payment) -> s.PaymentOut:
    return s.PaymentOut(
        id=p.id, date=p.date, amount=money(p.amount_minor), method=p.method,
        description=p.description, visit_id=p.visit_id,
    )


def document_out(d: MedicalDocument) -> s.DocumentOut:
    return s.DocumentOut(
        id=d.id, title=d.title, type=d.type.value, date=d.date, visit_id=d.visit_id,
        source=d.source, has_extracted_text=bool(d.extracted_text and d.extracted_text.strip()),
    )


def summarize_payments(t: Treatment, payments: Sequence[Payment], currency: str) -> s.PaymentSummary:
    """Totals are computed here in code - never left for the AI to add up."""
    total = sum(p.amount_minor for p in payments)
    estimated = t.estimated_total_cost_minor
    return s.PaymentSummary(
        currency=currency,
        total_paid=money(total),
        payment_count=len(payments),
        last_payment_date=max((p.date for p in payments), default=None),
        estimated_total_cost=None if estimated is None else money(estimated),
        estimated_balance_remaining=None if estimated is None else money(estimated - total),
    )


def next_follow_up(visits: Sequence[Visit], today: dt.date) -> dt.date | None:
    """Earliest follow-up date that is today or later."""
    return min((v.next_follow_up for v in visits if v.next_follow_up and v.next_follow_up >= today), default=None)


def overdue_follow_up(visits: Sequence[Visit], today: dt.date) -> dt.date | None:
    """Latest follow-up date in the past with no later visit recorded."""
    return max(
        (
            v.next_follow_up
            for v in visits
            if v.next_follow_up and v.next_follow_up < today and not any(o.date >= v.next_follow_up for o in visits)
        ),
        default=None,
    )
