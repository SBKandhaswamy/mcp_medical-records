from __future__ import annotations

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from .. import schemas as s
from ._common import DESTRUCTIVE, READ_ONLY, Runtime, TreatmentRef, guarded


def register(mcp: FastMCP, rt: Runtime) -> None:
    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def list_visits(treatment: TreatmentRef) -> list[s.VisitOut]:
        """List all doctor visits of a treatment in date order, with their ids."""
        with rt.services() as svc:
            return svc.visits.list(treatment)

    @mcp.tool
    @guarded
    def add_visit(
        treatment: TreatmentRef,
        date: Annotated[str, Field(description="Visit date yyyy-MM-dd, or 'today'")],
        doctor: Annotated[str | None, Field(description="Doctor seen (defaults to the treatment's primary doctor)")] = None,
        summary: Annotated[str | None, Field(description="What happened: diagnosis, advice, prescription changes")] = None,
        next_follow_up: Annotated[str | None, Field(description="Next follow-up date yyyy-MM-dd")] = None,
    ) -> s.VisitOut:
        """Record a doctor visit / consultation, optionally with the next follow-up date."""
        with rt.services() as svc:
            return svc.visits.add(treatment, date, doctor, summary, next_follow_up)

    @mcp.tool
    @guarded
    def update_visit(
        visit_id: Annotated[int, Field(description="Visit id from list_visits or get_treatment_summary")],
        doctor: Annotated[str | None, Field(description="Doctor")] = None,
        summary: Annotated[str | None, Field(description="Summary")] = None,
        next_follow_up: Annotated[str | None, Field(description="New follow-up date yyyy-MM-dd, or 'none' to clear")] = None,
    ) -> s.VisitOut:
        """Edit an existing visit (e.g. reschedule the follow-up). Only the fields you pass change. Pass next_follow_up='none' to clear it."""
        with rt.services() as svc:
            return svc.visits.update(visit_id, doctor, summary, next_follow_up)

    @mcp.tool(annotations=DESTRUCTIVE)
    @guarded
    def delete_visit(visit_id: Annotated[int, Field(description="Visit id")]) -> str:
        """Permanently delete a visit. Ask the user to confirm first."""
        with rt.services() as svc:
            svc.visits.delete(visit_id)
        return f"Visit #{visit_id} deleted."
