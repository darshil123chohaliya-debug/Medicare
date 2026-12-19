"""
MEDICARE — Medical Report Analysis Service (Phase 5 Enhanced)
Smart OCR, Scanned PDF, Graphical Medical Report Analyzer & Automatic Reference Range Engine.

Features:
1. Hybrid PDF Extraction Pipeline:
   - Digital PDF: Direct fast text extraction with pypdf
   - Scanned / Image-Based PDF: High-DPI image rendering via PyMuPDF + Smart OCR via RapidOCR
   - Graphical Medical Reports: Chart, graph, color-map, and axis extraction with clinical safety
2. Multi-Page Visual Preview:
   - High-resolution page rendering to inspect original PDF documents side-by-side
3. Specialized Clinical Recognizers:
   - Corneal Topography & Ophthalmology: Distinct OD (Right Eye) and OS (Left Eye) parsing,
     K1, K2, Km, Kmax, Astigmatism, CCT / Pachymetry, and curvature map notes (no disease diagnosis)
   - Hematology (CBC), Metabolic Panels (CMP), Lipid Profiles, Urinalysis, Thyroid, ECG
4. Automatic Medical Reference Range Detection & Comparison:
   - Priority 1: Report-printed reference range
   - Priority 2: Verified clinical database lookup (Mayo Clinic, Quest Diagnostics, AAO)
   - Results: Within Range, Low, High, Cannot Determine + Range Source
5. Personal Health Action Plan:
   - 5 structured sections: Important Findings, Priority Assessment, Next Steps, Doctor Questions, Interactive Checklist
"""

import io
import re
import json
import base64
from pathlib import Path
from typing import Optional, Any, List, Dict
from datetime import datetime

from PIL import Image, ImageEnhance
from services.groq_service import chat_completion, is_api_key_configured
from services.reference_range_db import classify_test_result, lookup_reference_range
from services.disease_risk_service import (
    assess_disease_risks,
    generate_parameter_interpretation,
    perform_deterministic_disease_risk_assessment,
)


# ─── Lazy Initializers ────────────────────────────────────────────────────────

_RAPID_OCR_INSTANCE = None


def _get_rapid_ocr():
    """Lazy initialize RapidOCR engine."""
    global _RAPID_OCR_INSTANCE
    if _RAPID_OCR_INSTANCE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _RAPID_OCR_INSTANCE = RapidOCR()
        except Exception:
            _RAPID_OCR_INSTANCE = None
    return _RAPID_OCR_INSTANCE


def _pdf_source_to_bytes(pdf_source: Any) -> bytes:
    """Safely convert any PDF source representation to bytes."""
    if not pdf_source:
        return b""
    if isinstance(pdf_source, (bytes, bytearray)):
        return bytes(pdf_source)
    if hasattr(pdf_source, "getvalue"):
        return bytes(pdf_source.getvalue())
    if hasattr(pdf_source, "read"):
        pos = getattr(pdf_source, "tell", lambda: None)()
        data = pdf_source.read()
        if pos is not None and hasattr(pdf_source, "seek"):
            try:
                pdf_source.seek(pos)
            except Exception:
                pass
        return bytes(data)
    if isinstance(pdf_source, str) and pdf_source.strip() and Path(pdf_source).is_file():
        with open(pdf_source, "rb") as f:
            return f.read()
    return b""


# ─── 1. PDF Rendering & Visual Previews ───────────────────────────────────────

def render_pdf_to_images(pdf_source: Any, dpi: int = 180, max_pages: int = 10) -> List[Image.Image]:
    """
    Render PDF pages to PIL Image objects using PyMuPDF.
    Handles rotated, low-resolution, and scanned pages cleanly.
    """
    pdf_bytes = _pdf_source_to_bytes(pdf_source)
    if not pdf_bytes:
        return []

    images = []
    try:
        import pymupdf
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        total = min(len(doc), max_pages)
        for i in range(total):
            page = doc[i]
            # 180-200 DPI provides crisp text and image recognition
            pix = page.get_pixmap(dpi=dpi)
            img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
            images.append(img)
        doc.close()
    except Exception:
        pass

    return images


def get_pdf_page_previews(pdf_source: Any, max_pages: int = 10) -> List[Dict[str, Any]]:
    """
    Generate base64 encoded PNG previews of PDF pages for interactive UI display.
    """
    pil_images = render_pdf_to_images(pdf_source, dpi=140, max_pages=max_pages)
    previews = []
    for idx, img in enumerate(pil_images, 1):
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        b64_str = base64.b64encode(buf.getvalue()).decode("utf-8")
        previews.append({
            "page": idx,
            "data_url": f"data:image/png;base64,{b64_str}",
            "width": img.width,
            "height": img.height,
        })
    return previews


# ─── 2. Smart OCR Processing ──────────────────────────────────────────────────

def run_ocr_on_image(image: Image.Image) -> Dict[str, Any]:
    """
    Run high-accuracy OCR on a single PIL image.
    Applies image enhancement for contrast and returns structured text and elements.
    """
    # Preprocessing: Enhance contrast if needed
    try:
        enhancer = ImageEnhance.Contrast(image)
        enhanced_img = enhancer.enhance(1.3)
    except Exception:
        enhanced_img = image

    engine = _get_rapid_ocr()
    if not engine:
        return {"text": "", "lines": [], "confidence": 0.0}

    try:
        results, _ = engine(enhanced_img)
        if not results:
            # Retry with original image if enhanced returned empty
            results, _ = engine(image)

        if not results:
            return {"text": "", "lines": [], "confidence": 0.0}

        lines = []
        total_score = 0.0
        for item in results:
            # item: [box_coordinates, text, score]
            box, txt, score = item[0], item[1].strip(), float(item[2])
            if txt:
                lines.append({"text": txt, "score": score, "box": box})
                total_score += score

        avg_conf = total_score / len(lines) if lines else 0.0
        combined_text = "\n".join(l["text"] for l in lines)
        return {
            "text": combined_text,
            "lines": lines,
            "confidence": round(avg_conf, 2),
        }
    except Exception:
        return {"text": "", "lines": [], "confidence": 0.0}


# ─── 3. Hybrid PDF Extraction Engine ─────────────────────────────────────────

def extract_text_and_visual_data(pdf_source: Any, filename: str = "") -> Dict[str, Any]:
    """
    Unified hybrid PDF extraction workflow:
    1. Attempts direct digital text extraction with pypdf.
    2. If text is sufficient (>= 80 chars), classifies as Digital PDF.
    3. If text is missing or insufficient, automatically renders pages and runs Smart OCR.
    4. Detects graphical medical content (corneal topography, charts, color maps, ECG).
    5. Returns unified text, page previews, document type, and extraction metadata.
    """
    pdf_bytes = _pdf_source_to_bytes(pdf_source)
    if not pdf_bytes:
        return {
            "success": False,
            "text": "",
            "page_count": 0,
            "is_scanned": False,
            "has_images": False,
            "doc_type": "Invalid",
            "extraction_method": "None",
            "page_previews": [],
            "graphical_findings": None,
            "error": "The uploaded PDF file is empty or invalid.",
        }

    # Step 1: Digital text extraction attempt via pypdf
    digital_text = ""
    page_count = 0
    is_encrypted = False

    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(pdf_bytes))
        if getattr(reader, "is_encrypted", False):
            try:
                reader.decrypt("")
            except Exception:
                is_encrypted = True

        if not is_encrypted:
            page_count = len(reader.pages)
            if page_count > 0:
                pages_text = []
                for idx, p in enumerate(reader.pages, 1):
                    t = p.extract_text() or ""
                    pages_text.append(f"--- Page {idx} ---\n{t.strip()}")
                digital_text = "\n\n".join(pages_text).strip()
    except Exception:
        pass

    meaningful_digital_chars = re.sub(r"[\s\r\n\t]", "", digital_text)

    # Step 2: Render page previews for UI verification (safe limit: 10 pages)
    previews = []
    try:
        previews = get_pdf_page_previews(pdf_bytes, max_pages=10)
    except Exception:
        pass

    # Step 3: If selectable text is sufficient, use digital extraction
    if len(meaningful_digital_chars) >= 80:
        graphical_findings = detect_graphical_findings(digital_text, filename)
        doc_type = "Graphical Diagnostic Report" if graphical_findings and graphical_findings.get("has_graphical_content") else "Digital PDF"
        return {
            "success": True,
            "text": digital_text,
            "page_count": page_count or len(previews) or 1,
            "is_scanned": False,
            "has_images": bool(previews),
            "doc_type": doc_type,
            "extraction_method": "PDF Text Extraction (Selectable Digital Text)",
            "page_previews": previews,
            "graphical_findings": graphical_findings,
            "error": None,
        }

    # Step 4: Digital text missing or insufficient (< 80 chars) -> Activate Smart OCR Pipeline
    rendered_images = render_pdf_to_images(pdf_bytes, dpi=180, max_pages=10)
    if not rendered_images and not previews:
        # Document cannot be parsed as PDF
        return {
            "success": False,
            "text": "",
            "page_count": page_count,
            "is_scanned": False,
            "has_images": False,
            "doc_type": "Corrupted PDF",
            "extraction_method": "Failed",
            "page_previews": [],
            "graphical_findings": None,
            "error": "Failed to parse PDF document: Corrupted or unreadable binary stream.",
        }

    ocr_pages_text = []
    all_ocr_lines = []
    for idx, img in enumerate(rendered_images, 1):
        ocr_res = run_ocr_on_image(img)
        page_txt = ocr_res["text"].strip()
        if page_txt:
            ocr_pages_text.append(f"--- Page {idx} ---\n{page_txt}")
            for line in ocr_res["lines"]:
                line["page"] = idx
                all_ocr_lines.append(line)

    combined_ocr_text = "\n\n".join(ocr_pages_text).strip()
    meaningful_ocr_chars = re.sub(r"[\s\r\n\t]", "", combined_ocr_text)

    # Check if OCR succeeded
    if len(meaningful_ocr_chars) >= 20:
        graphical_findings = detect_graphical_findings(combined_ocr_text, filename)
        doc_type = "Graphical Diagnostic Report" if graphical_findings and graphical_findings.get("has_graphical_content") else "Scanned / Image-Based PDF"
        method = "Hybrid OCR & Graphical Analysis" if doc_type == "Graphical Diagnostic Report" else "Smart OCR (Scanned / Image Document)"

        return {
            "success": True,
            "text": combined_ocr_text,
            "page_count": len(rendered_images) or page_count or 1,
            "is_scanned": True,
            "has_images": True,
            "doc_type": doc_type,
            "extraction_method": method,
            "page_previews": previews,
            "graphical_findings": graphical_findings,
            "error": None,
        }

    # If document has zero pages or both text and OCR yielded nothing (e.g. blank page)
    actual_pages = len(rendered_images) or page_count or 0
    return {
        "success": False,
        "text": "",
        "page_count": actual_pages,
        "is_scanned": True,
        "has_images": bool(rendered_images),
        "doc_type": "Blank / Unreadable Document",
        "extraction_method": "Smart OCR (No readable text detected)",
        "page_previews": previews,
        "graphical_findings": None,
        "error": (
            "No selectable digital text could be extracted from this PDF. "
            "Smart OCR scanned the pages but could not detect readable characters or numbers. "
            "Please ensure the document is clearly illuminated and unblurred."
        ),
    }


def extract_text_from_pdf(pdf_source: Any) -> Dict[str, Any]:
    """
    Backwards-compatible wrapper preserving Phase 5 interface while supporting Smart OCR.
    """
    res = extract_text_and_visual_data(pdf_source)
    return {
        "success": res["success"],
        "text": res["text"],
        "page_count": res["page_count"],
        "is_scanned": res["is_scanned"],
        "error": res["error"],
    }


# ─── 4. Graphical Findings & Corneal Topography Detection ────────────────────

def detect_graphical_findings(text: str, filename: str = "") -> Optional[Dict[str, Any]]:
    """
    Identify graphical charts, color-coded maps, legends, and ophthalmology / corneal topography.
    """
    combined = f"{filename} {text}".lower()

    # Corneal Topography / Ophthalmology markers
    is_topography = any(term in combined for term in [
        "topography", "corneal", "pentacam", "orbscan", "sirius", "galilei",
        "keratometry", "simk", "k1", "k2", "kmax", "pachymetry", "axial map",
        "tangential map", "elevation map", "refractive map", "cornea", "keratoconus"
    ])

    # General chart / ECG markers
    is_ecg = any(term in combined for term in ["ecg", "ekg", "electrocardiogram", "rhythm strip", "pr interval", "qrs duration", "qt/qtc"])
    is_chart = any(term in combined for term in ["chart", "graph", "histogram", "trend analysis", "reference curve"])

    if not (is_topography or is_ecg or is_chart):
        return None

    findings = {
        "has_graphical_content": True,
        "specialty": "corneal_topography" if is_topography else ("ecg" if is_ecg else "graphical_chart"),
        "detected_elements": [],
        "scale_readability": "Uncertain",
        "od_present": "od" in combined or "right eye" in combined,
        "os_present": "os" in combined or "left eye" in combined,
        "clinical_safety_notice": (
            "Graphical and color-coded map patterns (such as corneal curvature or elevation maps) "
            "require in-person clinical interpretation by a qualified specialist (e.g. ophthalmologist). "
            "MEDICARE does not diagnose keratoconus or any condition solely from graphical patterns."
        ),
    }

    if is_topography:
        findings["detected_elements"].extend([
            "Corneal Curvature / Power Map",
            "Corneal Pachymetry (Thickness) Map",
            "Simulated Keratometry (SimK)",
        ])
        if "axial" in combined:
            findings["detected_elements"].append("Axial / Sagittal Curvature Map")
        if "tangential" in combined:
            findings["detected_elements"].append("Tangential / Instantaneous Curvature Map")
        if "elevation" in combined:
            findings["detected_elements"].append("Anterior/Posterior Elevation Map")

        # Color scale readability
        if "d" in combined or "diopter" in combined or "step" in combined:
            findings["scale_readability"] = "Dioptric color scale detected (Standard 0.5D / 1.0D steps)"
        else:
            findings["scale_readability"] = "Color scale legend present but intervals partially readable"

    elif is_ecg:
        findings["detected_elements"].extend([
            "12-Lead ECG Voltage Traces",
            "Heart Rate & Rhythm Calculation",
            "P-QRS-T Interval Measurements",
        ])
    elif is_chart:
        findings["detected_elements"].append("Laboratory Trend Chart / Graphical Distribution")

    return findings


def extract_corneal_topography_measurements(text: str) -> List[Dict[str, Any]]:
    """
    Specifically parse Right Eye (OD) and Left Eye (OS) measurements from corneal topography reports.
    """
    measurements = []

    # Detect OD and OS regions
    od_block = ""
    os_block = ""

    od_match = re.search(r"(?:OD|Right\s*Eye)[\s\S]*?(?=(?:OS|Left\s*Eye)|$)", text, re.IGNORECASE)
    os_match = re.search(r"(?:OS|Left\s*Eye)[\s\S]*?$", text, re.IGNORECASE)

    if od_match:
        od_block = od_match.group(0)
    if os_match:
        os_block = os_match.group(0)

    targets = [
        ("K1", ["k1", "flat k", "sim k1", "simk k1", "simkk1", "k1 flat"], "D"),
        ("K2", ["k2", "steep k", "sim k2", "simk k2", "simkk2", "k2 steep"], "D"),
        ("Km", ["km", "mean k", "sim km", "simk km", "simkkm"], "D"),
        ("Kmax", ["kmax", "max k", "k max"], "D"),
        ("Cyl / Astig", ["cyl", "astig", "cylinder"], "D"),
        ("CCT / Pachymetry", ["cct", "thk", "pachymetry", "thickness", "thinnest"], "um"),
        ("Pupil Diameter", ["pupil", "pupil diam"], "mm"),
    ]

    def _search_block(block: str, eye_label: str):
        for name, aliases, unit in targets:
            for alias in aliases:
                pattern = rf"(?:^|[^\w])(?:{re.escape(alias)})[\s:=]+([0-9]{{1,3}}(?:\.[0-9]{{1,2}})?)"
                m = re.search(pattern, block, re.IGNORECASE)
                if m:
                    val = m.group(1)
                    # Check if already added
                    if not any(item["test_name"] == f"{eye_label} {name}" for item in measurements):
                        cls = classify_test_result(name, val, report_unit=unit)
                        measurements.append({
                            "test_name": f"{eye_label} {name}",
                            "value": val,
                            "unit": unit,
                            "reference_range": cls["effective_range"],
                            "flag": cls["status"],
                            "status": cls["status"],
                            "range_source": cls["range_source"],
                            "source_url": cls.get("source_url"),
                            "retrieval_date": cls.get("retrieval_date"),
                            "population": cls.get("population"),
                            "interval_type": cls.get("interval_type"),
                            "clinical_decision_thresholds": cls.get("clinical_decision_thresholds", []),
                            "source_note": cls.get("source_note"),
                            "conflict_note": cls.get("conflict_note"),
                            "confidence_status": cls["confidence_status"],
                            "category": f"Ophthalmology ({eye_label})",
                            "method": "Smart OCR & Topography Extraction",
                            "eye": eye_label,
                        })
                    break

    if od_block:
        _search_block(od_block, "OD (Right Eye)")
    if os_block:
        _search_block(os_block, "OS (Left Eye)")

    # If no separate blocks were found, search overall text
    if not measurements:
        _search_block(text, "Cornea")

    return measurements


# ─── 5. Structured Data Extraction & Reference Range Integration ──────────────

EXTRACTION_SYSTEM_PROMPT = """You are MEDICARE's strict clinical data extractor.
Your task is to extract all medical test results, measurements, reference ranges, and report metadata from the provided report text into structured JSON.

CRITICAL MEDICAL EXTRACTION RULES:
1. ONLY extract laboratory test names, measured values, units, reference ranges, and flags that appear directly in the provided text.
2. If this is a Corneal Topography report, identify OD (Right Eye) and OS (Left Eye) separately. Extract K1, K2, Km, Kmax, Astigmatism (Cyl), and Pachymetry (CCT) when visible.
3. NEVER invent, extrapolate, guess, or hallucinate missing values, reference ranges, units, or test names.
4. If a reference range is not stated in the report, output null (do NOT invent one).
5. If a unit is not stated, output null.
6. Return ONLY a single valid JSON object with these keys:
{
  "report_title": "string",
  "report_date": "string or null",
  "patient_name": "string or null",
  "laboratory_name": "string or null",
  "tests": [
    {
      "test_name": "string",
      "value": "string",
      "unit": "string or null",
      "reference_range": "string or null",
      "flag": "Normal | High | Low | Abnormal | Critical | Not specified",
      "category": "string"
    }
  ]
}"""


def _fallback_extract_lab_data(
    pdf_text: str,
    filename: str = "",
    patient_context: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Deterministic multi-line and single-line extractor for laboratory & diagnostic reports.
    Handles table blocks (Test / Result / Unit / Reference Range), comma formatted numbers,
    explicit flags ((H), (L), *), and metadata parsing without requiring LLM calls.
    """
    title = Path(filename).stem.replace("_", " ").title() if filename else "Medical Laboratory Report"
    if "topography" in pdf_text.lower() or "corne" in pdf_text.lower():
        title = "Corneal Topography & Eye Examination Report"

    # Date extraction
    date_match = re.search(
        r"(?:Report\s*Date|Date\s*of\s*Report|Collection\s*Date|Exam\s*Date|Date):\s*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}(?:\s+[0-9]{1,2}:[0-9]{2}(?:\s*[APap][Mm])?)?|[A-Za-z]+\s+[0-9]{1,2},?\s+[0-9]{4})",
        pdf_text,
        re.IGNORECASE,
    )
    report_date = date_match.group(1).strip() if date_match else None

    # Patient name
    name_match = re.search(
        r"(?:Patient\s*Name|Patient|Name):\s*([A-Za-z\s\.\,\-\(\)]+?)(?:\s{2,}|\n|$)",
        pdf_text,
        re.IGNORECASE,
    )
    patient_name = name_match.group(1).strip() if name_match else None

    # Patient age and sex
    patient_age = None
    patient_sex = None
    age_sex_match = re.search(
        r"(?:Age\s*/\s*Sex|Age\s*and\s*Sex|Age|Sex):\s*([0-9]{1,3})?\s*(?:Years|Yrs|Y)?\s*(?:/|,|-)?\s*(Male|Female|M|F)?",
        pdf_text,
        re.IGNORECASE,
    )
    if age_sex_match:
        if age_sex_match.group(1):
            try:
                patient_age = int(age_sex_match.group(1))
            except ValueError:
                pass
        if age_sex_match.group(2):
            s_raw = age_sex_match.group(2).lower()
            patient_sex = "Male" if s_raw.startswith("m") else ("Female" if s_raw.startswith("f") else None)

    # Laboratory / Clinic name
    lab_match = re.search(
        r"^(?:[A-Za-z0-9\s\,\&\-]+?(?:DIAGNOSTICS|LABORATORY|PATHOLOGY|HOSPITAL|CLINIC|HEALTHCARE)[A-Za-z0-9\s\,\&\-]*)",
        pdf_text,
        re.MULTILINE | re.IGNORECASE,
    )
    lab_name = lab_match.group(0).strip() if lab_match else None

    tests = []
    seen_tests = set()

    # Check for corneal topography first
    corneal_items = extract_corneal_topography_measurements(pdf_text)
    if corneal_items:
        for ci in corneal_items:
            n_key = re.sub(r"[^\w]", "", ci.get("test_name", "").lower())
            if n_key and n_key not in seen_tests:
                seen_tests.add(n_key)
                tests.append(ci)

    # 1. Multi-line Table Block Parser
    lines = [ln.strip() for ln in pdf_text.splitlines() if ln.strip()]
    i = 0
    current_category = "Laboratory Findings"

    def _is_table_header(idx: int) -> bool:
        if idx + 3 < len(lines):
            l0 = lines[idx].lower()
            l1 = lines[idx+1].lower()
            l2 = lines[idx+2].lower()
            l3 = lines[idx+3].lower()
            return (
                ("test" in l0 or "investigation" in l0 or "parameter" in l0)
                and ("result" in l1 or "observed" in l1 or "value" in l1)
                and ("unit" in l2 or "-" in l2 or "range" in l2)
            )
        return False

    while i < len(lines):
        line = lines[i]

        # Category headers
        if (
            line.isupper()
            and any(k in line for k in ["SEROLOGY", "COUNT", "FUNCTION", "PANEL", "PROFILE", "DLC", "CBC", "CHEMISTRY", "HEMATOLOGY", "LIPID", "METABOLIC", "URINALYSIS"])
            and len(line) < 60
        ):
            current_category = line.title()
            i += 1
            continue

        if _is_table_header(i):
            i += 4
            while i + 3 < len(lines):
                c_line = lines[i]
                if (
                    c_line.isupper()
                    and any(k in c_line for k in ["SEROLOGY", "COUNT", "FUNCTION", "PANEL", "PROFILE", "DLC", "CBC", "INTERPRETATION", "COMMENTS", "NOTE", "DISCLAIMER"])
                    and len(c_line) < 60
                ):
                    break
                if any(c_line.lower().startswith(p) for p in ["key:", "dr.", "md ", "lab ", "sample ", "verified", "---", "end of report"]):
                    break
                if _is_table_header(i):
                    break

                raw_name = lines[i]
                raw_val = lines[i+1]
                raw_unit = lines[i+2]
                raw_ref = lines[i+3]

                if raw_unit in ("-", "--", "nil", "none"):
                    raw_unit = None

                # Extract explicit flag annotations like (H), (L), (C), *
                flag = None
                clean_val = raw_val
                m_flag = re.search(r"\(([HLCN])\)", raw_val, re.I)
                if m_flag:
                    f_char = m_flag.group(1).upper()
                    flag = "High" if f_char == "H" else ("Low" if f_char == "L" else ("Critical" if f_char == "C" else "Normal"))
                    clean_val = re.sub(r"\s*\([HLCN]\)", "", raw_val).strip()

                norm_key = re.sub(r"[^\w]", "", raw_name.lower())
                if norm_key and norm_key not in seen_tests and len(raw_name) >= 2:
                    seen_tests.add(norm_key)
                    cls = classify_test_result(
                        raw_name,
                        clean_val,
                        report_range=raw_ref,
                        report_unit=raw_unit,
                        patient_context=patient_context,
                        explicit_flag=flag,
                    )
                    tests.append({
                        "test_name": raw_name,
                        "value": clean_val,
                        "unit": raw_unit or cls["effective_unit"],
                        "reference_range": cls["effective_range"],
                        "flag": flag or cls["status"],
                        "status": cls["status"],
                        "range_source": cls["range_source"],
                        "source_url": cls.get("source_url"),
                        "retrieval_date": cls.get("retrieval_date"),
                        "population": cls.get("population"),
                        "interval_type": cls.get("interval_type"),
                        "clinical_decision_thresholds": cls.get("clinical_decision_thresholds", []),
                        "source_note": cls.get("source_note"),
                        "conflict_note": cls.get("conflict_note"),
                        "confidence_status": cls["confidence_status"],
                        "category": current_category,
                        "method": "PDF / Multi-line Table Extraction",
                    })
                i += 4
            continue

        i += 1

    # 2. Horizontal Single-line Regex Parser (supports comma formatted values)
    single_line_pattern = re.compile(
        r"^([A-Za-z][A-Za-z0-9\s\(\)\-\,\/]{2,40}?)\s{2,}"
        r"([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?|[><]\s*[0-9]+(?:\.[0-9]+)?|Negative|Positive|Normal|Abnormal)\s*"
        r"(?:\(([HLCN])\))?\s*"
        r"([a-zA-Z\%\/\^0-9\*\<\>\_\-]+(?:\s*[a-zA-Z\%\/\^0-9\*\<\>\_\-]+)?)?\s*"
        r"(?:([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]+)?\s*[\-\–]\s*[0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?\s*[\-\–]\s*[0-9]+(?:\.[0-9]+)?|[><]\s*[0-9]+(?:\.[0-9]+)?|Negative|Positive|Normal))?\s*"
        r"(Low|High|Normal|Abnormal|Critical|\*)?$",
        re.MULTILINE | re.IGNORECASE,
    )

    for m in single_line_pattern.finditer(pdf_text):
        raw_name = m.group(1).strip()
        raw_val = m.group(2).strip()
        inline_flag = m.group(3)
        raw_unit = m.group(4).strip() if m.group(4) else None
        raw_ref = m.group(5).strip() if m.group(5) else None
        trailing_flag = m.group(6).strip().capitalize() if m.group(6) else None

        if len(raw_name) < 3 or raw_name.lower() in ("test name", "parameter", "investigation", "reference range", "result"):
            continue

        norm_key = re.sub(r"[^\w]", "", raw_name.lower())
        if norm_key in seen_tests:
            continue
        seen_tests.add(norm_key)

        flag = None
        if inline_flag:
            f_char = inline_flag.upper()
            flag = "High" if f_char == "H" else ("Low" if f_char == "L" else ("Critical" if f_char == "C" else "Normal"))
        elif trailing_flag:
            flag = trailing_flag

        cls = classify_test_result(
            raw_name,
            raw_val,
            report_range=raw_ref,
            report_unit=raw_unit,
            patient_context=patient_context,
            explicit_flag=flag,
        )

        tests.append({
            "test_name": raw_name,
            "value": raw_val,
            "unit": raw_unit or cls["effective_unit"],
            "reference_range": cls["effective_range"],
            "flag": flag or cls["status"],
            "status": cls["status"],
            "range_source": cls["range_source"],
            "source_url": cls.get("source_url"),
            "retrieval_date": cls.get("retrieval_date"),
            "population": cls.get("population"),
            "interval_type": cls.get("interval_type"),
            "clinical_decision_thresholds": cls.get("clinical_decision_thresholds", []),
            "source_note": cls.get("source_note"),
            "conflict_note": cls.get("conflict_note"),
            "confidence_status": cls["confidence_status"],
            "category": "Laboratory Findings",
            "method": "PDF / Tabular Line Extraction",
        })

    return {
        "report_title": title,
        "report_date": report_date,
        "patient_name": patient_name,
        "patient_age": patient_age,
        "patient_sex": patient_sex,
        "laboratory_name": lab_name,
        "tests": tests,
    }


def extract_structured_lab_data(
    pdf_text: str,
    filename: str = "",
    patient_context: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Extract structured medical measurements and apply automatic reference range detection.
    Combines AI-assisted extraction with deterministic fallback validation.
    """
    if not pdf_text or not pdf_text.strip():
        return _fallback_extract_lab_data(pdf_text, filename, patient_context)

    # Always compute deterministic extraction as high-reliability baseline
    fallback_data = _fallback_extract_lab_data(pdf_text, filename, patient_context)

    if not is_api_key_configured():
        return fallback_data

    # Use Groq LLM for comprehensive clinical parsing
    messages = [
        {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Document Filename: {filename}\n\nReport Text:\n{pdf_text[:4500]}",
        },
    ]

    try:
        raw = chat_completion(messages, max_tokens=4096)
        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            data = json.loads(json_match.group())
            tests = data.get("tests", [])

            # Apply automatic reference range detection and classification to every test
            enriched_tests = []
            for t in tests:
                t_name = t.get("test_name", "")
                t_val = str(t.get("value", "")).strip()
                t_unit = t.get("unit")
                t_ref = t.get("reference_range")
                t_flag = t.get("flag")

                # Clean flag from value if present
                m_flag = re.search(r"\(([HLCN])\)", t_val, re.I)
                clean_val = t_val
                if m_flag:
                    f_char = m_flag.group(1).upper()
                    t_flag = "High" if f_char == "H" else ("Low" if f_char == "L" else ("Critical" if f_char == "C" else "Normal"))
                    clean_val = re.sub(r"\s*\([HLCN]\)", "", t_val).strip()

                cls = classify_test_result(
                    t_name,
                    clean_val,
                    report_range=t_ref,
                    report_unit=t_unit,
                    patient_context=patient_context,
                    explicit_flag=t_flag,
                )

                enriched_tests.append({
                    "test_name": t_name,
                    "value": clean_val,
                    "unit": t_unit or cls["effective_unit"],
                    "reference_range": cls["effective_range"],
                    "flag": t_flag or cls["status"],
                    "status": cls["status"],
                    "range_source": cls["range_source"],
                    "source_url": cls.get("source_url"),
                    "retrieval_date": cls.get("retrieval_date"),
                    "population": cls.get("population"),
                    "interval_type": cls.get("interval_type"),
                    "clinical_decision_thresholds": cls.get("clinical_decision_thresholds", []),
                    "source_note": cls.get("source_note"),
                    "conflict_note": cls.get("conflict_note"),
                    "confidence_status": cls["confidence_status"],
                    "category": t.get("category", "General"),
                    "method": "AI Assisted Extraction & Clinical Range Lookup",
                })

            # If fallback extracted more tests than LLM, prefer the complete fallback data
            if len(fallback_data.get("tests", [])) > len(enriched_tests):
                return fallback_data

            data["tests"] = enriched_tests
            # Preserve header metadata if LLM missed it
            if not data.get("report_date") and fallback_data.get("report_date"):
                data["report_date"] = fallback_data["report_date"]
            if not data.get("patient_name") and fallback_data.get("patient_name"):
                data["patient_name"] = fallback_data["patient_name"]
            if fallback_data.get("patient_age"):
                data["patient_age"] = fallback_data["patient_age"]
            if fallback_data.get("patient_sex"):
                data["patient_sex"] = fallback_data["patient_sex"]
            return data

        return fallback_data
    except Exception:
        return fallback_data


# ─── 6. Personal Health Action Plan ──────────────────────────────────────────

ACTION_PLAN_SYSTEM_PROMPT = """You are MEDICARE's clinical health communication assistant.
Your task is to generate a personalized, educational, and medically safe Personal Health Action Plan based on structured laboratory or diagnostic report findings.

CRITICAL CLINICAL SAFETY RULES:
1. INFORMATIONAL ONLY: Clarify that findings reflect laboratory/diagnostic measurements and are NOT a medical diagnosis.
2. NO PRESCRIBING: NEVER prescribe medications, specify dosages, or advise stopping/changing prescribed treatments.
3. 3 PRIORITY TIERS (Mandatory in 'priority_assessment'):
   - 'within_reference_range': items where values match standard intervals.
   - 'follow_up_recommended': items outside standard reference intervals or warranting routine physician review.
   - 'prompt_medical_review': critical/panic values requiring prompt evaluation.
4. QUESTIONS FOR DOCTOR: 3-5 specific questions the patient should ask their physician (including lifestyle factors, repeat testing).
5. INTERACTIVE CHECKLIST: 4-6 practical, actionable steps for the patient.

Return ONLY a single valid JSON object:
{
  "important_findings": "Plain English summary of findings without diagnosing diseases...",
  "priority_assessment": {
    "within_reference_range": [{"test_name": "...", "finding": "..."}],
    "follow_up_recommended": [{"test_name": "...", "finding": "...", "reason": "..."}],
    "prompt_medical_review": [{"test_name": "...", "finding": "...", "reason": "..."}],
    "limitations_note": "A single test does not constitute a clinical diagnosis..."
  },
  "recommended_next_steps": ["Step 1...", "Step 2..."],
  "doctor_questions": ["Question 1...", "Question 2..."],
  "checklist": [{"id": 0, "text": "Task...", "completed": false}]
}"""


def _fallback_generate_action_plan(extracted_data: dict, user_profile: Optional[dict] = None) -> dict:
    """Deterministic fallback action plan generator."""
    tests = extracted_data.get("tests", [])

    within_range = []
    follow_up = []
    prompt_review = []

    for t in tests:
        name = t.get("test_name", "Test")
        val = t.get("value", "")
        unit = t.get("unit", "")
        unit_str = f" {unit}" if unit and unit != "Not specified" else ""
        ref = t.get("reference_range", "Not specified")
        flag = (t.get("flag") or t.get("status") or "").lower()

        if "critical" in flag or "panic" in flag:
            prompt_review.append({
                "test_name": name,
                "finding": f"Reported value: {val}{unit_str} (Reference: {ref})",
                "reason": "Flagged as critical; warrants prompt evaluation by your healthcare provider.",
            })
        elif "high" in flag or "low" in flag or "abnormal" in flag:
            follow_up.append({
                "test_name": name,
                "finding": f"Reported value: {val}{unit_str} (Reference: {ref})",
                "reason": f"Result is outside stated reference range ({flag.capitalize()}). Discuss with your doctor to explore physiological context or repeat testing.",
            })
        else:
            within_range.append({
                "test_name": name,
                "finding": f"Reported value: {val}{unit_str} is within reference range ({ref}).",
            })

    if follow_up or prompt_review:
        abnormal_names = [item["test_name"] for item in prompt_review + follow_up]
        findings_summary = (
            f"The report includes {len(tests)} measured parameters. "
            f"While several results are within reference limits, the following showed values outside standard range: "
            f"{', '.join(abnormal_names[:5])}. "
            "These findings reflect diagnostic measurements at the time of testing and do not represent a definitive medical diagnosis. "
            "Laboratory results must always be reviewed by a physician alongside your medical history and clinical presentation."
        )
    else:
        findings_summary = (
            f"All {len(tests)} evaluated parameters in this report appear to fall within their respective reference ranges. "
            "Normal findings are reassuring, but routine discussion with your healthcare provider during regular checkups is still recommended."
        )

    next_steps = [
        "Schedule a follow-up consultation with your primary healthcare provider to review this laboratory report in detail.",
        "Maintain your current prescribed medical routines. Do not stop, start, or adjust medication dosages without your doctor's explicit direction.",
        "Keep a printed or digital copy of this report accessible for your medical records and upcoming appointments.",
    ]
    if follow_up or prompt_review:
        next_steps.append("Discuss with your physician whether repeat testing or confirmatory panels are advised.")

    doctor_questions = [
        "What factors (such as recent diet, hydration, exercise, or acute stress) could have influenced these specific test results?",
        "Do you recommend repeating any of these tests or performing additional confirmatory panels?",
        "Given my current health history and lifestyle, what practical changes or monitoring schedule do you suggest?",
    ]

    checklist = [
        {"id": 0, "text": "Schedule an appointment with your doctor to review these laboratory results", "completed": False},
        {"id": 1, "text": "Save and download a copy of this report for your personal medical records", "completed": False},
        {"id": 2, "text": "Note down any symptoms, dietary changes, or medications to discuss with your provider", "completed": False},
        {"id": 3, "text": "Ask your doctor if repeat testing or follow-up laboratory work is advised", "completed": False},
    ]

    return {
        "important_findings": findings_summary,
        "priority_assessment": {
            "within_reference_range": within_range,
            "follow_up_recommended": follow_up,
            "prompt_medical_review": prompt_review,
            "limitations_note": (
                "Priority tiers are designed for educational organization and do not constitute clinical triage. "
                "Urgency is never determined by a high or low flag alone. Physical exam and clinical correlation are essential."
            ),
        },
        "recommended_next_steps": next_steps,
        "doctor_questions": doctor_questions,
        "checklist": checklist,
    }


def generate_personal_health_action_plan(
    extracted_data: dict,
    pdf_text: str,
    user_profile: Optional[dict] = None,
) -> dict:
    """
    Generate an AI-powered Personal Health Action Plan using Groq LLM with robust key normalization.
    """
    if not is_api_key_configured():
        return _fallback_generate_action_plan(extracted_data, user_profile)

    context_str = f"Document Data:\n{json.dumps(extracted_data, indent=2)}\n\nReport Raw Snippet:\n{pdf_text[:3000]}"
    if user_profile:
        context_str += f"\n\nPatient Context: Age/DOB: {user_profile.get('date_of_birth')}, Conditions: {user_profile.get('medical_conditions')}, Allergies: {user_profile.get('allergies')}"

    messages = [
        {"role": "system", "content": ACTION_PLAN_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Generate a personalized, medically responsible action plan based on these findings:\n\n{context_str}",
        },
    ]

    try:
        raw = chat_completion(messages)
        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            plan = json.loads(json_match.group())
            # Normalize priority_assessment keys to guarantee standard spelling
            if "priority_assessment" in plan and isinstance(plan["priority_assessment"], dict):
                p_assess = plan["priority_assessment"]
                # Handle follow-up key variations
                for alt_key in ["follow-up_recommended", "followup_recommended", "follow_up"]:
                    if alt_key in p_assess and "follow_up_recommended" not in p_assess:
                        p_assess["follow_up_recommended"] = p_assess.pop(alt_key)
                if "follow_up_recommended" not in p_assess:
                    p_assess["follow_up_recommended"] = []

                # Handle within_reference_range variations
                for alt_key in ["within-reference-range", "within_range", "normal_range"]:
                    if alt_key in p_assess and "within_reference_range" not in p_assess:
                        p_assess["within_reference_range"] = p_assess.pop(alt_key)
                if "within_reference_range" not in p_assess:
                    p_assess["within_reference_range"] = []

                # Handle prompt_medical_review variations
                for alt_key in ["prompt-medical-review", "prompt_review", "urgent_review"]:
                    if alt_key in p_assess and "prompt_medical_review" not in p_assess:
                        p_assess["prompt_medical_review"] = p_assess.pop(alt_key)
                if "prompt_medical_review" not in p_assess:
                    p_assess["prompt_medical_review"] = []

            # Ensure strict safety compliance in recommended_next_steps
            if "recommended_next_steps" in plan and isinstance(plan["recommended_next_steps"], list):
                steps_lower = " ".join(str(s) for s in plan["recommended_next_steps"]).lower()
                if "prescribe" in steps_lower and ("do not" not in steps_lower and "not prescribe" not in steps_lower):
                    plan["recommended_next_steps"].append(
                        "Do not start, stop, or modify prescribed treatments or medications without direct physician consultation."
                    )

            required_keys = ["important_findings", "priority_assessment", "recommended_next_steps", "doctor_questions", "checklist"]
            if all(k in plan for k in required_keys):
                for idx, item in enumerate(plan.get("checklist", [])):
                    item["id"] = idx
                    if "completed" not in item:
                        item["completed"] = False
                return plan

        return _fallback_generate_action_plan(extracted_data, user_profile)
    except Exception:
        return _fallback_generate_action_plan(extracted_data, user_profile)


# ─── 7. Unified Disease Risk & Parameter Interpretation Helpers ──────────────

def perform_disease_risk_assessment(
    extracted_data: dict,
    raw_report_text: str = "",
    patient_context: Optional[dict] = None,
) -> dict:
    """
    Unified entry point for AI-based Disease Risk Assessment.
    Analyzes combinations of related abnormal values into clinical patterns.
    """
    return assess_disease_risks(
        extracted_data=extracted_data,
        raw_report_text=raw_report_text,
        patient_context=patient_context,
    )


def generate_parameter_interpretations(test_items: List[dict]) -> List[dict]:
    """
    Generate structured, educational parameter interpretations for all extracted tests.
    Clearly distinguishes extracted report facts from educational interpretations.
    """
    if not test_items:
        return []
    return [generate_parameter_interpretation(t) for t in test_items]

