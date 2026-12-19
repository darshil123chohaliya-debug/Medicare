"""
MEDICARE — Medical Document Analyzer Page (Phase 5 Upgraded)
Smart OCR, Scanned PDF, Intelligent Reference Range Engine & AI-Based Disease Risk Assessment.

Features:
1. Hybrid PDF Extraction Pipeline (Digital PDF text, Scanned PDF Smart OCR, High-DPI page preview).
2. Intelligent Reference Range Evaluation (Report-printed priority, verified clinical databases,
   demographic matching, unit conversion, clinical decision thresholds vs laboratory intervals).
3. AI-Based Disease Risk Assessment (Multi-parameter clinical pattern recognition, combinations of
   related abnormal values, pertinent normal findings, missing evidence, no fabricated percentages).
4. AI Medical Report Interpretation (Parameter-by-parameter plain language explanations, influencing factors).
5. Patient Context Integration (Demographics, symptoms, duration, existing conditions, medications).
6. 13-Section Structured Output inside the existing Medical Document Analyzer.
7. Persistent Saved Reports History with full backward compatibility and user data isolation.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
import streamlit as st

from database.db_manager import (
    save_medical_report,
    get_saved_medical_reports,
    get_saved_medical_report_by_id,
    update_saved_report_checklist,
    delete_saved_medical_report,
)
from services.report_analysis_service import (
    extract_text_and_visual_data,
    extract_text_from_pdf,
    extract_structured_lab_data,
    generate_personal_health_action_plan,
    perform_disease_risk_assessment,
    generate_parameter_interpretations,
)
from services.disease_risk_service import (
    assess_disease_risks,
    generate_parameter_interpretation,
    perform_deterministic_disease_risk_assessment,
)
from ui.components.header import render_top_header
from ui.components.cards import render_empty_state


def _format_timestamp(ts_str: Optional[str]) -> str:
    if not ts_str:
        return "Unknown Date"
    try:
        dt = datetime.fromisoformat(ts_str)
        return dt.strftime("%b %d, %Y • %I:%M %p")
    except Exception:
        return str(ts_str)[:16]


def _render_status_badge(status: str) -> str:
    """Format accessible status indicator badges for test results."""
    st_clean = (status or "Unable to Evaluate").strip()
    st_lower = st_clean.lower()

    if "critical" in st_lower or "panic" in st_lower:
        return "🚨 **Potentially Critical**"
    elif "within" in st_lower or "normal" in st_lower or "negative" in st_lower:
        return "🟢 **Normal**"
    elif "high" in st_lower or "positive" in st_lower:
        return "🔴 **High**"
    elif "low" in st_lower:
        return "🔵 **Low**"
    elif "abnormal" in st_lower:
        return "🟠 **Abnormal**"
    else:
        return "⚪ **Unable to Evaluate**"


def _calculate_age(dob_str: Optional[str]) -> Optional[int]:
    """Calculate age from date of birth string if valid."""
    if not dob_str:
        return None
    try:
        dob = datetime.strptime(str(dob_str)[:10], "%Y-%m-%d")
        today = datetime.today()
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    except Exception:
        return None


def render_document_page(current_user: Optional[dict]) -> None:
    """
    Renders the complete Upgraded Medical Document Analyzer workspace.
    Preserves exact feature name, sidebar navigation, and MEDICARE design system.
    """
    user_id = st.session_state.get("medicare_user_id") or (current_user.get("id") if current_user else None)
    user_name = (
        st.session_state.get("medicare_full_name")
        or (current_user.get("full_name") if current_user else None)
        or st.session_state.get("medicare_username")
        or "Patient"
    )

    # ── Top Header (Exact Title & Navigation Preserved) ─────────────────────────
    render_top_header(
        title="Medical Document Analyzer",
        description="Smart OCR, intelligent reference range evaluation, and AI-based disease risk assessment.",
        user_name=user_name,
        show_profile_shortcut=True,
    )

    if not user_id:
        st.warning("Please sign in to analyze and securely save your medical documents.")
        return

    # ── Medical Informational Disclaimer Banner ───────────────────────────────
    st.markdown(
        """
        <div style="background:rgba(22, 140, 131, 0.12); border:1px solid rgba(85, 214, 194, 0.28);
                    border-radius:10px; padding:0.85rem 1.1rem; margin-bottom:1.25rem;">
            <div style="display:flex; align-items:flex-start; gap:0.75rem;">
                <span style="font-size:1.3rem; line-height:1.2;">🩺</span>
                <div style="font-size:0.83rem; color:var(--text-primary); line-height:1.5;">
                    <strong style="color:var(--soft-cyan);">Medical Informational Disclaimer:</strong>
                    This Medical Document Analyzer is an <strong>educational and medical decision-support tool</strong>,
                    NOT a diagnostic replacement for a licensed physician. It does not provide definitive medical diagnoses
                    or prescribe medication. Laboratory reference intervals and diagnostic patterns require in-person clinical
                    correlation by a qualified healthcare professional. Never stop or alter prescribed medications without medical advice.
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Initialize Session State for Active Report ────────────────────────────
    if "doc_active_report" not in st.session_state:
        st.session_state["doc_active_report"] = None

    active_report = st.session_state["doc_active_report"]

    # ── Patient Context Extraction (Demographics & Missing Information) ───────
    profile_age = _calculate_age(current_user.get("date_of_birth") if current_user else None)
    profile_gender = current_user.get("gender") if current_user else None
    profile_conditions = current_user.get("medical_conditions") if current_user else None
    profile_allergies = current_user.get("allergies") if current_user else None

    # ── Section 1: Upload Medical Report & Patient Context ────────────────────
    with st.container(border=True):
        st.markdown("### 📤 Upload Medical Report")
        st.caption(
            "Upload any medical report (PDF). Supports **Digital PDFs**, **Scanned Documents**, "
            "**Photographed Lab Reports**, and **Graphical Diagnostic Reports** (e.g. CBC, Metabolic Panels, Corneal Topography, ECG)."
        )

        col_upload, col_action = st.columns([3, 1.2])

        with col_upload:
            uploaded_pdf = st.file_uploader(
                "Choose a Medical Report (PDF)",
                type=["pdf"],
                key="doc_analyzer_pdf_file_uploader",
                help="Supports digital PDFs, scanned PDFs, and graphical diagnostic reports.",
                label_visibility="collapsed",
            )

        with col_action:
            st.markdown("<div style='height: 0.2rem;'></div>", unsafe_allow_html=True)
            analyze_clicked = st.button(
                "⚡ Analyze Report",
                key="doc_analyze_report_btn",
                use_container_width=True,
                type="primary",
                disabled=(uploaded_pdf is None),
            )

        # ── Patient Context Accordion (Asks only for missing information) ───────
        with st.expander("📋 Clinical & Patient Context (Optional — Tailors Reference Ranges & Risk Evaluation)", expanded=False):
            st.caption("Information already stored in your MEDICARE profile is automatically prefilled.")
            c_col1, c_col2, c_col3 = st.columns(3)

            with c_col1:
                ctx_age = st.number_input(
                    "Age (Years)",
                    min_value=1,
                    max_value=120,
                    value=int(profile_age) if profile_age else 35,
                    key="doc_ctx_age",
                    help="Used to calibrate age-specific clinical reference intervals.",
                )
                ctx_sex = st.selectbox(
                    "Biological Sex",
                    options=["Not specified", "Male", "Female"],
                    index=1 if profile_gender and str(profile_gender).lower() in ("m", "male") else (2 if profile_gender and str(profile_gender).lower() in ("f", "female") else 0),
                    key="doc_ctx_sex",
                    help="Matches sex-differentiated reference ranges (e.g. Hemoglobin, Uric Acid, Creatinine).",
                )

            with c_col2:
                ctx_symptoms = st.text_input(
                    "Patient-Reported Symptoms",
                    placeholder="e.g. fatigue, increased thirst, headache",
                    key="doc_ctx_symptoms",
                    help="Distinguished strictly from laboratory findings.",
                )
                ctx_duration = st.text_input(
                    "Symptom Duration",
                    placeholder="e.g. 2 weeks, 3 months",
                    key="doc_ctx_duration",
                )

            with c_col3:
                ctx_conditions = st.text_input(
                    "Existing Medical Conditions",
                    value=str(profile_conditions or "") if profile_conditions else "",
                    placeholder="e.g. hypertension, asthma",
                    key="doc_ctx_conditions",
                )
                ctx_medications = st.text_input(
                    "Relevant Medication History",
                    placeholder="e.g. metformin 500mg, lisinopril",
                    key="doc_ctx_medications",
                )

        # ── Execution Pipeline Upon Upload ────────────────────────────────────
        if analyze_clicked and uploaded_pdf is not None:
            with st.spinner("Executing Hybrid PDF Extraction, Intelligent Reference Range Engine & AI Disease Risk Assessment..."):
                # Strict single-report session isolation: clear any previous report state
                st.session_state["doc_active_report"] = None

                # Compile patient context dictionary
                patient_context = {
                    "age": ctx_age,
                    "gender": ctx_sex if ctx_sex != "Not specified" else profile_gender,
                    "symptoms": ctx_symptoms.strip() if ctx_symptoms else None,
                    "symptom_duration": ctx_duration.strip() if ctx_duration else None,
                    "medical_conditions": ctx_conditions.strip() if ctx_conditions else profile_conditions,
                    "medications": ctx_medications.strip() if ctx_medications else None,
                    "allergies": profile_allergies,
                }

                # Step 1: Hybrid PDF Extraction
                extraction = extract_text_and_visual_data(uploaded_pdf, filename=uploaded_pdf.name)

                if not extraction["success"]:
                    st.error(f"❌ {extraction['error']}")
                else:
                    raw_text = extraction["text"]
                    doc_type = extraction["doc_type"]
                    extraction_method = extraction["extraction_method"]
                    page_previews = extraction.get("page_previews", [])
                    graphical_findings = extraction.get("graphical_findings")

                    # Step 2: Structured extraction with intelligent reference range comparison
                    structured_data = extract_structured_lab_data(
                        raw_text,
                        filename=uploaded_pdf.name,
                        patient_context=patient_context,
                    )

                    # Auto-calibrate with extracted demographics if not manually specified
                    if structured_data.get("patient_age") and not ctx_age:
                        patient_context["age"] = structured_data["patient_age"]
                    if structured_data.get("patient_sex") and ctx_sex == "Not specified":
                        patient_context["gender"] = structured_data["patient_sex"]

                    test_items = structured_data.get("tests", [])

                    # Step 3: AI Medical Report Parameter Interpretations
                    param_interpretations = generate_parameter_interpretations(test_items)

                    # Step 4: AI Disease Risk Assessment (Combinations of findings)
                    disease_assessment = perform_disease_risk_assessment(
                        extracted_data=structured_data,
                        raw_report_text=raw_text,
                        patient_context=patient_context,
                    )

                    # Step 5: Personal Health Action Plan
                    action_plan = generate_personal_health_action_plan(
                        structured_data,
                        raw_text,
                        user_profile=patient_context,
                    )

                    checklist_state = action_plan.get("checklist", [])
                    report_title = structured_data.get("report_title") or f"Medical Report ({uploaded_pdf.name})"
                    report_date = structured_data.get("report_date")

                    # Step 6: Database Persistence with user ownership
                    saved_metadata = {
                        "doc_type": doc_type,
                        "extraction_method": extraction_method,
                        "page_count": extraction.get("page_count", 1),
                        "graphical_findings": graphical_findings,
                        "tests": test_items,
                        "parameter_interpretations": param_interpretations,
                    }

                    new_report_id = save_medical_report(
                        user_id=user_id,
                        report_title=report_title,
                        file_name=uploaded_pdf.name,
                        report_date=report_date,
                        extracted_text=raw_text,
                        extracted_data=saved_metadata,
                        action_plan=action_plan,
                        checklist_state=checklist_state,
                        disease_assessment=disease_assessment,
                        patient_context=patient_context,
                    )

                    # Step 7: Update Session State
                    st.session_state["doc_active_report"] = {
                        "id": new_report_id,
                        "file_name": uploaded_pdf.name,
                        "report_title": report_title,
                        "report_date": report_date,
                        "extracted_text": raw_text,
                        "doc_type": doc_type,
                        "extraction_method": extraction_method,
                        "page_count": extraction.get("page_count", 1),
                        "page_previews": page_previews,
                        "graphical_findings": graphical_findings,
                        "extracted_data": test_items,
                        "parameter_interpretations": param_interpretations,
                        "disease_assessment": disease_assessment,
                        "patient_context": patient_context,
                        "action_plan": action_plan,
                        "checklist_state": checklist_state,
                    }

                    st.toast("✅ Medical Report analyzed & saved successfully!", icon="🩺")
                    st.rerun()

    # ── Display Active Report Details (13 Standardized Sections) ──────────────
    if active_report:
        st.markdown("---")

        report_id = active_report.get("id")
        file_name = active_report.get("file_name", "document.pdf")
        report_title = active_report.get("report_title", "Medical Report")
        report_date_str = active_report.get("report_date") or "Not stated in report"

        # Handle backward compatibility
        raw_extracted_data = active_report.get("extracted_data", [])
        if isinstance(raw_extracted_data, dict):
            test_items = raw_extracted_data.get("tests", [])
            doc_type = active_report.get("doc_type") or raw_extracted_data.get("doc_type", "Medical Report")
            extraction_method = active_report.get("extraction_method") or raw_extracted_data.get("extraction_method", "PDF Text Extraction")
            graphical_findings = active_report.get("graphical_findings") or raw_extracted_data.get("graphical_findings")
            param_interpretations = active_report.get("parameter_interpretations") or raw_extracted_data.get("parameter_interpretations")
        else:
            test_items = raw_extracted_data
            doc_type = active_report.get("doc_type", "Medical Document")
            extraction_method = active_report.get("extraction_method", "Hybrid Medical Extraction")
            graphical_findings = active_report.get("graphical_findings")
            param_interpretations = active_report.get("parameter_interpretations")

        action_plan = active_report.get("action_plan", {})
        page_previews = active_report.get("page_previews", [])
        disease_assessment = active_report.get("disease_assessment")
        patient_ctx = active_report.get("patient_context", {})

        # Compute disease assessment or interpretations if reopening a legacy report
        if not disease_assessment or not isinstance(disease_assessment, dict):
            disease_assessment = perform_deterministic_disease_risk_assessment(test_items, patient_ctx)
        if not param_interpretations:
            param_interpretations = generate_parameter_interpretations(test_items)

        # ── Top Bar ───────────────────────────────────────────────────────────
        bar_col1, bar_col2 = st.columns([3, 1.2])
        with bar_col1:
            st.markdown(f"## 📄 {report_title}")
            st.caption(
                f"**File:** `{file_name}` • **Report Date:** `{report_date_str}` • "
                f"**Type:** `{doc_type}` • **Method:** `{extraction_method}`"
            )
        with bar_col2:
            st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
            if st.button("➕ Analyze Another PDF", key="btn_clear_active_report", use_container_width=True):
                st.session_state["doc_active_report"] = None
                st.rerun()

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 1: REPORT OVERVIEW
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 1. 📋 Report Overview")
            st.caption("Core document metadata, extraction diagnostics, and clinical patient context.")

            o_col1, o_col2, o_col3, o_col4 = st.columns(4)
            with o_col1:
                st.metric("Document Type", doc_type)
            with o_col2:
                st.metric("Parameters Extracted", len(test_items))
            with o_col3:
                st.metric("Page Count", active_report.get("page_count", len(page_previews) or 1))
            with o_col4:
                st.metric("Extraction Method", "Smart OCR" if "ocr" in extraction_method.lower() else "Digital Text")

            if patient_ctx and any(patient_ctx.values()):
                st.markdown("**Patient Context Applied:**")
                ctx_badges = []
                if patient_ctx.get("age"):
                    ctx_badges.append(f"Age: `{patient_ctx['age']} yrs`")
                if patient_ctx.get("gender"):
                    ctx_badges.append(f"Sex: `{patient_ctx['gender']}`")
                if patient_ctx.get("symptoms"):
                    ctx_badges.append(f"Symptoms: *{patient_ctx['symptoms']}* (Duration: {patient_ctx.get('symptom_duration', 'Unspecified')})")
                if patient_ctx.get("medical_conditions"):
                    ctx_badges.append(f"Known Conditions: `{patient_ctx['medical_conditions']}`")
                if patient_ctx.get("medications"):
                    ctx_badges.append(f"Medications: `{patient_ctx['medications']}`")
                st.markdown(" • ".join(ctx_badges))

            # Page previews (if present)
            if page_previews:
                with st.expander("👁️ View Original Uploaded PDF Document Pages", expanded=False):
                    if len(page_previews) == 1:
                        st.image(page_previews[0]["data_url"], caption="Page 1 of Uploaded Document", use_container_width=True)
                    else:
                        page_tabs = st.tabs([f"📄 Page {p['page']}" for p in page_previews])
                        for idx, tab in enumerate(page_tabs):
                            with tab:
                                st.image(page_previews[idx]["data_url"], caption=f"Page {page_previews[idx]['page']}", use_container_width=True)

            # Graphical Findings (if present)
            if graphical_findings:
                with st.expander("🗺️ Graphical & Diagnostic Findings (Curvature Maps / Charts)", expanded=False):
                    st.info(f"Specialty: `{graphical_findings.get('specialty')}` • Scale: {graphical_findings.get('scale_readability')}")
                    for el in graphical_findings.get("detected_elements", []):
                        st.markdown(f"• `{el}`")
                    if graphical_findings.get("clinical_safety_notice"):
                        st.caption(f"🛡️ {graphical_findings['clinical_safety_notice']}")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 2: EXTRACTED MEDICAL PARAMETERS
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 2. 📊 Extracted Medical Parameters (Extracted Results Table)")
            st.caption(
                "All parameters and measurements extracted from the report. "
                "Values are extracted strictly as printed without fabrication."
            )

            if not test_items or len(test_items) == 0:
                st.error("⚠️ **Report extraction failed. Medical findings could not be evaluated.**")
            else:
                unresolved = [
                    t for t in test_items
                    if t.get("confidence_status") == "Partially detected" or t.get("status") in ("Unable to Evaluate", "Cannot Determine")
                ]
                if unresolved and len(unresolved) < len(test_items):
                    st.warning("⚠️ **Partial extraction – some report parameters could not be evaluated.**")

                table_md = [
                    "| Parameter / Test | Measured Value | Unit | Status | Confidence | Category |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- |",
                ]
                for t in test_items:
                    t_name = str(t.get("test_name", "Test")).replace("|", "/")
                    val = str(t.get("value", "-")).replace("|", "/")
                    unit = str(t.get("unit") or "Not specified").replace("|", "/")
                    status_badge = _render_status_badge(t.get("status") or t.get("flag", ""))
                    conf = str(t.get("confidence_status") or "Clearly detected").replace("|", "/")
                    cat = str(t.get("category") or "General").replace("|", "/")
                    table_md.append(f"| **{t_name}** | `{val}` | {unit} | {status_badge} | {conf} | {cat} |")

                st.markdown("\n".join(table_md))

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 3: REFERENCE RANGE EVALUATION
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 3. 🔬 Intelligent Reference Range Evaluation")
            st.caption(
                "Priority 1: Report-printed ranges. Priority 2: Verified clinical databases (Mayo Clinic / ADA / AHA / KDIGO / AAO). "
                "Distinguishes Laboratory Reference Intervals from Clinical Decision Thresholds. Never invents ranges."
            )

            if not test_items:
                st.info("No parameters available for reference range evaluation.")
            else:
                ref_table_md = [
                    "| Parameter | Patient Value | Applicable Reference Range | Interval Type | Source & Verification | Range Source URL |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- |",
                ]
                for t in test_items:
                    t_name = str(t.get("test_name", "Test")).replace("|", "/")
                    val = str(t.get("value", "-")).replace("|", "/")
                    unit = str(t.get("unit") or "").replace("|", "/")
                    ref_range = str(t.get("reference_range") or "Reference Range Unavailable").replace("|", "/")
                    int_type = str(t.get("interval_type") or "Laboratory Reference Interval").replace("|", "/")
                    source = str(t.get("range_source") or "Report Printed Range").replace("|", "/")
                    pop = str(t.get("population") or "Adult Standard").replace("|", "/")
                    url = t.get("source_url")
                    url_str = f"[{url.split('//')[-1]}]({url})" if url else "Printed in Report"

                    ref_table_md.append(
                        f"| **{t_name}** | `{val} {unit}`.strip() | **{ref_range} {unit}**.strip() | *{int_type}* | {source} ({pop}) | {url_str} |"
                    )

                st.markdown("\n".join(ref_table_md))

                # Highlight any conflicting reference range nuances
                conflict_items = [t for t in test_items if t.get("conflict_note")]
                if conflict_items:
                    with st.expander("ℹ️ Clinical Reference Range Calibration Notes", expanded=False):
                        for ci in conflict_items:
                            st.caption(f"• **{ci['test_name']}**: {ci['conflict_note']}")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 4: IMPORTANT ABNORMAL FINDINGS & PRIORITY ASSESSMENT
        # ──────────────────────────────────────────────────────────────────────
        critical_items = [
            t for t in test_items
            if any(x in (t.get("status") or t.get("flag") or "").lower() for x in ["critical", "panic"])
        ]
        abnormal_items = [
            t for t in test_items
            if any(x in (t.get("status") or t.get("flag") or "").lower() for x in ["high", "low", "abnormal", "critical", "panic"])
        ]
        priority_data = action_plan.get("priority_assessment", {})
        within_range = priority_data.get("within_reference_range", [])
        follow_up = priority_data.get("follow_up_recommended", [])
        prompt_review = priority_data.get("prompt_medical_review", [])
        findings_text = action_plan.get("important_findings", "")

        with st.container(border=True):
            st.markdown("### 4. ⚠️ Important Abnormal Findings")
            st.caption("Parameters outside standard reference intervals requiring clinical correlation.")

            if not test_items or len(test_items) == 0:
                st.error("⚠️ **Report extraction failed. Medical findings could not be evaluated.**")
            elif not abnormal_items:
                st.success("✅ **No Abnormal Findings:** All extracted test parameters fall within standard physiological reference intervals.")
            else:
                if critical_items:
                    st.error(f"🚨 **POTENTIALLY CRITICAL FINDINGS ({len(critical_items)}):** Immediate physician evaluation is strongly advised.")

                for ab in abnormal_items:
                    t_name = ab.get("test_name")
                    val = ab.get("value")
                    unit = ab.get("unit", "")
                    ref = ab.get("reference_range", "Unavailable")
                    stat = ab.get("status", "Abnormal")
                    thresh = ab.get("clinical_decision_thresholds", [])

                    badge = _render_status_badge(stat)
                    st.markdown(f"• **{t_name}**: `{val} {unit}` (Reference: `{ref} {unit}`) — {badge}")
                    if thresh:
                        for th in thresh:
                            st.caption(f"  ↳ *{th.get('label')}:* {th.get('interpretation')}")

            if findings_text:
                st.markdown("#### 🔍 Important Findings")
                st.markdown(findings_text)

            st.markdown("#### ⚖️ Priority Assessment")
            p_col1, p_col2, p_col3 = st.columns(3)
            with p_col1:
                with st.container(border=True):
                    st.markdown(f"##### 🟢 Within Range ({len(within_range)})")
                    if within_range:
                        for itm in within_range[:5]:
                            st.markdown(f"**✓ {itm.get('test_name', 'Test')}**")
                            st.caption(itm.get("finding", "Within reference limits."))
                    else:
                        st.caption("None in this tier.")
            with p_col2:
                with st.container(border=True):
                    st.markdown(f"##### 🟡 Follow-up Advised ({len(follow_up)})")
                    if follow_up:
                        for itm in follow_up[:5]:
                            st.markdown(f"**⚠️ {itm.get('test_name', 'Test')}**")
                            st.caption(itm.get("finding", ""))
                    else:
                        st.caption("None in this tier.")
            with p_col3:
                with st.container(border=True):
                    st.markdown(f"##### 🔴 Prompt Review ({len(prompt_review)})")
                    if prompt_review:
                        for itm in prompt_review[:5]:
                            st.markdown(f"**🚨 {itm.get('test_name', 'Test')}**")
                            st.caption(itm.get("finding", ""))
                    else:
                        st.caption("None in this tier.")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 5: AI MEDICAL REPORT INTERPRETATION
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 5. 💡 AI Medical Report Interpretation")
            st.caption(
                "Plain-language educational explanations for key parameters: what they measure, what your result means, "
                "and common non-disease influencing factors. Strictly separated from clinical diagnoses."
            )

            if not param_interpretations:
                st.caption("No parameter interpretations generated.")
            else:
                interp_tabs = st.tabs([p["test_name"][:20] for p in param_interpretations[:8]])
                for idx, tab in enumerate(interp_tabs):
                    p_info = param_interpretations[idx]
                    with tab:
                        st.markdown(f"#### {p_info['test_name']}")
                        st.markdown(f"**Measured Value:** `{p_info['extracted_value']}` • **Status:** {_render_status_badge(p_info['status'])}")
                        st.markdown(f"**What This Test Measures:** {p_info['what_it_measures']}")
                        st.markdown(f"**What Your Result Means:** {p_info['what_result_means']}")
                        st.markdown(f"**Why An Abnormal Result Matters:** {p_info['why_abnormal_matters']}")
                        st.markdown(f"**Factors That Can Influence Results:** {p_info['influencing_factors']}")
                        st.caption(f"ℹ️ *{p_info['fact_vs_interpretation_note']}*")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 6: AI DISEASE RISK ASSESSMENT (MAIN FEATURE)
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 6. 🧠 AI Disease Risk Assessment")
            st.caption(
                "Multi-parameter clinical pattern recognition evaluating combinations of abnormal findings rather "
                "than isolated values. Educational decision support only."
            )

            if not test_items or len(test_items) == 0:
                st.warning("⚠️ **Insufficient Information for Reliable Disease Risk Assessment.**")
            elif disease_assessment.get("insufficient_evidence_message"):
                st.warning(f"⚠️ **{disease_assessment['insufficient_evidence_message']}**")
            else:
                st.markdown(disease_assessment.get("assessment_summary", "Assessment generated."))

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 7: POSSIBLE MEDICAL CONDITIONS
        # ──────────────────────────────────────────────────────────────────────
        possible_conditions = disease_assessment.get("possible_conditions", [])
        with st.container(border=True):
            st.markdown("### 7. 🩺 Possible Medical Conditions (Patterns Under Consideration)")
            st.caption(
                "Identified clinical patterns warranting physician review. Never definite diagnoses. "
                "No arbitrary probability percentages are generated."
            )

            if not test_items or len(test_items) == 0:
                st.info("Insufficient Information for Reliable Disease Risk Assessment.")
            elif not possible_conditions:
                if disease_assessment.get("insufficient_evidence_message"):
                    st.info(f"ℹ️ {disease_assessment['insufficient_evidence_message']}")
                else:
                    st.success("🟢 **No Specific Disease Patterns Identified:** All parameters are within normal reference ranges.")
            else:
                for idx, cond in enumerate(possible_conditions, start=1):
                    with st.container(border=True):
                        st.markdown(f"#### #{idx}. {cond.get('condition_name', 'Clinical Pattern')}")
                        st.markdown(f"**Why Considered:** {cond.get('why_considered')}")

                        c_left, c_right = st.columns(2)
                        with c_left:
                            st.markdown("**Supporting Abnormal Findings:**")
                            for sup in cond.get("supporting_abnormal_values", []):
                                st.markdown(f"• 🔴 `{sup}`")
                            if not cond.get("supporting_abnormal_values"):
                                st.caption("None specified.")

                            st.markdown("**Pertinent Normal Findings:**")
                            for norm in cond.get("relevant_normal_findings", []):
                                st.markdown(f"• 🟢 `{norm}`")
                            if not cond.get("relevant_normal_findings"):
                                st.caption("No pertinent normal findings recorded.")

                        with c_right:
                            st.markdown("**Missing Confirmatory Evidence:**")
                            for miss in cond.get("missing_evidence", []):
                                st.markdown(f"• ⚪ {miss}")

                            st.markdown("**Additional Clinical Info Required:**")
                            for add_inf in cond.get("additional_clinical_info_required", []):
                                st.markdown(f"• ❓ {add_inf}")

                        st.markdown(f"**Recommended Medical Follow-up:** {cond.get('recommended_medical_follow_up')}")
                        st.caption(f"📚 **Clinical Reference Citation:** *{cond.get('clinical_reference', 'Standard Clinical Guidelines')}*")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 8: SUPPORTING EVIDENCE
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 8. 🔍 Supporting Evidence Matrix")
            st.caption("Transparent correlation between extracted laboratory facts and evaluated considerations.")
            st.markdown(disease_assessment.get("supporting_evidence_summary", "Evidence compiled from report parameters."))

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 9: MISSING INFORMATION
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 9. ❓ Missing Information & Recommended Tests")
            st.caption("Diagnostic tests, imaging, or clinical history required before a physician can confirm a diagnosis.")

            missing_info_list = disease_assessment.get("missing_information", [])
            if missing_info_list:
                for m_item in missing_info_list:
                    st.markdown(f"• **{m_item}**")
            else:
                st.caption("Standard repeat clinical follow-up panels advised.")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 10: RECOMMENDED NEXT STEPS
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 10. 📋 Recommended Next Steps (Personal Health Action Plan)")
            st.caption("Actionable, non-prescriptive steps to discuss with your healthcare team.")

            steps_list = disease_assessment.get("recommended_next_steps", action_plan.get("recommended_next_steps", []))
            for idx, s in enumerate(steps_list, 1):
                st.markdown(f"**{idx}.** {s}")

            st.warning(
                "🛡️ **Medication Safety Rule:** MEDICARE never prescribes medication, calculates dosages, or advises "
                "altering current prescriptions. All medication changes must be directly supervised by a licensed physician."
            )

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 11: QUESTIONS TO ASK A DOCTOR
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 11. 🩺 Questions to Ask Your Doctor")
            st.caption("Personalized questions to bring to your consultation regarding these report findings.")

            doc_q_list = disease_assessment.get("doctor_questions", action_plan.get("doctor_questions", []))
            for q in doc_q_list:
                st.markdown(f"💬 *\"{q}\"*")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 12: WARNING SIGNS
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 12. 🚨 Warning Signs & Urgent Guidance")
            st.caption("Critical symptoms and emergency warning indicators requiring prompt medical evaluation.")

            warn_list = disease_assessment.get("warning_signs", [
                "Severe chest pressure, shortness of breath, sudden facial drooping or weakness warrants calling 911 or emergency services immediately."
            ])
            for w in warn_list:
                st.markdown(f"• 🚨 **{w}**")

        # ──────────────────────────────────────────────────────────────────────
        # SECTION 13: MEDICAL DISCLAIMER
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 13. 🛡️ Medical Disclaimer & Clinical Safety Scope")
            st.caption("Legal and medical boundaries of the MEDICARE decision-support system.")
            st.info(
                disease_assessment.get(
                    "medical_disclaimer",
                    (
                        "MEDICARE is an educational health technology tool and NOT a diagnostic replacement for a licensed physician. "
                        "A single laboratory test or document does not constitute a clinical diagnosis. Laboratory reference intervals and "
                        "disease risk patterns require in-person clinical correlation by a qualified healthcare professional. "
                        "Never start, stop, or adjust prescription medications based solely on automated report interpretations."
                    ),
                )
            )

        # ── Interactive Checklist (Preserved from Phase 5) ────────────────────
        checklist_items = active_report.get("checklist_state", [])
        with st.container(border=True):
            st.markdown("### ✅ Interactive Follow-up Checklist")
            st.caption("Track your progress. Checked items are automatically saved and restored whenever you reopen this report.")

            updated_checklist = []
            checklist_changed = False

            for itm in checklist_items:
                c_id = itm.get("id", 0)
                c_text = itm.get("text", "")
                c_done = bool(itm.get("completed", False))

                chk_key = f"chk_report_{report_id}_{c_id}"
                new_val = st.checkbox(c_text, value=c_done, key=chk_key)

                if new_val != c_done:
                    checklist_changed = True

                updated_checklist.append({
                    "id": c_id,
                    "text": c_text,
                    "completed": bool(new_val),
                })

            if checklist_changed:
                active_report["checklist_state"] = updated_checklist
                if report_id:
                    update_saved_report_checklist(report_id, user_id, updated_checklist)
                st.toast("Checklist progress saved!", icon="💾")

    # ── Section 14: Saved Reports & History ───────────────────────────────────
    st.markdown("---")
    st.markdown("### 📁 Saved Reports & History")
    st.caption("All reports analyzed under your account. Reopen any report to view all 13 sections without re-uploading.")

    saved_reports = get_saved_medical_reports(user_id)

    if not saved_reports:
        render_empty_state(
            title="No Saved Medical Reports",
            description="You have not saved any medical documents yet. Upload a PDF report above to generate your report analysis and disease risk assessment.",
            icon="📄",
        )
    else:
        st.caption(f"Showing **{len(saved_reports)}** saved document(s) for your account.")

        for rep in saved_reports:
            rep_id = rep["id"]
            title_disp = rep.get("report_title", "Medical Report")
            fname_disp = rep.get("file_name", "document.pdf")
            rdate_disp = rep.get("report_date") or "Not stated"
            created_disp = _format_timestamp(rep.get("created_at"))

            raw_d = rep.get("extracted_data", [])
            num_tests = len(raw_d.get("tests", []) if isinstance(raw_d, dict) else raw_d)

            ch_list = rep.get("checklist_state", [])
            done_count = sum(1 for c in ch_list if c.get("completed"))
            total_tasks = len(ch_list)
            task_str = f"{done_count}/{total_tasks} tasks complete" if total_tasks else "Checklist ready"

            with st.container(border=True):
                r_col1, r_col2, r_col3 = st.columns([3.2, 1.2, 1.1])

                with r_col1:
                    st.markdown(f"#### 📄 {title_disp}")
                    st.caption(f"**File:** {fname_disp} • **Date:** {rdate_disp} • **Saved:** {created_disp} • **Tests:** {num_tests} • ✓ {task_str}")

                with r_col2:
                    st.markdown("<div style='height: 0.35rem;'></div>", unsafe_allow_html=True)
                    if st.button("📖 Reopen Report", key=f"btn_reopen_rep_{rep_id}", use_container_width=True):
                        fresh_rep = get_saved_medical_report_by_id(rep_id, user_id)
                        if fresh_rep:
                            st.session_state["doc_active_report"] = fresh_rep
                            st.toast(f"Reopened {title_disp}", icon="📖")
                            st.rerun()

                with r_col3:
                    st.markdown("<div style='height: 0.35rem;'></div>", unsafe_allow_html=True)
                    if st.button("🗑️ Delete", key=f"btn_del_rep_{rep_id}", use_container_width=True):
                        success = delete_saved_medical_report(rep_id, user_id)
                        if success:
                            if active_report and active_report.get("id") == rep_id:
                                st.session_state["doc_active_report"] = None
                            st.toast("Report removed from history.", icon="🗑️")
                            st.rerun()
