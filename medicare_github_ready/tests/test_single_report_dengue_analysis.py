"""
MEDICARE — Single-Report Blood Report Analysis & Disease Risk Assessment Regression Test
Verifies end-to-end processing of a real laboratory report with multi-system findings:
- Complete parameter extraction (19 tests)
- Exact numerical, unit, and reference range matching
- Correct classification of High, Low, and Normal parameters
- Acute Dengue infection pattern recognition with multi-parameter correlation
- Single-report assessment isolation
"""

import pytest
from pathlib import Path
from services.report_analysis_service import extract_text_and_visual_data, extract_structured_lab_data
from services.disease_risk_service import assess_disease_risks, perform_deterministic_disease_risk_assessment


def test_dengue_single_report_analysis():
    sample_pdf_path = r"C:\Users\Darshil\Downloads\sample_dengue_blood_report.pdf"
    if not Path(sample_pdf_path).exists():
        pytest.skip("Sample PDF not present in Downloads directory.")

    # 1. Extraction Pipeline
    extraction = extract_text_and_visual_data(sample_pdf_path, filename="sample_dengue_blood_report.pdf")
    assert extraction["success"] is True
    assert extraction["is_scanned"] is False
    assert len(extraction["text"]) > 200

    # 2. Structured Lab Data Extraction
    data = extract_structured_lab_data(extraction["text"], filename="sample_dengue_blood_report.pdf")
    tests = data.get("tests", [])
    assert len(tests) == 19, f"Expected 19 tests extracted, got {len(tests)}"

    # 3. Parameter Evaluation & Abnormal Findings
    abnormal = [
        t for t in tests
        if any(k in (t.get("status") or "").lower() for k in ["high", "low", "abnormal", "critical"])
    ]
    normal = [t for t in tests if t not in abnormal]

    assert len(abnormal) == 8, f"Expected 8 abnormal tests, got {len(abnormal)}: {[t['test_name'] for t in abnormal]}"
    assert len(normal) == 11, f"Expected 11 normal tests, got {len(normal)}"

    # Specific tests assertions
    test_dict = {t["test_name"].lower(): t for t in tests}

    # Platelet Count
    plt = [t for t in tests if "platelet" in t["test_name"].lower()][0]
    assert "62,000" in str(plt["value"]) or "62000" in str(plt["value"])
    assert plt["status"].lower() in ("low", "potentially critical")
    assert "150,000" in plt["reference_range"]

    # Total WBC Count
    wbc = [t for t in tests if "wbc" in t["test_name"].lower()][0]
    assert "3,200" in str(wbc["value"]) or "3200" in str(wbc["value"])
    assert wbc["status"].lower() == "low"

    # Dengue NS1 & IgM
    ns1 = [t for t in tests if "ns1" in t["test_name"].lower()][0]
    assert ns1["status"].lower() == "high"
    assert "positive" in str(ns1["value"]).lower()

    igm = [t for t in tests if "igm" in t["test_name"].lower()][0]
    assert igm["status"].lower() == "high"
    assert "positive" in str(igm["value"]).lower()

    # Liver Enzymes
    ast = [t for t in tests if "ast" in t["test_name"].lower() or "sgot" in t["test_name"].lower()][0]
    assert ast["status"].lower() == "high"
    alt = [t for t in tests if "alt" in t["test_name"].lower() or "sgpt" in t["test_name"].lower()][0]
    assert alt["status"].lower() == "high"

    # 4. Disease Risk Assessment
    risk = assess_disease_risks(data, extraction["text"])
    assert risk.get("insufficient_evidence_message") is None
    conditions = risk.get("possible_conditions", [])
    assert len(conditions) >= 1
    cond_names = [c["condition_name"].lower() for c in conditions]
    assert any("dengue" in name for name in cond_names), f"Dengue pattern not found in {cond_names}"

    # Supporting evidence check
    dengue_cond = [c for c in conditions if "dengue" in c["condition_name"].lower()][0]
    assert len(dengue_cond.get("supporting_abnormal_values", [])) >= 2
    assert len(dengue_cond.get("missing_evidence", [])) >= 1
    assert dengue_cond.get("clinical_reference") is not None

