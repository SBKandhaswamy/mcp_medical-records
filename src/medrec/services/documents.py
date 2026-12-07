from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import inputs, mapping
from .. import schemas as s
from ..clock import Clock
from ..domain import DocumentType, MedicalDocument, Treatment, Visit
from ..errors import RecordsError
from .treatments import TreatmentService

MAX_TEXT_LENGTH = 100_000


class DocumentService:
    def __init__(self, session: Session, clock: Clock, treatments: TreatmentService) -> None:
        self.db = session
        self.clock = clock
        self.treatments = treatments

    def list(self, treatment: str, type: str | None = None) -> list[s.DocumentOut]:
        t = self.treatments.resolve(treatment)
        query = select(MedicalDocument).where(MedicalDocument.treatment_id == t.id)
        if type and type.strip():
            query = query.where(MedicalDocument.type == inputs.parse_enum(DocumentType, type, "type"))
        docs = self.db.scalars(query.order_by(MedicalDocument.date, MedicalDocument.id))
        return [mapping.document_out(d) for d in docs]

    def get(self, document_id: int) -> s.DocumentDetail:
        d = self._get(document_id)
        return s.DocumentDetail(
            id=d.id, treatment_id=d.treatment_id, title=d.title, type=d.type.value, date=d.date,
            visit_id=d.visit_id, source=d.source, extracted_text=d.extracted_text,
        )

    def search(self, query: str, treatment: str | None = None, max_results: int = 10) -> list[s.DocumentSearchHit]:
        terms = list(dict.fromkeys(inputs.required(query, "query").lower().split()))
        max_results = max(1, min(max_results, 25))

        stmt = select(MedicalDocument)
        if treatment and treatment.strip():
            stmt = stmt.where(MedicalDocument.treatment_id == self.treatments.resolve(treatment).id)

        # All terms must appear in the title or the extracted text.
        for term in terms:
            stmt = stmt.where(
                or_(
                    MedicalDocument.title.icontains(term, autoescape=True),
                    MedicalDocument.extracted_text.icontains(term, autoescape=True),
                )
            )
        docs = list(self.db.scalars(stmt.order_by(MedicalDocument.date.desc()).limit(max_results)))
        names = dict(self.db.execute(select(Treatment.id, Treatment.name)).all())

        return [
            s.DocumentSearchHit(
                document_id=d.id, treatment_id=d.treatment_id, treatment_name=names.get(d.treatment_id, "?"),
                title=d.title, type=d.type.value, date=d.date, snippet=_snippet(d, terms),
            )
            for d in docs
        ]

    def add(
        self,
        treatment: str,
        title: str,
        type: str,
        date: str | None = None,
        extracted_text: str | None = None,
        source: str | None = None,
        visit_id: int | None = None,
    ) -> s.DocumentOut:
        t = self.treatments.resolve(treatment)

        if visit_id is not None:
            ok = self.db.scalar(select(Visit.id).where(Visit.id == visit_id, Visit.treatment_id == t.id))
            if ok is None:
                raise RecordsError(f"Visit #{visit_id} does not belong to treatment '{t.name}'.")

        text = inputs.optional(extracted_text)
        if text and len(text) > MAX_TEXT_LENGTH:
            raise RecordsError(
                f"'extracted_text' is too long ({len(text)} chars, max {MAX_TEXT_LENGTH}). Store a condensed version."
            )

        doc = MedicalDocument(
            treatment_id=t.id,
            visit_id=visit_id,
            title=inputs.required(title, "title"),
            type=inputs.parse_enum(DocumentType, type, "type"),
            date=inputs.parse_optional_date(date, "date", self.clock),
            extracted_text=text,
            source=inputs.optional(source),
        )
        self.db.add(doc)
        self.db.flush()
        return mapping.document_out(doc)

    def delete(self, document_id: int) -> None:
        self.db.delete(self._get(document_id))
        self.db.flush()

    def _get(self, document_id: int) -> MedicalDocument:
        d = self.db.get(MedicalDocument, document_id)
        if d is None:
            raise RecordsError(f"Document #{document_id} not found.")
        return d


def _snippet(d: MedicalDocument, terms: list[str]) -> str:
    text = d.extracted_text
    if not text:
        return d.title
    lowered = text.lower()
    for term in terms:
        i = lowered.find(term)
        if i < 0:
            continue
        start, end = max(0, i - 80), min(len(text), i + len(term) + 80)
        piece = " ".join(text[start:end].split())
        return ("…" if start > 0 else "") + piece + ("…" if end < len(text) else "")
    flat = " ".join(text.split())
    return flat if len(flat) <= 160 else flat[:160] + "…"
