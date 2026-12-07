from __future__ import annotations

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from .. import schemas as s
from ._common import DESTRUCTIVE, READ_ONLY, Runtime, TreatmentRef, guarded


def register(mcp: FastMCP, rt: Runtime) -> None:
    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def get_payment_history(treatment: TreatmentRef) -> s.PaymentHistory:
        """All payments for a treatment with the computed total paid and estimated balance remaining.
        Always use these totals; never add up numbers yourself."""
        with rt.services() as svc:
            return svc.payments.list(treatment)

    @mcp.tool
    @guarded
    def add_payment(
        treatment: TreatmentRef,
        date: Annotated[str, Field(description="Payment date yyyy-MM-dd, or 'today'")],
        amount: Annotated[float, Field(description="Amount paid (positive number, in the default currency)", gt=0)],
        description: Annotated[str | None, Field(description="What it was for, e.g. 'Consultation fee', 'MRI scan', 'Physiotherapy session 3'")] = None,
        method: Annotated[str | None, Field(description="Payment method, e.g. Cash, UPI, Card, Insurance")] = None,
        visit_id: Annotated[int | None, Field(description="Optional id of the visit this payment belongs to")] = None,
        allow_duplicate: Annotated[bool, Field(description="Set true only if the user confirms this is a genuine second identical payment")] = False,
    ) -> s.PaymentResult:
        """Record a payment made for a treatment (bill, consultation fee, medicines, lab...). Returns the updated totals.
        Confirm amount and date with the user before calling."""
        with rt.services() as svc:
            return svc.payments.add(treatment, date, amount, description, method, visit_id, allow_duplicate)

    @mcp.tool
    @guarded
    def update_payment(
        payment_id: Annotated[int, Field(description="Payment id from get_payment_history")],
        date: Annotated[str | None, Field(description="New date yyyy-MM-dd")] = None,
        amount: Annotated[float | None, Field(description="New amount")] = None,
        description: Annotated[str | None, Field(description="New description")] = None,
        method: Annotated[str | None, Field(description="New method")] = None,
    ) -> s.PaymentResult:
        """Correct an existing payment (date, amount, description or method). Only the fields you pass change."""
        with rt.services() as svc:
            return svc.payments.update(payment_id, date, amount, description, method)

    @mcp.tool(annotations=DESTRUCTIVE)
    @guarded
    def delete_payment(payment_id: Annotated[int, Field(description="Payment id")]) -> s.PaymentSummary:
        """Permanently delete a payment. Ask the user to confirm first. Returns the updated totals."""
        with rt.services() as svc:
            return svc.payments.delete(payment_id)
