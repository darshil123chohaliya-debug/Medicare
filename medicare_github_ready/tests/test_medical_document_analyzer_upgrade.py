"""
MEDICARE — Medical Document Analyzer Upgrade Test Suite
Verifies all 15 required upgrade conditions:
1. Normal medical reports (no disease hallucinated, reassuring assessment).
2. One abnormal value (isolated finding, pre-analytical factors, missing confirmatory evidence).
3. Multiple related abnormal values (grouped into single cohesive pattern, not independent diseases).
4. Multiple unrelated abnormal values (distinct physiological systems analyzed without artificial grouping).
5. Missing reference ranges (automatic lookup in verified reference database with source, URL, population).
6. Different units (unit conversion handling, e.g. mmol/L vs mg/dL).
7. Missing patient context (graceful demographic defaults and targeted inquiry).
8. Scanned PDFs (Smart OCR pipeline).
9. OCR errors & unreadable values (gracefully handled without guessing or crashing).
10. Conflicting findings & ranges (report range priority + clinical consensus conflict notes).
11. Unsupported medical tests ("Reference Range Unavailable", never invented).
12. Insufficient evidence for disease assessment ("Insufficient Information for Reliable Disease Risk Assessment.").
13. Database and saved report compatibility (backward compatibility, legacy and new report schemas).
14. User-level report access & multi-user data isolation.
15. Name & navigation strict preservation ("Medical Document Analyzer").
"""

import io
import pytest
from PIL import Image, ImageDraw

import database.db_manager as dm
from services.reference_range_db import classify_test_result, lookup_reference_range
from services.disease_risk_service import (
    assess_disease_risks,
    generate_parameter_interpretation,
    perform_deterministic_disease_risk_assessment,
)
from services.report_analysis_service import (
    extract_text_and_visual_data,
    extract_structured_lab_data,
    perform_disease_risk_assessment,
    generate_parameter_interpretations,
)
from ui.components.navigation import PAGES_AUTH


# ── Fixture: Isolated SQLite Database ─────────────────────────────────────────

@pytest.fixture(autouse=True)
def isolated_db(monkeypatch, tmp_path):
    db_file = str(tmp_path / "test_upgrade.db")
    monkeypatch.setenv("DB_PATH", db_file)
    import importlib
    importlib.reload(dm)
    dm.initialize_database()
    return dm


# ── Helper: Create Scanned Image PDF ──────────────────────────────────────────

def _create_simple_scanned_pdf(lines: list[str]) -> bytes:
    img = Image.new("RGB", (850, 600), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    y = 40
    for line in lines:
        draw.text((50, y), line, fill=(0, 0, 0))
        y += 35
    stream = io.BytesIO()
    img.save(stream, format="PDF")
    return stream.getvalue()


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_1_normal_medical_reports():
    """1. Normal medical reports: All values normal, verifies no disease hallucinated, reassuring assessment."""
    normal_tests = [
        {"test_name": "Hemoglobin", "value": "14.2", "unit": "g/dL", "reference_range": "12.0 - 17.5", "status": "Within Range"},
        {"test_name": "Fasting Blood Glucose", "value": "88", "unit": "mg/dL", "reference_range": "70 - 99", "status": "Within Range"},
        {"test_name": "Serum Creatinine", "value": "0.9", "unit": "mg/dL", "reference_range": "0.6 - 1.2", "status": "Within Range"},
        {"test_name": "Platelet Count", "value": "250", "unit": "x10^3/uL", "reference_range": "150 - 450", "status": "Within Range"},
    ]
    assessment = perform_deterministic_disease_risk_assessment(normal_tests)

    assert len(assessment["possible_conditions"]) == 0
    assert assessment["insufficient_evidence_message"] is None
    assert "within" in assessment["assessment_summary"].lower() or "normal" in assessment["assessment_summary"].lower()
    assert "no abnormal" in assessment["assessment_summary"].lower()
    assert len(assessment["recommended_next_steps"]) >= 2


def test_2_one_abnormal_value():
    """2. One abnormal value: Treated as an isolated finding, explains pre-analytical/lifestyle factors."""
    one_abnormal_tests = [
        {"test_name": "Triglycerides", "value": "180", "unit": "mg/dL", "reference_range": "< 150", "status": "High"},
        {"test_name": "Total Cholesterol", "value": "175", "unit": "mg/dL", "reference_range": "< 200", "status": "Within Range"},
        {"test_name": "Fasting Blood Glucose", "value": "86", "unit": "mg/dL", "reference_range": "70 - 99", "status": "Within Range"},
    ]
    assessment = perform_deterministic_disease_risk_assessment(one_abnormal_tests)

    assert len(assessment["possible_conditions"]) == 1
    cond = assessment["possible_conditions"][0]
    # Verify it does not declare a definitive disease
    assert "pattern" in cond["condition_name"].lower() or "finding" in cond["condition_name"].lower() or "dyslipidemia" in cond["condition_name"].lower()
    assert len(cond["supporting_abnormal_values"]) == 1
    assert "180" in cond["supporting_abnormal_values"][0]
    assert len(cond["relevant_normal_findings"]) >= 1
    assert len(cond["missing_evidence"]) >= 1
    assert len(cond["additional_clinical_info_required"]) >= 1


def test_3_multiple_related_abnormal_values():
    """3. Multiple related abnormal values: Grouped into ONE cohesive condition rather than independent diseases."""
    related_tests = [
        {"test_name": "Fasting Blood Glucose", "value": "145", "unit": "mg/dL", "reference_range": "70 - 99", "status": "High"},
        {"test_name": "HbA1c", "value": "7.4", "unit": "%", "reference_range": "4.0 - 5.6", "status": "High"},
        {"test_name": "Postprandial Blood Glucose", "value": "210", "unit": "mg/dL", "reference_range": "70 - 140", "status": "High"},
        {"test_name": "Serum Creatinine", "value": "0.9", "unit": "mg/dL", "reference_range": "0.6 - 1.2", "status": "Within Range"},
        {"test_name": "eGFR", "value": "95", "unit": "mL/min/1.73m2", "reference_range": ">= 60", "status": "Within Range"},
    ]
    assessment = perform_deterministic_disease_risk_assessment(related_tests)

    # All 3 glucose markers must form ONE cohesive glycemic condition
    glycemic_conditions = [c for c in assessment["possible_conditions"] if "glycemic" in c["condition_name"].lower() or "diabetes" in c["condition_name"].lower()]
    assert len(glycemic_conditions) == 1

    cond = glycemic_conditions[0]
    # Check that multiple related values are grouped together in supporting evidence
    assert len(cond["supporting_abnormal_values"]) >= 2
    # Pertinent normals (creatinine, eGFR) are present
    assert any("creatinine" in s.lower() or "egfr" in s.lower() for s in cond["relevant_normal_findings"])
    # Missing evidence lists confirmatory repeat testing / OGTT
    assert any("repeat" in m.lower() or "ogtt" in m.lower() or "confirmatory" in m.lower() for m in cond["missing_evidence"])
    # Clinical reference is documented
    assert "ADA" in cond["clinical_reference"] or "Diabetes" in cond["clinical_reference"]


def test_4_multiple_unrelated_abnormal_values():
    """4. Multiple unrelated abnormal values: Distinct physiological systems analyzed without artificial grouping."""
    unrelated_tests = [
        {"test_name": "Fasting Blood Glucose", "value": "135", "unit": "mg/dL", "reference_range": "70 - 99", "status": "High"},
        {"test_name": "Total Bilirubin", "value": "2.8", "unit": "mg/dL", "reference_range": "0.2 - 1.2", "status": "High"},
        {"test_name": "Serum Creatinine", "value": "0.8", "unit": "mg/dL", "reference_range": "0.6 - 1.2", "status": "Within Range"},
    ]
    assessment = perform_deterministic_disease_risk_assessment(unrelated_tests)

    # Should identify two distinct clinical considerations (glycemic and hepatic)
    cond_names = [c["condition_name"].lower() for c in assessment["possible_conditions"]]
    assert any("glycemic" in name or "diabetes" in name for name in cond_names)
    assert any("hepatic" in name or "bilirubin" in name or "isolated" in name for name in cond_names)


def test_5_missing_reference_ranges():
    """5. Missing reference ranges: Automatically retrieves verified range with source, URL, and population."""
    cls = classify_test_result("Serum Creatinine", 1.8, report_range=None, report_unit="mg/dL")

    assert cls["effective_range"] == "0.6 - 1.2"
    assert cls["range_source"] == "National Kidney Foundation (NKF) / KDIGO"
    assert cls["source_url"] == "https://kdigo.org"
    assert cls["retrieval_date"] == "2026-10-15"
    assert cls["population"] == "Adult Standard"
    assert cls["status"] == "High"
    assert cls["interval_type"] == "Laboratory Reference Interval"


def test_6_different_units():
    """6. Different units: Handles alternate units (e.g. mmol/L for glucose) correctly."""
    # Fasting glucose 7.5 mmol/L is ~135 mg/dL -> High
    cls_glucose = classify_test_result("Fasting Blood Glucose", 7.5, report_unit="mmol/L")
    assert cls_glucose["status"] == "High"
    assert cls_glucose["effective_unit"] == "mmol/L"

    # Fasting glucose 4.8 mmol/L is ~86.5 mg/dL -> Within Range
    cls_glucose_normal = classify_test_result("Fasting Blood Glucose", 4.8, report_unit="mmol/L")
    assert cls_glucose_normal["status"] == "Within Range"


def test_7_missing_patient_context():
    """7. Missing patient context: Gracefully uses adult standards without crashing."""
    cls_no_context = classify_test_result("Hemoglobin", 11.5, patient_context=None)
    assert cls_no_context["effective_range"] == "12.0 - 17.5"
    assert cls_no_context["status"] == "Low"
    assert cls_no_context["population"] == "Adult Standard"

    # When female demographic context is provided
    cls_female = classify_test_result("Hemoglobin", 11.5, patient_context={"gender": "female"})
    assert cls_female["effective_range"] == "12.1 - 15.1"
    assert "Female" in cls_female["population"]

    # When male demographic context is provided
    cls_male = classify_test_result("Hemoglobin", 12.5, patient_context={"gender": "male"})
    assert cls_male["effective_range"] == "13.8 - 17.2"
    assert "Male" in cls_male["population"]


def test_8_scanned_pdfs():
    """8. Scanned PDFs: Smart OCR extracts parameters and applies reference range evaluation."""
    lines = [
        "LABORATORY DIAGNOSTIC SERVICES",
        "Patient: Robert Davis    Date: 2026-10-15",
        "Test Name             Result    Unit     Reference Range",
        "Hemoglobin            13.5      g/dL     12.0 - 17.5",
        "Fasting Blood Glucose 152       mg/dL    70 - 99",
    ]
    pdf_bytes = _create_simple_scanned_pdf(lines)
    extraction = extract_text_and_visual_data(pdf_bytes, filename="scanned_test.pdf")

    assert extraction["success"] is True
    assert extraction["is_scanned"] is True
    assert "Hemoglobin" in extraction["text"]
    assert "152" in extraction["text"]


def test_9_ocr_errors_and_unreadable_values():
    """9. OCR errors & unreadable values: Gracefully handled without guessing or crashing."""
    cls_unreadable = classify_test_result("Platelet Count", "unreadable_blurry_text")
    assert cls_unreadable["status"] == "Cannot Determine"
    assert cls_unreadable["confidence_status"] in ("Partially detected", "Unreadable / Not detected")

    cls_none = classify_test_result("WBC", None)
    assert cls_none["status"] == "Cannot Determine"


def test_10_conflicting_findings_and_ranges():
    """10. Conflicting findings & ranges: Prioritizes report range but logs clinical consensus conflict note."""
    # Report states normal is 70 - 110, but patient is 105
    cls = classify_test_result(
        test_name="Fasting Blood Glucose",
        patient_value=105,
        report_range="70 - 110",
        report_unit="mg/dL",
    )
    # Priority 1: Report range is respected for classification
    assert cls["effective_range"] == "70 - 110"
    assert cls["range_source"] == "Report Printed Range"
    assert cls["status"] == "Within Range"
    # Conflict note explains standard consensus
    assert cls["conflict_note"] is not None
    assert "American Diabetes Association" in cls["conflict_note"]


def test_11_unsupported_medical_tests():
    """11. Unsupported medical tests: Marks 'Reference Range Unavailable' and never invents a range."""
    cls_unknown = classify_test_result("Experimental Gene Biomarker XYZ123", 45.2)

    assert cls_unknown["effective_range"] == "Reference Range Unavailable"
    assert cls_unknown["range_source"] == "Unavailable"
    assert cls_unknown["source_url"] is None
    assert cls_unknown["status"] == "Cannot Determine"
    assert "does not invent" in cls_unknown["source_note"].lower()


def test_12_insufficient_evidence_for_disease_assessment():
    """12. Insufficient evidence: Returns standard insufficient evidence message."""
    empty_assessment = assess_disease_risks({"tests": []})
    assert empty_assessment["insufficient_evidence_message"] == "Insufficient Information for Reliable Disease Risk Assessment."
    assert len(empty_assessment["possible_conditions"]) == 0

    null_vals_assessment = assess_disease_risks({"tests": [{"test_name": "Vague Marker", "value": "unreadable"}]})
    assert null_vals_assessment["insufficient_evidence_message"] == "Insufficient Information for Reliable Disease Risk Assessment."


def test_13_database_and_saved_report_compatibility():
    """13. Database compatibility: Saves disease_assessment and patient_context; supports legacy reports."""
    # Create test user
    dm.create_user("testuser_upgrade", "upgrade@medicare.test", "SecurePass123!")
    user = dm.verify_user("testuser_upgrade", "SecurePass123!")
    user_id = user["id"]

    # Save upgraded report with disease_assessment & patient_context
    disease_data = {
        "possible_conditions": [{"condition_name": "Test Pattern", "why_considered": "Verification"}],
        "assessment_summary": "Test Summary",
    }
    patient_ctx = {"age": 42, "gender": "Female", "symptoms": "Mild fatigue"}

    rep_id = dm.save_medical_report(
        user_id=user_id,
        report_title="Test Upgrade Report",
        file_name="upgrade_test.pdf",
        report_date="2026-10-15",
        extracted_text="Sample text",
        extracted_data=[{"test_name": "Hemoglobin", "value": "13.0"}],
        action_plan={"important_findings": "Action plan test"},
        checklist_state=[{"id": 0, "text": "Task 1", "completed": False}],
        disease_assessment=disease_data,
        patient_context=patient_ctx,
    )

    # Retrieve and verify
    retrieved = dm.get_saved_medical_report_by_id(rep_id, user_id)
    assert retrieved is not None
    assert retrieved["disease_assessment"]["assessment_summary"] == "Test Summary"
    assert retrieved["patient_context"]["age"] == 42
    assert retrieved["patient_context"]["symptoms"] == "Mild fatigue"

    # Test backward compatibility with legacy row (where disease_assessment is None/empty)
    with dm.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO saved_medical_reports (
                user_id, report_title, file_name, report_date,
                extracted_text, extracted_data, action_plan, checklist_state
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, "Legacy Report", "legacy.pdf", "2026-01-01", "Text", "[]", "{}", "[]"),
        )
    legacy_reps = [r for r in dm.get_saved_medical_reports(user_id) if r["report_title"] == "Legacy Report"]
    assert len(legacy_reps) == 1
    # disease_assessment defaults to empty dict {} without error
    assert isinstance(legacy_reps[0]["disease_assessment"], dict)
    assert isinstance(legacy_reps[0]["patient_context"], dict)


def test_14_user_level_report_access():
    """14. User-level report access: Strict isolation between different authenticated users."""
    dm.create_user("alice_reports", "alice@medicare.test", "PassAlice123!")
    dm.create_user("bob_reports", "bob@medicare.test", "PassBob123!")
    alice = dm.verify_user("alice_reports", "PassAlice123!")
    bob = dm.verify_user("bob_reports", "PassBob123!")

    alice_rep_id = dm.save_medical_report(
        user_id=alice["id"],
        report_title="Alice Confidential Lab",
        file_name="alice.pdf",
        report_date="2026-10-15",
        extracted_text="Alice confidential",
        extracted_data=[],
        action_plan={},
        checklist_state=[],
    )

    # Bob cannot access Alice's report
    bob_attempt = dm.get_saved_medical_report_by_id(alice_rep_id, bob["id"])
    assert bob_attempt is None

    # Bob's saved reports list does not include Alice's report
    bob_reports = dm.get_saved_medical_reports(bob["id"])
    assert not any(r["id"] == alice_rep_id for r in bob_reports)


def test_15_name_and_navigation_strict_preservation():
    """15. Name & navigation: Feature name is strictly 'Medical Document Analyzer' without new sidebar items."""
    # Verify exact feature name in PAGES_AUTH
    doc_label = [label for label, key in PAGES_AUTH.items() if key == "documents"]
    assert len(doc_label) == 1
    assert "Medical Document Analyzer" in doc_label[0]

    # Verify no new sidebar items or separate 'Disease Prediction' page was added
    all_keys = list(PAGES_AUTH.values())
    assert "disease_prediction" not in all_keys
    assert "disease_assessment" not in all_keys
    assert "predictor" not in all_keys
    assert len(all_keys) == 7  # dashboard, symptoms, documents, chatbot, remedies, profile, records

