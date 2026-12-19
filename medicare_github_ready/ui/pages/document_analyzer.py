"""
MEDICARE — Medical Document Analyzer Page
Smart OCR, Scanned PDF, Reference Range Evaluation & AI-Based Disease Risk Assessment.

Displays a focused, minimal analysis view after uploading a report:
1. Extracted Results Table (with Reference Range & Status)
2. Important Abnormal Findings
3. AI Disease Risk Assessment & Possible Medical Conditions
"""

from datetime import datetime
from typing import Optional
import streamlit as st

from database.db_manager import (
    save_medical_report,
    get_saved_medical_reports,
    get_saved_medical_report_by_id,
    delete_saved_medical_report,
)
from services.report_analysis_service import (
    extract_text_and_visual_data,
    extract_structured_lab_data,
    perform_disease_risk_assessment,
)
from services.disease_risk_service import (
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
    Renders the Medical Document Analyzer workspace with a minimal, focused output view.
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

    # ── Patient Context Extraction (Demographics) ─────────────────────────────
    profile_age = _calculate_age(current_user.get("date_of_birth") if current_user else None)
    profile_gender = current_user.get("gender") if current_user else None
    profile_conditions = current_user.get("medical_conditions") if current_user else None
    profile_allergies = current_user.get("allergies") if current_user else None

    # ── Upload Medical Report & Patient Context ───────────────────────────────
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

        # ── Patient Context Accordion ─────────────────────────────────────────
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
            with st.spinner("Analyzing medical report and assessing disease risk..."):
                # Strict single-report session isolation: clear any previous report state
                st.session_state["doc_active_report"] = None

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

                    if structured_data.get("patient_age") and not ctx_age:
                        patient_context["age"] = structured_data["patient_age"]
                    if structured_data.get("patient_sex") and ctx_sex == "Not specified":
                        patient_context["gender"] = structured_data["patient_sex"]

                    test_items = structured_data.get("tests", [])

                    # Step 3: AI Disease Risk Assessment
                    disease_assessment = perform_disease_risk_assessment(
                        extracted_data=structured_data,
                        raw_report_text=raw_text,
                        patient_context=patient_context,
                    )

                    report_title = structured_data.get("report_title") or f"Medical Report ({uploaded_pdf.name})"
                    report_date = structured_data.get("report_date")

                    # Step 4: Database Persistence (backward-compatible schema)
                    saved_metadata = {
                        "doc_type": doc_type,
                        "extraction_method": extraction_method,
                        "page_count": extraction.get("page_count", 1),
                        "graphical_findings": graphical_findings,
                        "tests": test_items,
                    }

                    new_report_id = save_medical_report(
                        user_id=user_id,
                        report_title=report_title,
                        file_name=uploaded_pdf.name,
                        report_date=report_date,
                        extracted_text=raw_text,
                        extracted_data=saved_metadata,
                        action_plan={},
                        checklist_state=[],
                        disease_assessment=disease_assessment,
                        patient_context=patient_context,
                    )

                    # Step 5: Update Session State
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
                        "disease_assessment": disease_assessment,
                        "patient_context": patient_context,
                    }

                    st.toast("✅ Medical Report analyzed & saved successfully!", icon="🩺")
                    st.rerun()

    # ── Display Active Report (Minimal Core Results View) ─────────────────────
    if active_report:
        st.markdown("---")

        file_name = active_report.get("file_name", "document.pdf")
        report_title = active_report.get("report_title", "Medical Report")
        report_date_str = active_report.get("report_date") or "Not stated in report"

        # Handle backward compatibility for legacy saved reports
        raw_extracted_data = active_report.get("extracted_data", [])
        if isinstance(raw_extracted_data, dict):
            test_items = raw_extracted_data.get("tests", [])
            doc_type = active_report.get("doc_type") or raw_extracted_data.get("doc_type", "Medical Report")
            extraction_method = active_report.get("extraction_method") or raw_extracted_data.get("extraction_method", "PDF Text Extraction")
            graphical_findings = active_report.get("graphical_findings") or raw_extracted_data.get("graphical_findings")
        else:
            test_items = raw_extracted_data
            doc_type = active_report.get("doc_type", "Medical Document")
            extraction_method = active_report.get("extraction_method", "Hybrid Medical Extraction")
            graphical_findings = active_report.get("graphical_findings")

        page_previews = active_report.get("page_previews", [])
        disease_assessment = active_report.get("disease_assessment")
        patient_ctx = active_report.get("patient_context", {})

        if not disease_assessment or not isinstance(disease_assessment, dict):
            disease_assessment = perform_deterministic_disease_risk_assessment(test_items, patient_ctx)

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

        if page_previews:
            with st.expander("👁️ View Original Uploaded PDF Pages", expanded=False):
                if len(page_previews) == 1:
                    st.image(page_previews[0]["data_url"], caption="Page 1 of Uploaded Document", use_container_width=True)
                else:
                    page_tabs = st.tabs([f"📄 Page {p['page']}" for p in page_previews])
                    for idx, tab in enumerate(page_tabs):
                        with tab:
                            st.image(page_previews[idx]["data_url"], caption=f"Page {page_previews[idx]['page']}", use_container_width=True)

        if graphical_findings:
            with st.expander("🗺️ Graphical & Diagnostic Findings", expanded=False):
                st.info(f"Specialty: `{graphical_findings.get('specialty')}` • Scale: {graphical_findings.get('scale_readability')}")
                for el in graphical_findings.get("detected_elements", []):
                    st.markdown(f"• `{el}`")
                if graphical_findings.get("clinical_safety_notice"):
                    st.caption(f"🛡️ {graphical_findings['clinical_safety_notice']}")

        # ──────────────────────────────────────────────────────────────────────
        # 1. EXTRACTED RESULTS TABLE
        # ──────────────────────────────────────────────────────────────────────
        with st.container(border=True):
            st.markdown("### 📊 Extracted Results Table")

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
                    "| Parameter / Test | Measured Value | Reference Range | Status | Category |",
                    "| :--- | :--- | :--- | :--- | :--- |",
                ]
                for t in test_items:
                    t_name = str(t.get("test_name", "Test")).replace("|", "/")
                    val = str(t.get("value", "-")).replace("|", "/")
                    unit = str(t.get("unit") or "").replace("|", "/").strip()
                    val_disp = f"{val} {unit}".strip() if unit and unit.lower() != "not specified" else val
                    ref_raw = str(t.get("reference_range") or "Unavailable").replace("|", "/").strip()
                    ref_disp = f"{ref_raw} {unit}".strip() if unit and unit.lower() != "not specified" and ref_raw != "Unavailable" and ref_raw != "Reference Range Unavailable" else ref_raw
                    status_badge = _render_status_badge(t.get("status") or t.get("flag", ""))
                    cat = str(t.get("category") or "General").replace("|", "/")
                    table_md.append(f"| **{t_name}** | `{val_disp}` | {ref_disp} | {status_badge} | {cat} |")

                st.markdown("\n".join(table_md))

        # ──────────────────────────────────────────────────────────────────────
        # 2. IMPORTANT ABNORMAL FINDINGS
        # ──────────────────────────────────────────────────────────────────────
        critical_items = [
            t for t in test_items
            if any(x in (t.get("status") or t.get("flag") or "").lower() for x in ["critical", "panic"])
        ]
        abnormal_items = [
            t for t in test_items
            if any(x in (t.get("status") or t.get("flag") or "").lower() for x in ["high", "low", "abnormal", "critical", "panic"])
        ]

        with st.container(border=True):
            st.markdown("### ⚠️ Important Abnormal Findings")

            if not test_items or len(test_items) == 0:
                st.error("⚠️ **Report extraction failed. Medical findings could not be evaluated.**")
            elif not abnormal_items:
                st.success("✅ **No Abnormal Findings:** All extracted test parameters fall within standard reference intervals.")
            else:
                if critical_items:
                    st.error(f"🚨 **POTENTIALLY CRITICAL FINDINGS ({len(critical_items)}):** Immediate physician evaluation is strongly advised.")

                for ab in abnormal_items:
                    t_name = ab.get("test_name")
                    val = ab.get("value")
                    unit_raw = str(ab.get("unit") or "").strip()
                    unit_clean = "" if unit_raw.lower() in ("", "none", "not specified") else unit_raw
                    val_disp = f"{val} {unit_clean}".strip()
                    ref_raw = str(ab.get("reference_range") or "Unavailable").strip()
                    ref_disp = (
                        f"{ref_raw} {unit_clean}".strip()
                        if unit_clean and ref_raw not in ("Unavailable", "Reference Range Unavailable")
                        else ref_raw
                    )
                    stat = ab.get("status") or ab.get("flag") or "Abnormal"
                    badge = _render_status_badge(stat)
                    st.markdown(f"• **{t_name}**: `{val_disp}` (Reference: `{ref_disp}`) — {badge}")

        # ──────────────────────────────────────────────────────────────────────
        # 3. AI DISEASE RISK ASSESSMENT & POSSIBLE MEDICAL CONDITIONS
        # ──────────────────────────────────────────────────────────────────────
        possible_conditions = disease_assessment.get("possible_conditions", [])

        with st.container(border=True):
            st.markdown("### 🧠 AI Disease Risk Assessment")

            if not test_items or len(test_items) == 0:
                st.warning("⚠️ **Insufficient Information for Reliable Disease Risk Assessment.**")
            elif disease_assessment.get("insufficient_evidence_message"):
                st.warning(f"⚠️ **{disease_assessment['insufficient_evidence_message']}**")
            else:
                st.markdown(disease_assessment.get("assessment_summary", "Assessment generated."))

                if possible_conditions:
                    st.markdown("#### 🩺 Possible Medical Conditions")
                    for idx, cond in enumerate(possible_conditions, start=1):
                        with st.container(border=True):
                            st.markdown(f"**#{idx}. {cond.get('condition_name', 'Clinical Pattern')}**")
                            if cond.get("why_considered"):
                                st.markdown(f"**Why Considered:** {cond.get('why_considered')}")

                            c_left, c_right = st.columns(2)
                            with c_left:
                                st.markdown("**Supporting Abnormal Findings:**")
                                sup_list = cond.get("supporting_abnormal_values", [])
                                if sup_list:
                                    for sup in sup_list:
                                        st.markdown(f"• 🔴 `{sup}`")
                                else:
                                    st.caption("None specified.")

                            with c_right:
                                st.markdown("**Pertinent Normal Findings:**")
                                norm_list = cond.get("relevant_normal_findings", [])
                                if norm_list:
                                    for norm in norm_list:
                                        st.markdown(f"• 🟢 `{norm}`")
                                else:
                                    st.caption("None recorded.")

                            if cond.get("recommended_medical_follow_up"):
                                st.markdown(f"**Recommended Follow-up:** {cond.get('recommended_medical_follow_up')}")
                            if cond.get("clinical_reference"):
                                st.caption(f"📚 *{cond.get('clinical_reference')}*")
                else:
                    st.success("🟢 **No Specific Disease Patterns Identified:** All parameters are within normal reference ranges.")

    # ── Saved Reports & History ───────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 📁 Saved Reports & History")
    st.caption("All reports analyzed under your account. Reopen any report without re-uploading.")

    saved_reports = get_saved_medical_reports(user_id)

    if not saved_reports:
        render_empty_state(
            title="No Saved Medical Reports",
            description="You have not saved any medical documents yet. Upload a PDF report above to view its results and disease risk assessment.",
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

            with st.container(border=True):
                r_col1, r_col2, r_col3 = st.columns([3.2, 1.2, 1.1])

                with r_col1:
                    st.markdown(f"#### 📄 {title_disp}")
                    st.caption(f"**File:** {fname_disp} • **Date:** {rdate_disp} • **Saved:** {created_disp} • **Tests:** {num_tests}")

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
