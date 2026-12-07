"""Typed responses. FastMCP turns these into the tool output schema the AI client sees."""
from __future__ import annotations

import datetime as dt

from pydantic import BaseModel


class VisitOut(BaseModel):
    id: int
    date: dt.date
    doctor: str | None
    summary: str | None
    next_follow_up: dt.date | None


class PaymentOut(BaseModel):
    id: int
    date: dt.date
    amount: float
    method: str | None
    description: str | None
    visit_id: int | None


class DocumentOut(BaseModel):
    id: int
    title: str
    type: str
    date: dt.date | None
    visit_id: int | None
    source: str | None
    has_extracted_text: bool


class DocumentDetail(BaseModel):
    id: int
    treatment_id: int
    title: str
    type: str
    date: dt.date | None
    visit_id: int | None
    source: str | None
    extracted_text: str | None


class DocumentSearchHit(BaseModel):
    document_id: int
    treatment_id: int
    treatment_name: str
    title: str
    type: str
    date: dt.date | None
    snippet: str


class PaymentSummary(BaseModel):
    currency: str
    total_paid: float
    payment_count: int
    last_payment_date: dt.date | None
    estimated_total_cost: float | None
    estimated_balance_remaining: float | None


class PaymentHistory(BaseModel):
    treatment_id: int
    treatment_name: str
    payments: list[PaymentOut]
    summary: PaymentSummary


class PaymentResult(BaseModel):
    payment: PaymentOut
    summary: PaymentSummary


class TreatmentListItem(BaseModel):
    id: int
    name: str
    status: str
    condition: str | None
    primary_doctor: str | None
    start_date: dt.date
    next_follow_up: dt.date | None
    total_paid: float
    currency: str


class TreatmentSummary(BaseModel):
    id: int
    name: str
    status: str
    condition: str | None
    hospital: str | None
    primary_doctor: str | None
    start_date: dt.date
    end_date: dt.date | None
    payments: PaymentSummary
    last_visit_date: dt.date | None
    next_follow_up: dt.date | None
    overdue_follow_up: dt.date | None
    visits: list[VisitOut]
    documents: list[DocumentOut]
    notes: str | None


class FollowUpItem(BaseModel):
    treatment_id: int
    treatment_name: str
    date: dt.date
    days_from_today: int
    doctor: str | None
