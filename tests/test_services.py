from __future__ import annotations

import datetime as dt

import pytest

from medrec.errors import RecordsError

D = dt.date


def make_knee(svc):
    return svc.treatments.create(
        "Knee ligament repair", condition="ACL tear", primary_doctor="Dr. Ravi",
        start_date="2026-09-01", estimated_total_cost=60000,
    )


# ---------- treatments ----------
def test_create_and_resolve_by_partial_name(svc):
    t = make_knee(svc)
    assert t.status == "Active" and t.payments.estimated_total_cost == 60000.0
    assert svc.treatments.resolve("knee").id == t.id
    assert svc.treatments.resolve("acl").id == t.id          # matches condition
    assert svc.treatments.resolve(str(t.id)).id == t.id      # matches id


def test_duplicate_treatment_name_rejected(svc):
    make_knee(svc)
    with pytest.raises(RecordsError, match="already exists"):
        svc.treatments.create("KNEE LIGAMENT REPAIR")


def test_resolve_errors_are_helpful(svc):
    with pytest.raises(RecordsError, match="no treatments yet"):
        svc.treatments.resolve("anything")
    make_knee(svc)
    svc.treatments.create("Knee physiotherapy")
    with pytest.raises(RecordsError, match="matches several"):
        svc.treatments.resolve("knee")
    with pytest.raises(RecordsError, match="Known treatments"):
        svc.treatments.resolve("dental")


def test_complete_sets_end_date_and_reactivate_clears_it(svc):
    make_knee(svc)
    done = svc.treatments.update("knee", status="completed")
    assert done.status == "Completed" and done.end_date == D(2026, 12, 7)
    again = svc.treatments.update("knee", status="Active")
    assert again.end_date is None
    with pytest.raises(RecordsError, match="must be one of"):
        svc.treatments.update("knee", status="finished")


def test_notes_are_appended_with_date(svc):
    make_knee(svc)
    svc.treatments.update("knee", add_note="Started physio")
    t = svc.treatments.update("knee", add_note="Pain reduced")
    assert t.notes == "[2026-12-07] Started physio\n[2026-12-07] Pain reduced"


def test_list_orders_active_first_and_filters(svc):
    make_knee(svc)
    svc.treatments.create("Dental root canal")
    svc.treatments.update("dental", status="Completed")
    names = [t.name for t in svc.treatments.list()]
    assert names == ["Knee ligament repair", "Dental root canal"]
    assert [t.name for t in svc.treatments.list("completed")] == ["Dental root canal"]


# ---------- visits & follow-ups ----------
def test_visit_defaults_doctor_and_follow_up_validation(svc):
    make_knee(svc)
    v = svc.visits.add("knee", "2026-11-01", summary="Review", next_follow_up="2026-11-20")
    assert v.doctor == "Dr. Ravi"
    with pytest.raises(RecordsError, match="earlier than the visit date"):
        svc.visits.add("knee", "2026-11-10", next_follow_up="2026-11-01")
    with pytest.raises(RecordsError, match="yyyy-MM-dd"):
        svc.visits.add("knee", "01/11/2026")


def test_duplicate_visit_rejected(svc):
    make_knee(svc)
    svc.visits.add("knee", "2026-11-01", summary="Review")
    with pytest.raises(RecordsError, match="duplicate"):
        svc.visits.add("knee", "2026-11-01", summary="Review")


def test_next_and_overdue_follow_up(svc):
    make_knee(svc)
    svc.visits.add("knee", "2026-10-01", summary="a", next_follow_up="2026-10-15")   # overdue (no visit after)
    s1 = svc.treatments.summary("knee")
    assert s1.overdue_follow_up == D(2026, 10, 15) and s1.next_follow_up is None

    svc.visits.add("knee", "2026-10-16", summary="b", next_follow_up="2026-12-20")   # attended + new upcoming
    s2 = svc.treatments.summary("knee")
    assert s2.overdue_follow_up is None
    assert s2.next_follow_up == D(2026, 12, 20) and s2.last_visit_date == D(2026, 10, 16)


def test_upcoming_follow_ups_window_and_completed_excluded(svc):
    make_knee(svc)
    svc.treatments.create("Dental")
    svc.visits.add("knee", "2026-12-01", summary="x", next_follow_up="2026-12-10")
    svc.visits.add("dental", "2026-12-01", summary="y", next_follow_up="2027-06-01")
    items = svc.treatments.upcoming_follow_ups(30)
    assert [(i.treatment_name, i.days_from_today) for i in items] == [("Knee ligament repair", 3)]
    svc.treatments.update("knee", status="Completed")
    assert svc.treatments.upcoming_follow_ups(30) == []


def test_update_visit_can_clear_follow_up(svc):
    make_knee(svc)
    v = svc.visits.add("knee", "2026-11-01", summary="a", next_follow_up="2026-11-20")
    assert svc.visits.update(v.id, next_follow_up="none").next_follow_up is None
    with pytest.raises(RecordsError, match="not found"):
        svc.visits.update(999, doctor="x")


# ---------- payments ----------
def test_payment_totals_are_exact(svc):
    make_knee(svc)
    for amt in (0.1, 0.2, 1499.7):   # float-trap amounts
        svc.payments.add("knee", "2026-11-01", amt, description=f"p{amt}")
    h = svc.payments.list("knee")
    assert h.summary.total_paid == 1500.0
    assert h.summary.estimated_balance_remaining == 58500.0
    assert h.summary.payment_count == 3


def test_payment_validation_and_duplicate_guard(svc):
    make_knee(svc)
    with pytest.raises(RecordsError, match="greater than zero"):
        svc.payments.add("knee", "2026-11-01", 0)
    svc.payments.add("knee", "2026-11-01", 1500, description="Consultation")
    with pytest.raises(RecordsError, match="allow_duplicate"):
        svc.payments.add("knee", "2026-11-01", 1500, description="consultation")
    again = svc.payments.add("knee", "2026-11-01", 1500, description="Consultation", allow_duplicate=True)
    assert again.summary.total_paid == 3000.0


def test_payment_linked_visit_must_belong_to_treatment(svc):
    make_knee(svc)
    svc.treatments.create("Dental")
    v = svc.visits.add("dental", "2026-11-01", summary="x")
    with pytest.raises(RecordsError, match="does not belong"):
        svc.payments.add("knee", "2026-11-01", 100, visit_id=v.id)


def test_update_and_delete_payment_return_new_totals(svc):
    make_knee(svc)
    p = svc.payments.add("knee", "2026-11-01", 1000, description="a").payment
    assert svc.payments.update(p.id, amount=1200).summary.total_paid == 1200.0
    assert svc.payments.delete(p.id).total_paid == 0.0


def test_deleting_visit_keeps_payment_but_unlinks_it(svc, db, clock, settings):
    make_knee(svc)
    v = svc.visits.add("knee", "2026-11-01", summary="x")
    svc.payments.add("knee", "2026-11-01", 500, visit_id=v.id)
    svc.visits.delete(v.id)
    p = svc.payments.list("knee").payments[0]
    assert p.visit_id is None and p.amount == 500.0


# ---------- documents ----------
def test_document_add_search_and_snippet(svc):
    make_knee(svc)
    svc.documents.add("knee", "MRI report - right knee", "LabReport", date="2026-09-05",
                      extracted_text="Findings: complete ACL tear with mild effusion. Advise surgery.")
    svc.documents.add("knee", "Prescription", "prescription", date="2026-09-06",
                      extracted_text="Tab Amoxicillin 500mg twice daily for 5 days")
    hits = svc.documents.search("amoxicillin")
    assert len(hits) == 1 and "Amoxicillin" in hits[0].snippet and hits[0].treatment_name == "Knee ligament repair"
    assert len(svc.documents.search("acl effusion")) == 1       # all terms must match
    assert svc.documents.search("acl amoxicillin") == []
    assert [d.type for d in svc.documents.list("knee", "Prescription")] == ["Prescription"]


def test_document_text_limit_and_bad_type(svc):
    make_knee(svc)
    with pytest.raises(RecordsError, match="too long"):
        svc.documents.add("knee", "big", "Other", extracted_text="x" * 100_001)
    with pytest.raises(RecordsError, match="must be one of"):
        svc.documents.add("knee", "t", "Photo")


def test_search_treats_percent_literally(svc):
    make_knee(svc)
    svc.documents.add("knee", "Bill", "Bill", extracted_text="Total 100")
    assert svc.documents.search("%") == []     # must not behave like a wildcard
