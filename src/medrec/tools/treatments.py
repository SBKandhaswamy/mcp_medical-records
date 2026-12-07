from __future__ import annotations

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from .. import schemas as s
from ._common import READ_ONLY, Runtime, TreatmentRef, guarded


def register(mcp: FastMCP, rt: Runtime) -> None:
    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def get_current_date() -> str:
        """Get today's date (yyyy-MM-dd) in the user's time zone. Use it to resolve words like 'today' or 'next Friday'."""
        return rt.clock.today().isoformat()

    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def list_treatments(
        status: Annotated[str | None, Field(description="Optional filter: Active, OnHold or Completed")] = None,
    ) -> list[s.TreatmentListItem]:
        """List all treatments with status, next follow-up and total paid. Call this first when you are unsure which treatment the user means."""
        with rt.services() as svc:
            return svc.treatments.list(status)

    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def get_treatment_summary(treatment: TreatmentRef) -> s.TreatmentSummary:
        """Full picture of ONE treatment: status, dates, doctor, payment totals (paid / estimated balance), all visits,
        next and overdue follow-ups, and document list. Best tool for questions like 'what is the status of my knee treatment?'"""
        with rt.services() as svc:
            return svc.treatments.summary(treatment)

    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def get_upcoming_follow_ups(
        within_days: Annotated[int, Field(description="How many days ahead to look (default 60)")] = 60,
    ) -> list[s.FollowUpItem]:
        """Follow-up appointments coming up across all non-completed treatments, soonest first."""
        with rt.services() as svc:
            return svc.treatments.upcoming_follow_ups(within_days)

    @mcp.tool
    @guarded
    def create_treatment(
        name: Annotated[str, Field(description="Short unique name, e.g. 'Knee ligament repair'")],
        condition: Annotated[str | None, Field(description="Medical condition or diagnosis")] = None,
        hospital: Annotated[str | None, Field(description="Hospital or clinic")] = None,
        primary_doctor: Annotated[str | None, Field(description="Main treating doctor")] = None,
        start_date: Annotated[str | None, Field(description="Start date yyyy-MM-dd (defaults to today)")] = None,
        estimated_total_cost: Annotated[float | None, Field(description="Estimated total cost, if known")] = None,
        notes: Annotated[str | None, Field(description="Free-text notes")] = None,
    ) -> s.TreatmentSummary:
        """Create a new treatment record. Confirm the details with the user before calling."""
        with rt.services() as svc:
            return svc.treatments.create(
                name, condition, hospital, primary_doctor, start_date, estimated_total_cost, notes
            )

    @mcp.tool
    @guarded
    def update_treatment(
        treatment: TreatmentRef,
        status: Annotated[str | None, Field(description="New status: Active, OnHold or Completed")] = None,
        end_date: Annotated[str | None, Field(description="End date yyyy-MM-dd (set automatically when marked Completed)")] = None,
        estimated_total_cost: Annotated[float | None, Field(description="New estimated total cost")] = None,
        primary_doctor: Annotated[str | None, Field(description="New primary doctor")] = None,
        hospital: Annotated[str | None, Field(description="New hospital")] = None,
        add_note: Annotated[str | None, Field(description="A note to append (it is date-stamped automatically)")] = None,
    ) -> s.TreatmentSummary:
        """Update a treatment: change status (Active / OnHold / Completed), end date, estimated cost, doctor, hospital,
        or append a dated note. Only the fields you pass are changed."""
        with rt.services() as svc:
            return svc.treatments.update(
                treatment, status, end_date, estimated_total_cost, primary_doctor, hospital, add_note
            )
