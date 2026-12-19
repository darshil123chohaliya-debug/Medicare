"""
MEDICARE — Phase 5 Document Analyzer & Personal Health Action Plan Test Suite

Covers the 10 required verification points:
1. Upload and analyze a valid PDF.
2. Handle invalid, empty, or unreadable PDFs (scanned image, corrupted, 0-page).
3. Verify extracted values against the source report (no invented/hallucinated data).
4. Generate report-specific action plan and doctor questions (important findings, 3 priority tiers, next steps).
5. Save and reopen a report without uploading it again.
6. Save and restore checklist progress.
7. Delete a saved report.
8. Verify that users cannot access one another's reports (strict multi-user isolation).
9. Confirm the sidebar remains unchanged and no new navigation item has been added.
10. Confirm Phases 1–4 still work.

Run with: pytest tests/test_phase5_document_analyzer.py -v
"""

import os
import io
import pytest
from pathlib import Path
from pypdf import PdfWriter

import database.db_manager as dm
from services.report_analysis_service import (
    extract_text_from_pdf,
    extract_structured_lab_data,
    generate_personal_health_action_plan,
    _fallback_extract_lab_data,
    _fallback_generate_action_plan,
)
from ui.components.navigation import PAGES_AUTH


# ─── Helper: Generate a valid standard PDF with selectable text ────────────────

def create_sample_lab_pdf_bytes(
    date_str: str = "Oct 15, 2026",
    patient_name: str = "Jane Doe",
) -> bytes:
    """Generate a clean, standard PDF 1.4 document with embedded clinical text."""
    lines = [
        "METROPOLITAN CLINICAL LABORATORIES",
        f"Date: {date_str}",
        f"Patient Name: {patient_name}",
        "",
        "Test Name             Result    Unit     Reference Range   Flag",
        "Hemoglobin            11.2      g/dL     12.0 - 15.5       Low",
        "Fasting Blood Glucose 135       mg/dL    70 - 99           High",
        "Total Cholesterol     185       mg/dL    < 200             Normal",
        "Platelet Count        260       x10^3/uL 150 - 450         Normal",
    ]

    objs = []
    objs.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objs.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    objs.append(b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n")

    stream_parts = ["BT", "/F1 12 Tf", "50 720 Td", "16 TL"]
    for idx, l in enumerate(lines):
        clean_l = l.replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            stream_parts.append(f"({clean_l}) Tj")
        else:
            stream_parts.append(f"T* ({clean_l}) Tj")
    stream_parts.append("ET\n")
    stream_data = "\n".join(stream_parts).encode("latin1")

    objs.append(f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin1") + stream_data + b"endstream\nendobj\n")
    objs.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    header = b"%PDF-1.4\n"
    body = b""
    offsets = [0]
    curr_offset = len(header)
    for obj in objs:
        offsets.append(curr_offset)
        body += obj
        curr_offset += len(obj)

    xref_offset = len(header) + len(body)
    xref = f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin1")
    for off in offsets[1:]:
        xref += f"{off:010d} 00000 n \n".encode("latin1")

    trailer = f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("latin1")
    return header + body + xref + trailer


def create_blank_pdf_bytes() -> bytes:
    """Generate a valid PDF that contains a blank page with zero text (simulating image-only/scanned PDF)."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    stream = io.BytesIO()
    writer.write(stream)
    return stream.getvalue()


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture()
def isolated_db(monkeypatch, tmp_path):
    """Ensure tests run against a clean isolated SQLite database."""
    db_file = str(tmp_path / "phase5_test_medicare.db")
    monkeypatch.setenv("DB_PATH", db_file)
    dm.initialize_database()
    return db_file


# ─── Test 1 & 3: PDF Upload, Text Extraction, and Value Accuracy ──────────────

def test_1_and_3_extract_valid_pdf_and_verify_values():
    """
    Test 1: Upload and analyze a valid PDF.
    Test 3: Verify extracted values against the source report (no invented data).
    """
    pdf_bytes = create_sample_lab_pdf_bytes(date_str="Oct 15, 2026", patient_name="Jane Doe")
    extract_result = extract_text_from_pdf(pdf_bytes)

    assert extract_result["success"] is True
    assert extract_result["error"] is None
    assert extract_result["page_count"] == 1
    assert "Hemoglobin" in extract_result["text"]
    assert "Fasting Blood Glucose" in extract_result["text"]

    # Structured extraction
    lab_data = extract_structured_lab_data(extract_result["text"], "jane_doe_lab_oct15.pdf")
    tests = lab_data.get("tests", [])
    assert len(tests) >= 3

    # Check Hemoglobin matches source
    hgb = next((t for t in tests if "hemoglobin" in t["test_name"].lower()), None)
    assert hgb is not None
    assert hgb["value"] == "11.2"
    assert "g/dL" in hgb["unit"]
    assert "12.0" in hgb["reference_range"]
    assert hgb["flag"] == "Low"

    # Check Fasting Glucose matches source
    glu = next((t for t in tests if "glucose" in t["test_name"].lower()), None)
    assert glu is not None
    assert glu["value"] == "135"
    assert glu["flag"] == "High"

    # Verify report date
    assert lab_data.get("report_date") is not None
    assert "2026" in lab_data["report_date"]


# ─── Test 2: Handle Invalid, Empty, or Unreadable PDFs ────────────────────────

def test_2_handle_invalid_empty_and_scanned_pdfs():
    """
    Test 2: Handle invalid, empty, or unreadable PDFs gracefully without fabricating data.
    """
    # 2a. Completely invalid / corrupted bytes
    corrupted_bytes = b"NOT_A_PDF_DOCUMENT_BINARY_GARBAGE_12345"
    res_corrupt = extract_text_from_pdf(corrupted_bytes)
    assert res_corrupt["success"] is False
    assert res_corrupt["error"] is not None
    assert "Failed to parse PDF" in res_corrupt["error"]

    # 2b. Blank / Scanned PDF with zero selectable text
    blank_bytes = create_blank_pdf_bytes()
    res_blank = extract_text_from_pdf(blank_bytes)
    assert res_blank["success"] is False
    assert res_blank["is_scanned"] is True
    assert "No selectable digital text" in res_blank["error"]

    # 2c. Empty string or non-existent file
    res_empty_str = extract_text_from_pdf("")
    assert res_empty_str["success"] is False


# ─── Test 4: Report-Specific Action Plan and Doctor Questions ─────────────────

def test_4_action_plan_generation_and_safety_compliance():
    """
    Test 4: Generate a report-specific action plan and doctor questions.
    Adheres strictly to medical safety: no prescribing, 3 priority tiers, doctor questions.
    """
    sample_lab_data = {
        "report_title": "Comprehensive Metabolic & Lipid Panel",
        "report_date": "Oct 15, 2026",
        "tests": [
            {"test_name": "Hemoglobin", "value": "11.2", "unit": "g/dL", "reference_range": "12.0 - 15.5", "flag": "Low"},
            {"test_name": "Fasting Blood Glucose", "value": "135", "unit": "mg/dL", "reference_range": "70 - 99", "flag": "High"},
            {"test_name": "Total Cholesterol", "value": "185", "unit": "mg/dL", "reference_range": "< 200", "flag": "Normal"},
        ],
    }
    raw_text = "Hemoglobin 11.2 g/dL (12.0 - 15.5) Low\nFasting Blood Glucose 135 mg/dL (70 - 99) High\nTotal Cholesterol 185 mg/dL (< 200) Normal"

    plan = generate_personal_health_action_plan(sample_lab_data, raw_text)

    # 1. Important Findings
    assert "important_findings" in plan
    assert len(plan["important_findings"]) > 30

    # 2. Priority Assessment with 3 Tiers
    assert "priority_assessment" in plan
    p_assess = plan["priority_assessment"]
    assert "within_reference_range" in p_assess
    assert "follow_up_recommended" in p_assess
    assert "prompt_medical_review" in p_assess
    assert "limitations_note" in p_assess

    # Cholesterol should be within range
    within_names = [itm["test_name"].lower() for itm in p_assess["within_reference_range"]]
    assert any("cholesterol" in name for name in within_names)

    # Glucose or Hemoglobin should be in follow-up
    followup_names = [itm["test_name"].lower() for itm in p_assess["follow_up_recommended"]]
    assert any("glucose" in name or "hemoglobin" in name for name in followup_names)

    # 3. Recommended Next Steps
    assert "recommended_next_steps" in plan
    assert len(plan["recommended_next_steps"]) >= 2
    # Verify no prescription language
    all_steps_text = " ".join(plan["recommended_next_steps"]).lower()
    assert "prescribe" not in all_steps_text or "not prescribe" in all_steps_text or "do not" in all_steps_text

    # 4. Questions to Ask a Doctor
    assert "doctor_questions" in plan
    assert len(plan["doctor_questions"]) >= 2

    # 5. Follow-up Checklist
    assert "checklist" in plan
    assert len(plan["checklist"]) >= 2
    for item in plan["checklist"]:
        assert "id" in item
        assert "text" in item
        assert item["completed"] is False


# ─── Test 5: Save and Reopen Report Without Re-uploading ───────────────────────

def test_5_save_and_reopen_report(isolated_db):
    """
    Test 5: Save and reopen a report without uploading it again.
    """
    dm.create_user("alice", "alice@test.com", "pass123", "Alice Walker")
    user = dm.verify_user("alice", "pass123")
    user_id = user["id"]

    extracted_tests = [
        {"test_name": "Hemoglobin", "value": "11.2", "unit": "g/dL", "reference_range": "12.0 - 15.5", "flag": "Low"},
        {"test_name": "Total Cholesterol", "value": "185", "unit": "mg/dL", "reference_range": "< 200", "flag": "Normal"},
    ]
    action_plan = {
        "important_findings": "Hemoglobin is slightly below stated range; Cholesterol is within normal limits.",
        "priority_assessment": {"within_reference_range": [], "follow_up_recommended": [], "prompt_medical_review": []},
        "recommended_next_steps": ["Consult doctor"],
        "doctor_questions": ["Is repeat testing needed?"],
        "checklist": [{"id": 0, "text": "Call clinic", "completed": False}],
    }
    checklist_state = [{"id": 0, "text": "Call clinic", "completed": False}]

    # Save report
    rep_id = dm.save_medical_report(
        user_id=user_id,
        report_title="CBC and Lipid Screen",
        file_name="cbc_screen.pdf",
        report_date="Oct 15, 2026",
        extracted_text="Raw text here",
        extracted_data=extracted_tests,
        action_plan=action_plan,
        checklist_state=checklist_state,
    )
    assert rep_id > 0

    # Retrieve all saved reports for user
    saved_list = dm.get_saved_medical_reports(user_id)
    assert len(saved_list) == 1
    assert saved_list[0]["id"] == rep_id
    assert saved_list[0]["report_title"] == "CBC and Lipid Screen"

    # Reopen report by ID
    reopened = dm.get_saved_medical_report_by_id(rep_id, user_id)
    assert reopened is not None
    assert reopened["file_name"] == "cbc_screen.pdf"
    assert len(reopened["extracted_data"]) == 2
    assert reopened["extracted_data"][0]["test_name"] == "Hemoglobin"
    assert reopened["action_plan"]["important_findings"] == action_plan["important_findings"]


# ─── Test 6: Save and Restore Checklist Progress ──────────────────────────────

def test_6_save_and_restore_checklist_progress(isolated_db):
    """
    Test 6: Save and restore checklist progress across sessions.
    """
    dm.create_user("bob", "bob@test.com", "pass123", "Bob Marley")
    user = dm.verify_user("bob", "pass123")
    user_id = user["id"]

    initial_checklist = [
        {"id": 0, "text": "Schedule physician visit", "completed": False},
        {"id": 1, "text": "Print PDF report", "completed": False},
        {"id": 2, "text": "Ask about fasting glucose repeat test", "completed": False},
    ]

    rep_id = dm.save_medical_report(
        user_id=user_id,
        report_title="Metabolic Profile",
        file_name="metabolic.pdf",
        report_date="Oct 10, 2026",
        extracted_text="Sample text",
        extracted_data=[],
        action_plan={},
        checklist_state=initial_checklist,
    )

    # User checks off items 0 and 2
    updated_checklist = [
        {"id": 0, "text": "Schedule physician visit", "completed": True},
        {"id": 1, "text": "Print PDF report", "completed": False},
        {"id": 2, "text": "Ask about fasting glucose repeat test", "completed": True},
    ]

    ok = dm.update_saved_report_checklist(rep_id, user_id, updated_checklist)
    assert ok is True

    # Reopen report and verify updated checklist progress is restored
    restored = dm.get_saved_medical_report_by_id(rep_id, user_id)
    assert restored is not None
    restored_chk = restored["checklist_state"]
    assert restored_chk[0]["completed"] is True
    assert restored_chk[1]["completed"] is False
    assert restored_chk[2]["completed"] is True


# ─── Test 7: Delete a Saved Report ────────────────────────────────────────────

def test_7_delete_saved_report(isolated_db):
    """
    Test 7: Delete a saved report and confirm its removal from history.
    """
    dm.create_user("charlie", "charlie@test.com", "pass123", "Charlie Brown")
    user = dm.verify_user("charlie", "pass123")
    user_id = user["id"]

    rep_id = dm.save_medical_report(
        user_id=user_id,
        report_title="Urinalysis Report",
        file_name="urinalysis.pdf",
        report_date="Oct 12, 2026",
        extracted_text="Text",
        extracted_data=[],
        action_plan={},
        checklist_state=[],
    )

    assert len(dm.get_saved_medical_reports(user_id)) == 1

    # Delete
    del_ok = dm.delete_saved_medical_report(rep_id, user_id)
    assert del_ok is True

    # Confirm deletion
    assert len(dm.get_saved_medical_reports(user_id)) == 0
    assert dm.get_saved_medical_report_by_id(rep_id, user_id) is None


# ─── Test 8: User-Level Access Controls (No Cross-User Access) ────────────────

def test_8_user_isolation_security(isolated_db):
    """
    Test 8: Verify that users cannot access or delete one another's reports.
    """
    dm.create_user("user_a", "a@test.com", "pass123", "User Alpha")
    dm.create_user("user_b", "b@test.com", "pass123", "User Beta")

    user_a = dm.verify_user("user_a", "pass123")
    user_b = dm.verify_user("user_b", "pass123")

    # User A saves a confidential report
    rep_a_id = dm.save_medical_report(
        user_id=user_a["id"],
        report_title="Confidential Oncology Panel",
        file_name="confidential_a.pdf",
        report_date="Oct 01, 2026",
        extracted_text="Alpha private results",
        extracted_data=[{"test_name": "Marker X", "value": "Normal"}],
        action_plan={"important_findings": "Alpha private notes"},
        checklist_state=[],
    )

    # User B lists their saved reports -> User A's report must NOT be visible
    reports_b = dm.get_saved_medical_reports(user_b["id"])
    assert len(reports_b) == 0

    # User B attempts to access User A's report directly by ID -> Must return None
    cross_access = dm.get_saved_medical_report_by_id(rep_a_id, user_b["id"])
    assert cross_access is None

    # User B attempts to update User A's checklist -> Must fail
    cross_update = dm.update_saved_report_checklist(rep_a_id, user_b["id"], [{"id": 0, "completed": True}])
    assert cross_update is False

    # User B attempts to delete User A's report -> Must fail
    cross_del = dm.delete_saved_medical_report(rep_a_id, user_b["id"])
    assert cross_del is False

    # User A's report must remain completely intact
    rep_a_verified = dm.get_saved_medical_report_by_id(rep_a_id, user_a["id"])
    assert rep_a_verified is not None
    assert rep_a_verified["report_title"] == "Confidential Oncology Panel"


# ─── Test 9: Sidebar Remains Unchanged ────────────────────────────────────────

def test_9_sidebar_navigation_unchanged():
    """
    Test 9: Confirm the sidebar remains unchanged and no new navigation item has been added.
    """
    # Expected exact 7 authenticated navigation items from Phases 1–4
    expected_nav_items = {
        "🏠 Dashboard": "dashboard",
        "🩺 Symptom Assessment": "symptoms",
        "📄 Medical Document Analyzer": "documents",
        "💬 AI Healthcare Chatbot": "chatbot",
        "🌿 Home Remedies": "remedies",
        "👤 Health Profile": "profile",
        "📋 Health Records": "records",
    }

    assert PAGES_AUTH == expected_nav_items, f"Sidebar navigation was altered: {PAGES_AUTH}"

    # Specifically confirm prohibited items were NOT added
    forbidden_terms = [
        "Personal Health Action Plan",
        "Phase 5",
        "Action Plan",
        "Doctor Finder",
        "Hospital Finder",
    ]
    for label in PAGES_AUTH.keys():
        for forbidden in forbidden_terms:
            assert forbidden.lower() not in label.lower(), f"Forbidden sidebar item found: {label}"


# ─── Test 10: Confirm Phases 1–4 Still Work ───────────────────────────────────

def test_10_phases_1_to_4_remain_functional(isolated_db):
    """
    Test 10: Confirm Phases 1–4 functionality (Auth, Profile, Health Records, Stats, Consultation)
    remains completely functional.
    """
    # 1. User creation and authentication (Phase 1)
    dm.create_user("diana", "diana@test.com", "pass123", "Diana Prince")
    user = dm.verify_user("diana", "pass123")
    assert user is not None
    user_id = user["id"]

    # 2. Profile updating (Phase 1/3)
    update_ok = dm.update_user_profile(
        user_id,
        allergies="Penicillin",
        medical_conditions="Mild Asthma",
        blood_group="O+",
    )
    assert update_ok is True
    updated_user = dm.get_user_by_id(user_id)
    assert updated_user["allergies"] == "Penicillin"
    assert updated_user["blood_group"] == "O+"

    # 3. Health records insertion and retrieval (Phase 2/3)
    rec_id = dm.save_health_record(
        user_id=user_id,
        record_type="symptom_check",
        title="Consultation Summary",
        content="Reported mild cough for 3 days",
        ai_response="Stay hydrated and rest",
    )
    assert rec_id > 0
    records = dm.get_health_records(user_id)
    assert len(records) == 1
    assert records[0]["record_type"] == "symptom_check"

    # 4. Emergency detector (Phase 4)
    from services.emergency_detector import check_emergency_symptoms
    emg_result = check_emergency_symptoms("I have severe crushing chest pain")
    assert emg_result.is_emergency is True

    # 5. Summary statistics (Phase 3/5)
    stats = dm.get_user_summary_stats(user_id)
    assert stats["assessments_count"] == 1
    assert stats["total_records"] >= 1


# ─── Test 11: Streamlit AppTest End-to-End UI Rendering ───────────────────────

def test_11_streamlit_document_analyzer_ui_rendering(isolated_db):
    """
    Test 11: End-to-end Streamlit UI test for Medical Document Analyzer page.
    Verifies that the page loads with Upload section, Disclaimer, Saved Reports,
    and when an active report is set, renders Extracted Results, Action Plan,
    Priority tiers, and interactive checklist.
    """
    from streamlit.testing.v1 import AppTest
    app_path = str(Path(__file__).parent.parent / "app.py")

    dm.create_user("eval_user", "eval@test.com", "pass123", "Eval Patient")
    user = dm.verify_user("eval_user", "pass123")

    at = AppTest.from_file(app_path, default_timeout=15).run()
    at.session_state["medicare_logged_in"] = True
    at.session_state["medicare_user_id"] = user["id"]
    at.session_state["medicare_username"] = "eval_user"
    at.session_state["medicare_full_name"] = "Eval Patient"
    at.session_state["medicare_active_page"] = "documents"
    at.run()

    assert not at.exception, f"App exception: {at.exception}"
    page_text = " ".join(m.value for m in at.markdown)
    assert "Medical Document Analyzer" in page_text
    assert "Upload Medical Report" in page_text
    assert "Saved Reports & History" in page_text
    assert "Medical Informational Disclaimer" in page_text

    # Now simulate an active report in session state
    at.session_state["doc_active_report"] = {
        "id": 1,
        "file_name": "lab_results.pdf",
        "report_title": "Metabolic Screening Panel",
        "report_date": "Oct 15, 2026",
        "extracted_text": "Sample text",
        "extracted_data": [
            {"test_name": "Hemoglobin", "value": "11.2", "unit": "g/dL", "reference_range": "12.0 - 15.5", "flag": "Low"},
            {"test_name": "Total Cholesterol", "value": "185", "unit": "mg/dL", "reference_range": "< 200", "flag": "Normal"},
        ],
        "action_plan": {
            "important_findings": "Hemoglobin is slightly lower than reference range.",
            "priority_assessment": {
                "within_reference_range": [{"test_name": "Total Cholesterol", "finding": "Normal"}],
                "follow_up_recommended": [{"test_name": "Hemoglobin", "finding": "Low", "reason": "Dietary review"}],
                "prompt_medical_review": [],
                "limitations_note": "Laboratory results require clinical correlation.",
            },
            "recommended_next_steps": ["Discuss results with primary physician."],
            "doctor_questions": ["Should we repeat testing in 3 months?"],
            "checklist": [
                {"id": 0, "text": "Schedule physician review", "completed": False},
                {"id": 1, "text": "Save copy of report", "completed": True},
            ],
        },
        "checklist_state": [
            {"id": 0, "text": "Schedule physician review", "completed": False},
            {"id": 1, "text": "Save copy of report", "completed": True},
        ],
    }
    at.run()

    assert not at.exception, f"App exception after active report: {at.exception}"
    updated_text = " ".join(m.value for m in at.markdown)
    assert "Extracted Results Table" in updated_text
    assert "Personal Health Action Plan" in updated_text
    assert "Important Findings" in updated_text
    assert "Priority Assessment" in updated_text
    assert "Within Range" in updated_text
    assert "Follow-up Advised" in updated_text
    assert "Questions to Ask Your Doctor" in updated_text
    assert "Interactive Follow-up Checklist" in updated_text

    # Checkboxes exist
    assert len(at.checkbox) >= 2

