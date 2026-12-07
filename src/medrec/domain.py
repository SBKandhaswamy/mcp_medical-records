"""Entities (SQLAlchemy models). Money is stored as integer minor units (paise/cents) to stay exact."""
from __future__ import annotations

import datetime as dt
import enum

from sqlalchemy import Enum, ForeignKey, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class TreatmentStatus(str, enum.Enum):
    Active = "Active"
    OnHold = "OnHold"
    Completed = "Completed"


class DocumentType(str, enum.Enum):
    Prescription = "Prescription"
    LabReport = "LabReport"
    Bill = "Bill"
    DischargeSummary = "DischargeSummary"
    Scan = "Scan"
    InsuranceClaim = "InsuranceClaim"
    Other = "Other"


class Base(DeclarativeBase):
    pass


class Treatment(Base):
    __tablename__ = "treatments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    condition: Mapped[str | None] = mapped_column(String(300))
    hospital: Mapped[str | None] = mapped_column(String(200))
    primary_doctor: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[TreatmentStatus] = mapped_column(
        Enum(TreatmentStatus, native_enum=False, length=20), default=TreatmentStatus.Active
    )
    start_date: Mapped[dt.date]
    end_date: Mapped[dt.date | None]
    estimated_total_cost_minor: Mapped[int | None]
    notes: Mapped[str | None] = mapped_column(Text)

    visits: Mapped[list[Visit]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="(Visit.date, Visit.id)"
    )
    payments: Mapped[list[Payment]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="(Payment.date, Payment.id)"
    )
    documents: Mapped[list[MedicalDocument]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="MedicalDocument.id"
    )


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (Index("ix_visits_treatment_date", "treatment_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    treatment_id: Mapped[int] = mapped_column(ForeignKey("treatments.id", ondelete="CASCADE"))
    date: Mapped[dt.date]
    doctor: Mapped[str | None] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text)
    next_follow_up: Mapped[dt.date | None]


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (Index("ix_payments_treatment_date", "treatment_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    treatment_id: Mapped[int] = mapped_column(ForeignKey("treatments.id", ondelete="CASCADE"))
    visit_id: Mapped[int | None] = mapped_column(ForeignKey("visits.id", ondelete="SET NULL"))
    date: Mapped[dt.date]
    amount_minor: Mapped[int]
    method: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(500))


class MedicalDocument(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    treatment_id: Mapped[int] = mapped_column(ForeignKey("treatments.id", ondelete="CASCADE"))
    visit_id: Mapped[int | None] = mapped_column(ForeignKey("visits.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(300))
    type: Mapped[DocumentType] = mapped_column(
        Enum(DocumentType, native_enum=False, length=30), default=DocumentType.Other
    )
    date: Mapped[dt.date | None]
    # Text extracted from the original by the AI client. Used for search.
    extracted_text: Mapped[str | None] = mapped_column(Text)
    # Where the original file lives, e.g. "Google Drive: Medical/Knee/mri.pdf".
    source: Mapped[str | None] = mapped_column(String(500))
