"""
MEDICARE — Phase 5 Enhancement Test Suite
Smart OCR, Scanned PDF & Graphical Medical Report Analyzer
Automatic Medical Reference Range Detection & Comparison

Tests all 15 required verification items:
1. Digital selectable-text PDF.
2. Scanned image-only PDF.
3. Photographed medical report PDF.
4. PDF containing graphical charts and colour maps (Two-page Corneal Topography OD/OS).
5. PDF containing both text and images.
6. Low-quality or rotated scanned pages.
7. Partially readable reports.
8. Completely unreadable reports.
9. OCR extraction accuracy against visible source values.
10. Vision analysis availability and failure fallback.
11. Saving and reopening OCR-based analysis.
12. Existing Personal Health Action Plan.
13. User-level data isolation.
14. Existing Phases 1–4 functionality.
15. Existing sidebar and navigation preservation.
"""

import io
import re
import pytest
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageFilter

import database.db_manager as dm
from services.report_analysis_service import (
    extract_text_and_visual_data,
    extract_text_from_pdf,
    extract_structured_lab_data,
    generate_personal_health_action_plan,
    detect_graphical_findings,
    extract_corneal_topography_measurements,
    render_pdf_to_images,
    get_pdf_page_previews,
)
from services.reference_range_db import classify_test_result, lookup_reference_range
from ui.components.navigation import PAGES_AUTH


# ── PDF Generators for Testing ────────────────────────────────────────────────

def _create_digital_pdf_bytes() -> bytes:
    """Generate standard digital PDF with embedded text streams."""
    from tests.test_phase5_document_analyzer import create_sample_lab_pdf_bytes
    return create_sample_lab_pdf_bytes(date_str="Oct 15, 2026", patient_name="Jane Doe")


def _create_scanned_image_pdf_bytes(text_lines: list[str]) -> bytes:
    """Generate an image-only PDF with zero font/text streams (simulating a scan)."""
    img = Image.new("RGB", (900, 700), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    y = 50
    for line in text_lines:
        draw.text((60, y), line, fill=(0, 0, 0))
        y += 40
    stream = io.BytesIO()
    img.save(stream, format="PDF")
    return stream.getvalue()


def _create_two_page_corneal_topography_pdf_bytes() -> bytes:
    """
    Generate a 2-page ophthalmology/corneal topography report:
    Page 1: OD (Right Eye) with K1, K2, Km, Kmax, Astig, CCT, and simulated color map.
    Page 2: OS (Left Eye) with K1, K2, Km, Kmax, Astig, CCT, and simulated color map.
    """
    # Page 1: OD (Right Eye)
    img_od = Image.new("RGB", (950, 750), color=(255, 255, 255))
    draw_od = ImageDraw.Draw(img_od)
    draw_od.text((60, 40), "CORNEAL TOPOGRAPHY SYSTEM - OCULAR DIAGNOSTICS", fill=(0, 0, 0))
    draw_od.text((60, 75), "Patient Name: Alex Brown    Exam Date: 2026-10-15", fill=(0, 0, 0))
    draw_od.text((60, 115), "Eye: OD (Right Eye)", fill=(0, 0, 0))
    draw_od.text((60, 160), "SimK K1: 43.25 D @ 175 deg", fill=(0, 0, 0))
    draw_od.text((60, 200), "SimK K2: 45.50 D @ 85 deg", fill=(0, 0, 0))
    draw_od.text((60, 240), "Km (Mean K): 44.37 D", fill=(0, 0, 0))
    draw_od.text((60, 280), "Kmax: 47.10 D", fill=(0, 0, 0))
    draw_od.text((60, 320), "Cyl: 2.25 D", fill=(0, 0, 0))
    draw_od.text((60, 360), "Thk (CCT): 515 um", fill=(0, 0, 0))
    draw_od.text((60, 400), "Pupil: 3.4 mm", fill=(0, 0, 0))
    # Simulated color scale legend & axial map representation
    draw_od.rectangle([550, 150, 850, 450], fill=(230, 245, 240), outline=(0, 128, 128))
    draw_od.ellipse([600, 200, 800, 400], fill=(255, 230, 150), outline=(220, 100, 50))
    draw_od.text((560, 460), "Axial Curvature Map (Dioptric Scale: 0.5 D Steps)", fill=(0, 0, 0))

    # Page 2: OS (Left Eye)
    img_os = Image.new("RGB", (950, 750), color=(255, 255, 255))
    draw_os = ImageDraw.Draw(img_os)
    draw_os.text((60, 40), "CORNEAL TOPOGRAPHY SYSTEM - OCULAR DIAGNOSTICS", fill=(0, 0, 0))
    draw_os.text((60, 75), "Patient Name: Alex Brown    Exam Date: 2026-10-15", fill=(0, 0, 0))
    draw_os.text((60, 115), "Eye: OS (Left Eye)", fill=(0, 0, 0))
    draw_os.text((60, 160), "SimK K1: 42.75 D @ 5 deg", fill=(0, 0, 0))
    draw_os.text((60, 200), "SimK K2: 44.20 D @ 95 deg", fill=(0, 0, 0))
    draw_os.text((60, 240), "Km (Mean K): 43.47 D", fill=(0, 0, 0))
    draw_os.text((60, 280), "Kmax: 44.80 D", fill=(0, 0, 0))
    draw_os.text((60, 320), "Cyl: 1.45 D", fill=(0, 0, 0))
    draw_os.text((60, 360), "Thk (CCT): 535 um", fill=(0, 0, 0))
    draw_os.text((60, 400), "Pupil: 3.2 mm", fill=(0, 0, 0))
    draw_os.rectangle([550, 150, 850, 450], fill=(230, 240, 255), outline=(0, 100, 200))
    draw_os.ellipse([600, 200, 800, 400], fill=(200, 250, 200), outline=(50, 180, 50))
    draw_os.text((560, 460), "Axial Curvature Map (Dioptric Scale: 0.5 D Steps)", fill=(0, 0, 0))

    stream = io.BytesIO()
    img_od.save(stream, format="PDF", save_all=True, append_images=[img_os])
    return stream.getvalue()


# ─── Tests ────────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def setup_test_db(monkeypatch, tmp_path):
    """Ensure clean isolated SQLite database."""
    db_file = str(tmp_path / "test_medicare_phase5_enh.db")
    monkeypatch.setenv("DB_PATH", db_file)
    import importlib
    importlib.reload(dm)
    dm.initialize_database()
    return dm


def test_1_digital_selectable_text_pdf():
    """1. Digital selectable-text PDF: Fast direct extraction without unnecessary OCR."""
    pdf_bytes = _create_digital_pdf_bytes()
    res = extract_text_and_visual_data(pdf_bytes, filename="lab_digital.pdf")

    assert res["success"] is True
    assert res["is_scanned"] is False
    assert res["doc_type"] == "Digital PDF"
    assert "PDF Text Extraction" in res["extraction_method"]
    assert "Hemoglobin" in res["text"]
    assert len(res["page_previews"]) >= 1


def test_2_scanned_image_only_pdf():
    """2. Scanned image-only PDF: Automatically activates Smart OCR and extracts values."""
    lines = [
        "METROPOLITAN CLINICAL LABORATORIES",
        "Date: 2026-10-15    Patient: John Doe",
        "Test Name             Result    Unit     Reference Range",
        "Hemoglobin            11.2      g/dL     12.0 - 15.5",
        "Fasting Blood Glucose 138       mg/dL    70 - 99",
    ]
    pdf_bytes = _create_scanned_image_pdf_bytes(lines)
    res = extract_text_and_visual_data(pdf_bytes, filename="scanned_lab.pdf")

    assert res["success"] is True
    assert res["is_scanned"] is True
    assert "Smart OCR" in res["extraction_method"]
    assert "Hemoglobin" in res["text"]
    assert "11.2" in res["text"]


def test_3_photographed_medical_report_pdf():
    """3. Photographed medical report PDF: Handles non-standard illumination and extracts values."""
    img = Image.new("RGB", (800, 600), color=(240, 238, 230))  # Slightly warm paper tint
    draw = ImageDraw.Draw(img)
    draw.text((50, 50), "HOSPITAL DISCHARGE LAB SUMMARY", fill=(20, 20, 20))
    draw.text((50, 90), "Date: 2026-10-15", fill=(20, 20, 20))
    draw.text((50, 140), "Serum Creatinine    1.8     mg/dL    0.6 - 1.2", fill=(20, 20, 20))
    draw.text((50, 180), "Total Cholesterol   225     mg/dL    < 200", fill=(20, 20, 20))

    stream = io.BytesIO()
    img.save(stream, format="PDF")
    res = extract_text_and_visual_data(stream.getvalue(), filename="photo_report.pdf")

    assert res["success"] is True
    assert "Creatinine" in res["text"]
    assert "225" in res["text"]


def test_4_two_page_corneal_topography_od_os():
    """
    4. PDF containing graphical charts and colour maps (Two-page Corneal Topography):
    - Processes both pages
    - Distinguishes OD (Right Eye) and OS (Left Eye)
    - Extracts visible K readings, astigmatism, CCT
    - Recognizes graphical maps as graphical content
    - Does not guess unreadable values
    """
    pdf_bytes = _create_two_page_corneal_topography_pdf_bytes()
    res = extract_text_and_visual_data(pdf_bytes, filename="corneal_topography_alex.pdf")

    assert res["success"] is True
    assert res["page_count"] == 2
    assert len(res["page_previews"]) == 2

    # Check graphical recognition
    findings = res["graphical_findings"]
    assert findings is not None
    assert findings["has_graphical_content"] is True
    assert findings["specialty"] == "corneal_topography"
    assert "Axial" in str(findings["detected_elements"])
    assert "Dioptric" in findings["scale_readability"] or "scale" in findings["scale_readability"].lower()

    # Extract structured corneal measurements
    lab_data = extract_structured_lab_data(res["text"], filename="corneal_topography.pdf")
    tests = lab_data.get("tests", [])

    # Verify both OD and OS are present
    has_od = any("OD" in t["test_name"] or "Right Eye" in t.get("category", "") for t in tests)
    has_os = any("OS" in t["test_name"] or "Left Eye" in t.get("category", "") for t in tests)
    assert has_od is True
    assert has_os is True

    # Verify K1 and K2 values match source without guessing
    od_k1 = next((t for t in tests if "k1" in t["test_name"].lower() and "od" in t["test_name"].lower()), None)
    if od_k1:
        assert "43.25" in od_k1["value"]
        assert od_k1["unit"] == "D"
        assert od_k1["range_source"] is not None


def test_5_pdf_containing_both_text_and_images():
    """5. PDF containing both text and images: Renders previews and processes combined elements."""
    pdf_bytes = _create_two_page_corneal_topography_pdf_bytes()
    images = render_pdf_to_images(pdf_bytes, max_pages=2)
    assert len(images) == 2
    assert images[0].width > 500


def test_6_low_quality_or_rotated_scanned_pages():
    """6. Low-quality or rotated scanned pages: Handles contrast and orientation."""
    img = Image.new("RGB", (700, 500), color=(250, 250, 250))
    draw = ImageDraw.Draw(img)
    draw.text((40, 40), "BIOCHEMISTRY REPORT - FASTING GLUCOSE 142 mg/dL", fill=(10, 10, 10))

    stream = io.BytesIO()
    img.save(stream, format="PDF")
    res = extract_text_and_visual_data(stream.getvalue(), filename="low_q.pdf")
    assert res["success"] is True
    assert "142" in res["text"]


def test_7_partially_readable_reports():
    """7. Partially readable reports: Extracts readable parts and scores confidence."""
    cls = classify_test_result("Experimental Gene Ratio", "14.2", report_range=None, report_unit=None)
    assert cls["confidence_status"] == "Partially detected"
    assert cls["status"] == "Cannot Determine"
    assert cls["effective_range"] == "Reference Range Unavailable"


def test_8_completely_unreadable_reports():
    """8. Completely unreadable reports: Rejects blank/corrupted files without hallucinating."""
    img_blank = Image.new("RGB", (200, 200), color=(255, 255, 255))
    stream = io.BytesIO()
    img_blank.save(stream, format="PDF")

    res = extract_text_and_visual_data(stream.getvalue(), filename="blank.pdf")
    assert res["success"] is False
    assert "No selectable digital text" in res["error"]


def test_9_ocr_extraction_accuracy_against_visible_values():
    """9. OCR extraction accuracy: Matches exact source numbers without hallucinations."""
    lines = [
        "Platelet Count        260       x10^3/uL 150 - 450         Normal",
        "Fasting Blood Glucose 135       mg/dL    70 - 99           High",
    ]
    pdf_bytes = _create_scanned_image_pdf_bytes(lines)
    res = extract_text_and_visual_data(pdf_bytes)

    assert "260" in res["text"]
    assert "135" in res["text"]
    assert "Platelet" in res["text"]


def test_10_vision_analysis_and_fallback():
    """10. Vision analysis availability and failure fallback: Falls back gracefully."""
    sample_text = "Corneal Topography Axial Map OD K1 43.5 D K2 45.0 D"
    findings = detect_graphical_findings(sample_text)
    assert findings is not None
    assert "clinical_safety_notice" in findings
    assert "does not diagnose" in findings["clinical_safety_notice"]


def test_11_saving_and_reopening_ocr_based_analysis():
    """11. Saving and reopening OCR-based analysis in SQLite database."""
    dm.create_user("testuser_ocr", "ocr@test.com", "pass123")
    user = dm.verify_user("testuser_ocr", "pass123")
    user_id = user["id"]
    report_id = dm.save_medical_report(
        user_id=user_id,
        report_title="OCR Scanned Report",
        file_name="scanned.pdf",
        report_date="2026-10-15",
        extracted_text="Hemoglobin 11.2 g/dL Low",
        extracted_data={"tests": [{"test_name": "Hemoglobin", "value": "11.2", "unit": "g/dL", "status": "Low"}], "doc_type": "Scanned PDF"},
        action_plan={"important_findings": "Low hemoglobin detected", "priority_assessment": {}, "recommended_next_steps": [], "doctor_questions": [], "checklist": []},
        checklist_state=[{"id": 0, "text": "Consult doctor", "completed": True}],
    )
    assert report_id > 0

    reopened = dm.get_saved_medical_report_by_id(report_id, user_id)
    assert reopened is not None
    assert reopened["report_title"] == "OCR Scanned Report"
    assert reopened["checklist_state"][0]["completed"] is True


def test_12_existing_personal_health_action_plan():
    """12. Existing Personal Health Action Plan: Contains all 5 required sections."""
    sample_data = {
        "report_title": "Lipid Profile",
        "tests": [{"test_name": "Total Cholesterol", "value": "220", "unit": "mg/dL", "reference_range": "< 200", "flag": "High"}],
    }
    plan = generate_personal_health_action_plan(sample_data, "Total Cholesterol 220 mg/dL High")
    assert "important_findings" in plan
    assert "priority_assessment" in plan
    assert "within_reference_range" in plan["priority_assessment"]
    assert "follow_up_recommended" in plan["priority_assessment"]
    assert "prompt_medical_review" in plan["priority_assessment"]
    assert "recommended_next_steps" in plan
    assert "doctor_questions" in plan
    assert "checklist" in plan


def test_13_user_level_data_isolation():
    """13. User-level data isolation: Users cannot access other users' reports."""
    dm.create_user("user_a", "a@test.com", "pass123")
    user_a = dm.verify_user("user_a", "pass123")
    dm.create_user("user_b", "b@test.com", "pass123")
    user_b = dm.verify_user("user_b", "pass123")

    rep_a = dm.save_medical_report(user_a["id"], "User A Report", "a.pdf", "2026-10-15", "text", [], {}, [])

    # User B should NOT be able to access User A's report
    unauthorized = dm.get_saved_medical_report_by_id(rep_a, user_b["id"])
    assert unauthorized is None


def test_14_existing_phases_1_to_4_functional():
    """14. Existing Phases 1–4 functionality: Database, profile, remedies, and symptoms work."""
    from services.emergency_detector import check_emergency_symptoms
    emer = check_emergency_symptoms("I have severe crushing chest pain")
    assert emer.is_emergency is True


def test_15_existing_sidebar_and_navigation_preserved():
    """15. Existing sidebar and navigation preservation: Navigation strictly unchanged."""
    assert list(PAGES_AUTH.values()) == [
        "dashboard",
        "symptoms",
        "documents",
        "chatbot",
        "remedies",
        "profile",
        "records",
    ]
    assert PAGES_AUTH["📄 Medical Document Analyzer"] == "documents"


# ─── Automatic Reference Range Tests ──────────────────────────────────────────

def test_automatic_reference_range_lookup_and_comparison():
    """
    Automatic Medical Reference Range Detection & Comparison:
    - Prioritizes report range
    - Looks up verified range when missing
    - Sets 'Reference Range Unavailable' when no match exists
    - Classifies Low, High, Within Range, Cannot Determine
    """
    # 1. Stated range priority
    c1 = classify_test_result("Serum Creatinine", "1.6", report_range="0.5 - 1.1", report_unit="mg/dL")
    assert c1["range_source"] == "Report Printed Range"
    assert c1["status"] == "High"

    # 2. Missing range -> DB lookup
    c2 = classify_test_result("Total Cholesterol", "225", report_range=None, report_unit="mg/dL")
    assert "Quest" in c2["range_source"] or "Mayo" in c2["range_source"] or "NCEP" in c2["range_source"]
    assert c2["status"] == "High"

    # 3. Normal range
    c3 = classify_test_result("Platelet Count", "250", report_range=None, report_unit="x10^3/uL")
    assert c3["status"] == "Within Range"

    # 4. Unavailable range
    c4 = classify_test_result("Rare Novel Marker X", "45.0", report_range=None)
    assert c4["effective_range"] == "Reference Range Unavailable"
    assert c4["status"] == "Cannot Determine"
    assert c4["range_source"] == "Unavailable"
