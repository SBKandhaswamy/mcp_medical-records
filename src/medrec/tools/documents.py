from __future__ import annotations

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from .. import schemas as s
from ._common import DESTRUCTIVE, READ_ONLY, Runtime, TreatmentRef, guarded


def register(mcp: FastMCP, rt: Runtime) -> None:
    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def list_documents(
        treatment: TreatmentRef,
        type: Annotated[str | None, Field(description="Optional type filter: Prescription, LabReport, Bill, DischargeSummary, Scan, InsuranceClaim, Other")] = None,
    ) -> list[s.DocumentOut]:
        """List documents (prescriptions, lab reports, bills...) saved for a treatment."""
        with rt.services() as svc:
            return svc.documents.list(treatment, type)

    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def get_document(document_id: Annotated[int, Field(description="Document id")]) -> s.DocumentDetail:
        """Read one saved document, including its full extracted text."""
        with rt.services() as svc:
            return svc.documents.get(document_id)

    @mcp.tool(annotations=READ_ONLY)
    @guarded
    def search_documents(
        query: Annotated[str, Field(description="Keywords, e.g. 'MRI knee' or 'amoxicillin'")],
        treatment: Annotated[str | None, Field(description="Optional: limit to one treatment (id or name)")] = None,
        max_results: Annotated[int, Field(description="Max results (default 10, max 25)")] = 10,
    ) -> list[s.DocumentSearchHit]:
        """Keyword search over saved document titles and extracted text (all words must match).
        Use for questions like 'which medicine did the doctor prescribe?' or 'find the MRI report'.
        Returns snippets; call get_document for the full text."""
        with rt.services() as svc:
            return svc.documents.search(query, treatment, max_results)

    @mcp.tool
    @guarded
    def add_document(
        treatment: TreatmentRef,
        title: Annotated[str, Field(description="Short title, e.g. 'MRI report - right knee'")],
        type: Annotated[str, Field(description="One of: Prescription, LabReport, Bill, DischargeSummary, Scan, InsuranceClaim, Other")],
        date: Annotated[str | None, Field(description="Document date yyyy-MM-dd")] = None,
        extracted_text: Annotated[str | None, Field(description="Text extracted from the document")] = None,
        source: Annotated[str | None, Field(description="Where the original file is kept")] = None,
        visit_id: Annotated[int | None, Field(description="Optional visit id this document belongs to")] = None,
    ) -> s.DocumentOut:
        """Save a document record with the text you extracted from the uploaded file/photo. The original file is NOT stored
        by this server; put its location in 'source' (e.g. 'Google Drive: Medical/Knee/mri.pdf'). Include all important
        facts in extracted_text (doctor, dates, medicines, doses, findings, bill line items) so it is searchable later."""
        with rt.services() as svc:
            return svc.documents.add(treatment, title, type, date, extracted_text, source, visit_id)

    @mcp.tool(annotations=DESTRUCTIVE)
    @guarded
    def delete_document(document_id: Annotated[int, Field(description="Document id")]) -> str:
        """Permanently delete a saved document record. Ask the user to confirm first."""
        with rt.services() as svc:
            svc.documents.delete(document_id)
        return f"Document #{document_id} deleted."
