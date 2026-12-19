"""
MEDICARE — Symptom Assessment Page (Phase 4)
Premium AI Medical Consultation Workspace.
Features:
- Natural adaptive doctor-style multi-turn conversation
- Two-column layout: AI chat + live symptom summary
- Consultation progress stages based on actual state
- Emergency safety detection with prominent banner
- "Generate Assessment Summary" report
- Save completed assessment to Health Records
- New assessment flow that preserves saved history
- Session and DB-backed conversation persistence per user
"""

import uuid
import html
import streamlit as st

from database.db_manager import (
    save_health_record,
    save_chat_message,
    get_chat_history,
    get_connection,
)
from services.groq_service import is_api_key_configured, chat_completion
from services.emergency_detector import check_emergency_symptoms
from services.symptom_service import (
    get_welcome_message,
    get_next_consultation_response,
    extract_symptom_summary,
    generate_assessment_report,
    determine_consultation_stage,
    process_consultation_turn,
    check_final_advice_requested,
)
from ui.components.header import render_top_header


# ─── Session State Keys ──────────────────────────────────────────────────────
_CONV_KEY             = "sx4_conversation"       # list[{role, content}]
_SID_KEY              = "sx4_session_id"
_SUMMARY_KEY          = "sx4_summary"            # cached extracted summary dict
_STAGE_KEY            = "sx4_stage"              # int 1-5
_ASSESSMENT_KEY       = "sx4_assessment"         # generated report text or None
_ASSESSMENT_ERROR_KEY = "sx4_assessment_error"   # error message if report generation failed
_QUESTIONS_ASKED_KEY  = "sx4_questions_asked"    # list[str] questions asked in this consultation
_FINALIZED_KEY        = "sx4_finalized"          # bool — whether consultation intake is finalized
_PENDING_PROMPT_KEY   = "sx4_pending_prompt"     # starter prompt queued
_LOADING_KEY          = "sx4_loading"            # bool
_INPUT_VER_KEY        = "sx4_input_ver"         # int — incremented to clear the text_area safely
_SAVED_KEY            = "sx4_saved"              # bool — whether report saved to DB


STAGE_LABELS = [
    "Main Complaint",
    "Symptoms & Duration",
    "Follow-up Questions",
    "Summarising",
    "Assessment Ready",
]

STARTER_PROMPTS = [
    "I have a headache and fever.",
    "I have been coughing for three days.",
    "I have stomach pain.",
    "Help me understand my symptoms.",
]


# ─── Helper: render HTML safely ───────────────────────────────────────────────
def _safe(text: str) -> str:
    """Escape HTML for safe use inside HTML blocks."""
    return html.escape(str(text))


# ─── Session initialisation ───────────────────────────────────────────────────
def _init_session(user_id: int | None) -> None:
    """Initialise session state for the consultation workspace."""
    if _SID_KEY not in st.session_state:
        st.session_state[_SID_KEY] = f"sx4_{uuid.uuid4().hex[:12]}"
    if _CONV_KEY not in st.session_state:
        st.session_state[_CONV_KEY] = []
    if _SUMMARY_KEY not in st.session_state:
        st.session_state[_SUMMARY_KEY] = {}
    if _STAGE_KEY not in st.session_state:
        st.session_state[_STAGE_KEY] = 1
    if _ASSESSMENT_KEY not in st.session_state:
        st.session_state[_ASSESSMENT_KEY] = None
    if _ASSESSMENT_ERROR_KEY not in st.session_state:
        st.session_state[_ASSESSMENT_ERROR_KEY] = None
    if _QUESTIONS_ASKED_KEY not in st.session_state:
        st.session_state[_QUESTIONS_ASKED_KEY] = []
    if _FINALIZED_KEY not in st.session_state:
        st.session_state[_FINALIZED_KEY] = False
    if _PENDING_PROMPT_KEY not in st.session_state:
        st.session_state[_PENDING_PROMPT_KEY] = None
    if _LOADING_KEY not in st.session_state:
        st.session_state[_LOADING_KEY] = False
    if _INPUT_VER_KEY not in st.session_state:
        st.session_state[_INPUT_VER_KEY] = 0
    if _SAVED_KEY not in st.session_state:
        st.session_state[_SAVED_KEY] = False


def _get_conversation() -> list[dict]:
    return st.session_state.get(_CONV_KEY, [])


def _has_started() -> bool:
    return len(_get_conversation()) > 0


# ─── Consultation header ──────────────────────────────────────────────────────
def _render_consult_header(stage: int) -> None:
    """Top header with title, AI indicator, session status, question counter, and progress bar."""
    api_configured = is_api_key_configured()
    if api_configured:
        badge_class = "badge-ai-connected"
        badge_dot   = "&#9679;"
        badge_text  = "AI Assistant Active"
    else:
        badge_class = "badge-ai-disconnected"
        badge_dot   = "&#9651;"
        badge_text  = "API Key Missing"

    session_id_short = st.session_state.get(_SID_KEY, "")[-8:].upper()
    conversation_started = _has_started()

    q_count = len(st.session_state.get(_QUESTIONS_ASKED_KEY, []))
    is_final = st.session_state.get(_FINALIZED_KEY, False) or bool(st.session_state.get(_ASSESSMENT_KEY))

    if is_final:
        q_badge = '<span class="consult-badge badge-ai-connected">&#10003; Assessment Ready</span>'
    elif conversation_started:
        q_badge = f'<span class="consult-badge badge-session-active">Question {q_count}/8</span>'
    else:
        q_badge = '<span class="consult-badge" style="background:rgba(148,163,184,0.1);border:1px solid rgba(148,163,184,0.2);color:var(--text-muted);">Max 8 Questions</span>'

    if conversation_started:
        session_badge = (
            f'<span class="consult-badge badge-session-active">&#9679; Session {session_id_short}</span>'
        )
    else:
        session_badge = (
            f'<span class="consult-badge" style="background:rgba(148,163,184,0.1);'
            f'border:1px solid rgba(148,163,184,0.2);color:var(--text-muted);">No Active Session</span>'
        )

    st.markdown(
        f"""
        <div class="consult-header">
            <div class="consult-header-left">
                <p class="consult-title">AI Health Consultation</p>
                <p class="consult-subtitle">Let's understand your symptoms and explore appropriate next steps.</p>
            </div>
            <div class="consult-header-right">
                <span class="consult-badge {badge_class}">{badge_dot} {badge_text}</span>
                {q_badge}
                {session_badge}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Progress indicator — based on actual stage
    stages_html = ""
    for i, label in enumerate(STAGE_LABELS, start=1):
        if i < stage:
            css = "stage-done"
            prefix = "&#10003; "
        elif i == stage:
            css = "stage-active"
            prefix = ""
        else:
            css = ""
            prefix = ""
        stages_html += (
            f'<div class="progress-stage {css}">{prefix}{_safe(label)}</div>'
        )

    st.markdown(
        f"""
        <div class="consult-progress-wrap">
            <div class="progress-label">Consultation Progress</div>
            <div class="progress-stages">{stages_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ─── Chat conversation renderer ───────────────────────────────────────────────
def _render_chat_bubble(role: str, content: str, user_initial: str = "U") -> None:
    """Render a single message bubble."""
    escaped = html.escape(content).replace("\n", "<br>")
    if role == "assistant":
        avatar_html = f'<div class="chat-avatar avatar-ai">AI</div>'
        bubble_html = f'<div class="chat-bubble bubble-ai">{escaped}</div>'
        wrap_class  = ""
    else:
        avatar_html = f'<div class="chat-avatar avatar-user">{_safe(user_initial)}</div>'
        bubble_html = f'<div class="chat-bubble bubble-user">{escaped}</div>'
        wrap_class  = "user-wrap"

    st.markdown(
        f'<div class="chat-bubble-wrap {wrap_class}">{avatar_html}{bubble_html}</div>',
        unsafe_allow_html=True,
    )


def _render_conversation(user_initial: str) -> None:
    """Render the full conversation history as chat bubbles."""
    conv = _get_conversation()
    if not conv:
        return

    st.markdown('<div class="chat-workspace">', unsafe_allow_html=True)
    for msg in conv:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("user", "assistant"):
            _render_chat_bubble(role, content, user_initial)
    st.markdown("</div>", unsafe_allow_html=True)


# ─── Emergency banner ─────────────────────────────────────────────────────────
def _maybe_render_emergency_banner(text: str) -> bool:
    """Check text for emergency symptoms. Render banner if detected. Returns is_emergency bool."""
    result = check_emergency_symptoms(text)
    if result.is_emergency:
        body_escaped = html.escape(result.guidance).replace("\n", "<br>")
        st.markdown(
            f"""
            <div class="emergency-banner">
                <div class="emergency-banner-title">🚨 Emergency Warning</div>
                <div class="emergency-banner-body">{body_escaped}</div>
                <div class="emergency-number">Emergency: {_safe(result.emergency_number)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return True
    return False


# ─── Live Symptom Summary panel ───────────────────────────────────────────────
def _render_summary_panel(summary: dict, user_initial: str) -> None:
    """Render the right-side live symptom summary."""
    st.markdown('<div class="summary-panel">', unsafe_allow_html=True)
    st.markdown(
        '<div class="summary-panel-title">Live Symptom Summary</div>',
        unsafe_allow_html=True,
    )

    has_data = summary.get("main_complaint") or summary.get("reported_symptoms")

    if not has_data:
        st.markdown(
            """
            <div class="summary-empty-state">
                <span class="summary-empty-icon">📋</span>
                Your symptom summary will appear here as you describe your concern.<br>
                Only information you provide will be shown.
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)
        return

    def _field(label: str, value, is_list: bool = False) -> None:
        if not value:
            return
        st.markdown(f'<div class="summary-field">', unsafe_allow_html=True)
        st.markdown(f'<div class="summary-field-label">{_safe(label)}</div>', unsafe_allow_html=True)
        if is_list and isinstance(value, list):
            tags = "".join(f'<span class="summary-tag">{_safe(v)}</span>' for v in value if v)
            st.markdown(f'<div class="summary-field-value">{tags}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="summary-field-value">{_safe(str(value))}</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    _field("Main Complaint",      summary.get("main_complaint"))
    _field("Reported Symptoms",   summary.get("reported_symptoms"),     is_list=True)
    _field("Duration",            summary.get("duration"))
    _field("Severity",            summary.get("severity"))
    _field("Associated Symptoms", summary.get("associated_symptoms"),   is_list=True)
    _field("Relevant Context",    summary.get("relevant_context"))

    needed = summary.get("information_still_needed")
    if needed:
        _field("Still Need to Know", needed, is_list=True)

    if summary.get("current_next_steps"):
        _field("Suggested Next Steps", summary.get("current_next_steps"))

    st.markdown(
        '<div style="font-size:0.68rem;color:var(--text-muted);margin-top:0.5rem;'
        'border-top:1px solid rgba(148,163,184,0.12);padding-top:0.5rem;">'
        'Only confirmed information is shown. Interpretations are not included as facts.</div>',
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)


# ─── Starter prompts ──────────────────────────────────────────────────────────
def _render_starter_prompts() -> None:
    """Render clickable starter prompt pills."""
    st.markdown(
        '<div style="font-size:0.78rem;color:var(--text-muted);margin-bottom:0.35rem;">'
        'Not sure where to start? Try one of these:</div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(len(STARTER_PROMPTS))
    for i, prompt in enumerate(STARTER_PROMPTS):
        with cols[i]:
            if st.button(prompt, key=f"starter_{i}", use_container_width=True):
                st.session_state[_PENDING_PROMPT_KEY] = prompt


# ─── Input composer ───────────────────────────────────────────────────────────
def _render_input_area() -> tuple[str | None, bool]:
    """
    Render the message input area and Send button.
    Returns (message_to_send: str | None, send_triggered: bool).

    Uses a version-counter key strategy so we can clear the text_area between
    runs without triggering StreamlitWidgetAlreadyInstantiatedError.
    """
    # The key changes every time _INPUT_VER_KEY is incremented, giving us a
    # fresh widget (and therefore an empty value) on the next rerun.
    ver = st.session_state.get(_INPUT_VER_KEY, 0)
    dynamic_key = f"sx4_input_{ver}"

    user_input = st.text_area(
        label="Your message",
        placeholder="Describe your symptoms or answer the question...",
        key=dynamic_key,
        height=90,
        label_visibility="collapsed",
        disabled=st.session_state.get(_LOADING_KEY, False),
    )

    col_send, col_new = st.columns([2, 1])
    with col_send:
        send_btn = st.button(
            "Send",
            key="sx4_send_btn",
            use_container_width=True,
            disabled=st.session_state.get(_LOADING_KEY, False),
            type="primary",
        )
    with col_new:
        new_btn = st.button(
            "New Assessment",
            key="sx4_new_btn",
            use_container_width=True,
            disabled=st.session_state.get(_LOADING_KEY, False),
        )

    return user_input.strip(), send_btn, new_btn


# ─── Database helpers ─────────────────────────────────────────────────────────
def _persist_message(user_id: int | None, session_id: str, role: str, content: str) -> None:
    if user_id:
        try:
            save_chat_message(user_id, session_id, role, content)
        except Exception:
            pass   # Non-fatal — don't crash the UI on a DB write error


def _save_assessment_to_records(
    user_id: int | None,
    report: str,
    conversation: list[dict],
) -> bool:
    """Save the finished assessment to health_records. Returns True on success."""
    if not user_id:
        return False
    try:
        # Create a title from the first user message
        first_user_msg = next(
            (m["content"] for m in conversation if m.get("role") == "user"), "Symptom consultation"
        )
        title = f"AI Consultation: {first_user_msg[:60]}"
        content_text = "\n\n".join(
            f"{m['role'].upper()}: {m['content'].strip()}"
            for m in conversation
            if m.get("role") in ("user", "assistant") and str(m.get("content", "")).strip()
        )
        save_health_record(
            user_id=user_id,
            record_type="symptom_check",
            title=title,
            content=content_text,
            ai_response=report,
        )
        return True
    except Exception:
        return False


# ─── Core AI turn ─────────────────────────────────────────────────────────────
# ─── Core AI turn ─────────────────────────────────────────────────────────────
def _run_ai_turn(
    user_message: str,
    user_id: int | None,
    current_user: dict | None,
    session_id: str,
) -> None:
    """
    Append user message, process consultation turn with max 8 unique questions
    and automatic final assessment generation. Updates session state and persists to DB.
    """
    conv = st.session_state[_CONV_KEY]

    # Append user message
    conv.append({"role": "user", "content": user_message})
    _persist_message(user_id, session_id, "user", user_message)

    # Prepare user context from profile
    user_context = current_user if current_user else None

    # If consultation is already finalized, answer user's question directly without follow-up questions
    if st.session_state.get(_FINALIZED_KEY) or st.session_state.get(_ASSESSMENT_KEY):
        clarification_messages = [
            {
                "role": "system",
                "content": (
                    "You are MEDICARE's AI Health Assistant. The patient has already received their Final Health Assessment. "
                    "Provide a helpful, empathetic, concise answer to their follow-up question. "
                    "Do NOT ask any intake or diagnostic follow-up questions. Always advise consulting their doctor."
                ),
            }
        ] + [m for m in conv if m.get("role") != "system"]
        try:
            ai_reply = chat_completion(clarification_messages)
        except Exception as exc:
            ai_reply = (
                f"I encountered a temporary connection issue: {str(exc)[:100]}. "
                "Please consult a qualified healthcare professional directly."
            )
        conv.append({"role": "assistant", "content": ai_reply})
        _persist_message(user_id, session_id, "assistant", ai_reply)
        return

    # Consultation in progress: evaluate turn
    questions_asked = st.session_state.get(_QUESTIONS_ASKED_KEY, [])

    try:
        turn = process_consultation_turn(
            conversation_history=conv,
            questions_asked=questions_asked,
            user_context=user_context,
            max_questions=8,
            min_questions_for_auto=3,
        )
    except Exception as exc:
        err_str = str(exc)
        if "GROQ_API_KEY" in err_str or "api_key" in err_str.lower():
            ai_response = (
                "I'm unable to respond at the moment because the AI service is not configured. "
                "Please set GROQ_API_KEY in the environment configuration."
            )
        elif "rate" in err_str.lower() or "429" in err_str:
            ai_response = "The AI service is temporarily rate-limited. Please wait a moment and try again."
        else:
            ai_response = f"I encountered a connection error: {err_str[:120]}. Please try again."
        conv.append({"role": "assistant", "content": ai_response})
        _persist_message(user_id, session_id, "assistant", ai_response)
        return

    turn_type = turn.get("type", "question")

    if turn_type == "emergency":
        ai_response = turn["content"]
        conv.append({"role": "assistant", "content": ai_response})
        _persist_message(user_id, session_id, "assistant", ai_response)
        st.session_state[_STAGE_KEY] = 5
        st.session_state[_FINALIZED_KEY] = True

        # Generate immediate emergency assessment
        try:
            report = generate_assessment_report(conv, user_context=user_context)
            if "could not be generated" in report.lower() or "error occurred" in report.lower():
                st.session_state[_ASSESSMENT_ERROR_KEY] = report
                st.session_state[_ASSESSMENT_KEY] = None
            else:
                st.session_state[_ASSESSMENT_KEY] = report
                st.session_state[_ASSESSMENT_ERROR_KEY] = None
        except Exception as exc:
            st.session_state[_ASSESSMENT_ERROR_KEY] = str(exc)
            st.session_state[_ASSESSMENT_KEY] = None

    elif turn_type == "assessment":
        st.session_state[_FINALIZED_KEY] = True
        st.session_state[_STAGE_KEY] = 5

        reason = turn.get("reason", "")
        if reason == "max_questions_reached":
            transitional = (
                "Thank you for answering my questions. We have reached the maximum of 8 follow-up questions "
                "for this consultation. I have automatically generated your **Final Health Assessment & Advice** below."
            )
        elif reason == "user_requested":
            transitional = (
                "Understood. As requested, I have concluded our consultation and generated your "
                "**Final Health Assessment & Advice** below."
            )
        else:
            transitional = (
                "Thank you. I have gathered sufficient clinical information to evaluate your concern. "
                "I have automatically generated your **Final Health Assessment & Advice** below."
            )

        conv.append({"role": "assistant", "content": transitional})
        _persist_message(user_id, session_id, "assistant", transitional)

        # Automatically generate assessment report
        try:
            report = generate_assessment_report(conv, user_context=user_context)
            if "could not be generated" in report.lower() or "error occurred" in report.lower():
                st.session_state[_ASSESSMENT_ERROR_KEY] = report
                st.session_state[_ASSESSMENT_KEY] = None
            else:
                st.session_state[_ASSESSMENT_KEY] = report
                st.session_state[_ASSESSMENT_ERROR_KEY] = None
        except Exception as exc:
            st.session_state[_ASSESSMENT_ERROR_KEY] = str(exc)
            st.session_state[_ASSESSMENT_KEY] = None

    else:
        # Ask one unique, relevant follow-up question
        ai_response = turn["content"]
        st.session_state[_QUESTIONS_ASKED_KEY].append(ai_response)
        conv.append({"role": "assistant", "content": ai_response})
        _persist_message(user_id, session_id, "assistant", ai_response)

        # Update stage based on conversation length
        st.session_state[_STAGE_KEY] = determine_consultation_stage(conv)

    # Clear the summary cache to force re-extraction on next render
    st.session_state[_SUMMARY_KEY] = {}


def _refresh_summary_if_needed() -> None:
    """Extract structured summary from conversation if not already cached or conversation changed."""
    conv = _get_conversation()
    existing_summary = st.session_state.get(_SUMMARY_KEY, {})
    n_user_turns = sum(1 for m in conv if m.get("role") == "user")
    if n_user_turns >= 1 and not existing_summary.get("main_complaint"):
        try:
            summary = extract_symptom_summary(conv)
            st.session_state[_SUMMARY_KEY] = summary
        except Exception:
            pass


# ─── Assessment report section ────────────────────────────────────────────────
def _render_assessment_section(user_id: int | None, current_user: dict | None) -> None:
    """Render the Final Health Assessment & Advice card and any retry controls."""
    conv = _get_conversation()
    n_user_turns = sum(1 for m in conv if m.get("role") == "user")
    assessment = st.session_state.get(_ASSESSMENT_KEY)
    assessment_error = st.session_state.get(_ASSESSMENT_ERROR_KEY)

    # 1. Error state with retry option (without restarting questioning loop)
    if assessment_error and not assessment:
        st.markdown(
            f"""
            <div style="background:rgba(239,68,68,0.12);border:1px solid rgba(239,68,68,0.3);
            border-radius:12px;padding:1.25rem;margin-top:1rem;">
                <div style="font-weight:700;color:#FCA5A5;margin-bottom:0.5rem;display:flex;align-items:center;gap:0.5rem;">
                    ⚠️ Assessment Generation Failed
                </div>
                <div style="font-size:0.85rem;color:var(--text-muted);margin-bottom:0.75rem;">
                    {_safe(assessment_error)}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col_retry, _ = st.columns([1, 2])
        with col_retry:
            if st.button("🔄 Retry Assessment Generation", key="sx4_retry_btn", type="primary", use_container_width=True):
                with st.spinner("Retrying final health assessment..."):
                    try:
                        report = generate_assessment_report(conv, user_context=current_user)
                        if "could not be generated" in report.lower() or "error occurred" in report.lower():
                            st.session_state[_ASSESSMENT_ERROR_KEY] = report
                            st.session_state[_ASSESSMENT_KEY] = None
                        else:
                            st.session_state[_ASSESSMENT_KEY] = report
                            st.session_state[_ASSESSMENT_ERROR_KEY] = None
                            st.session_state[_STAGE_KEY] = 5
                            st.session_state[_FINALIZED_KEY] = True
                            st.rerun()
                    except Exception as exc:
                        st.session_state[_ASSESSMENT_ERROR_KEY] = str(exc)
                        st.rerun()
        return

    # 2. Successfully generated Final Health Assessment & Advice
    if assessment:
        if st.session_state.get(_SAVED_KEY):
            st.success("Assessment saved to your Health Records.")

        st.markdown(
            """
            <div class="final-assessment-card">
                <div class="final-assessment-header">
                    <div class="final-assessment-title">
                        <span>🩺</span> Final Health Assessment & Advice
                    </div>
                    <span class="final-assessment-badge">Official Assessment</span>
                </div>
                <div class="final-assessment-body">
            """,
            unsafe_allow_html=True,
        )
        st.markdown(assessment)
        st.markdown(
            """
                </div>
                <div class="assessment-disclaimer">
                    <strong>Medical Disclaimer:</strong> This assessment was generated by an AI assistant for educational and informational purposes only. It does not constitute a medical diagnosis, clinical judgment, or treatment plan. Always consult a licensed healthcare professional for proper evaluation and care. In case of emergency, call 112 directly.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_a, col_b = st.columns(2)
        with col_a:
            if not st.session_state.get(_SAVED_KEY) and user_id:
                if st.button("💾 Save to Health Records", key="sx4_save_btn", use_container_width=True):
                    ok = _save_assessment_to_records(user_id, assessment, conv)
                    if ok:
                        st.session_state[_SAVED_KEY] = True
                        st.session_state[_STAGE_KEY] = 5
                        st.rerun()
                    else:
                        st.error("Failed to save. Please try again.")

        with col_b:
            if st.button("➕ Start New Assessment", key="sx4_new_after_report_btn", use_container_width=True):
                _confirm_new_assessment()

        return

    # 3. Optional manual button if user wants to conclude early
    if n_user_turns >= 2 and not st.session_state.get(_FINALIZED_KEY):
        st.divider()
        col_gen, col_spacer = st.columns([1, 2])
        with col_gen:
            if st.button(
                "📋 Request Final Advice Now",
                key="sx4_gen_assessment_btn",
                type="secondary",
                use_container_width=True,
            ):
                with st.spinner("Generating your final health assessment..."):
                    try:
                        report = generate_assessment_report(conv, user_context=current_user)
                        if "could not be generated" in report.lower() or "error occurred" in report.lower():
                            st.session_state[_ASSESSMENT_ERROR_KEY] = report
                            st.session_state[_ASSESSMENT_KEY] = None
                        else:
                            st.session_state[_ASSESSMENT_KEY] = report
                            st.session_state[_ASSESSMENT_ERROR_KEY] = None
                            st.session_state[_STAGE_KEY] = 5
                            st.session_state[_FINALIZED_KEY] = True
                            st.session_state[_SAVED_KEY] = False
                    except Exception as exc:
                        st.session_state[_ASSESSMENT_ERROR_KEY] = str(exc)
                        st.session_state[_ASSESSMENT_KEY] = None
                st.rerun()


def _confirm_new_assessment() -> None:
    """
    Clear in-memory session state for a new assessment.
    Resets question counter to 0. Does NOT delete any previously saved DB records.
    """
    keys_to_clear = [
        _CONV_KEY, _SUMMARY_KEY, _STAGE_KEY,
        _ASSESSMENT_KEY, _ASSESSMENT_ERROR_KEY, _QUESTIONS_ASKED_KEY,
        _FINALIZED_KEY, _PENDING_PROMPT_KEY, _LOADING_KEY,
        _SAVED_KEY, _SID_KEY,
    ]
    for k in keys_to_clear:
        if k in st.session_state:
            del st.session_state[k]
    # Increment input version so text area resets cleanly with a fresh key
    st.session_state[_INPUT_VER_KEY] = st.session_state.get(_INPUT_VER_KEY, 0) + 1
    if "sx4_confirm_new" in st.session_state:
        del st.session_state["sx4_confirm_new"]
    st.rerun()


def _maybe_show_new_assessment_confirm() -> None:
    """Show a confirmation dialog before clearing the consultation."""
    if st.session_state.get("sx4_confirm_new"):
        st.warning(
            "Starting a new assessment will clear the current conversation. "
            "Any saved records will be preserved in Health Records."
        )
        col_yes, col_no = st.columns(2)
        with col_yes:
            if st.button("Yes, Start New", key="sx4_confirm_yes", use_container_width=True, type="primary"):
                del st.session_state["sx4_confirm_new"]
                _confirm_new_assessment()
        with col_no:
            if st.button("Cancel", key="sx4_confirm_no", use_container_width=True):
                del st.session_state["sx4_confirm_new"]
                st.rerun()


# ─── Main page renderer ───────────────────────────────────────────────────────
def render_symptom_page(current_user: dict | None) -> None:
    """Main entry point for the Symptom Assessment / AI Consultation page."""
    user_id: int | None = (
        st.session_state.get("medicare_user_id")
        or (current_user.get("id") if current_user else None)
    )
    user_name: str = (
        st.session_state.get("medicare_full_name")
        or (current_user.get("full_name") if current_user else None)
        or st.session_state.get("medicare_username")
        or "Patient"
    )
    user_initial = (user_name[0] if user_name else "U").upper()

    # ── Init session state ────────────────────────────────────────────────────
    _init_session(user_id)
    session_id = st.session_state[_SID_KEY]

    # ── Page top header ───────────────────────────────────────────────────────
    render_top_header(
        title="AI Health Consultation",
        description="Doctor-style adaptive consultation powered by AI.",
        user_name=user_name,
        show_profile_shortcut=True,
    )

    # ── Consultation header + progress ────────────────────────────────────────
    stage = st.session_state.get(_STAGE_KEY, 1)
    _render_consult_header(stage)

    # ── Handle new assessment confirmation modal ───────────────────────────────
    _maybe_show_new_assessment_confirm()

    # ── Handle pending starter prompt ─────────────────────────────────────────
    pending = st.session_state.pop(_PENDING_PROMPT_KEY, None)
    if pending:
        if not _has_started():
            # Insert welcome AI message first
            welcome = get_welcome_message()
            st.session_state[_CONV_KEY].append({"role": "assistant", "content": welcome})
        _run_ai_turn(pending, user_id, current_user, session_id)
        st.rerun()

    # ── Two-column layout ─────────────────────────────────────────────────────
    left_col, right_col = st.columns([3, 2], gap="medium")

    with left_col:
        # ─── Welcome message / starter prompts for fresh session ─────────────
        if not _has_started():
            # Show welcome AI bubble
            welcome_msg = get_welcome_message()
            _render_chat_bubble("assistant", welcome_msg, user_initial)
            st.markdown("<br>", unsafe_allow_html=True)
            _render_starter_prompts()
        else:
            # Render conversation
            _render_conversation(user_initial)

            # Emergency check on last user message
            conv = _get_conversation()
            last_user_msgs = [m for m in conv if m.get("role") == "user"]
            if last_user_msgs:
                _maybe_render_emergency_banner(last_user_msgs[-1]["content"])

            # Assessment section
            _render_assessment_section(user_id, current_user)

        # ─── Input composer area ──────────────────────────────────────────────
        st.markdown("<br>", unsafe_allow_html=True)
        user_input, send_btn, new_btn = _render_input_area()

        if new_btn:
            if _has_started():
                st.session_state["sx4_confirm_new"] = True
                st.rerun()
            else:
                _confirm_new_assessment()

        if send_btn:
            if not user_input:
                st.warning("Please enter a message before sending.")
            elif not is_api_key_configured():
                st.error(
                    "AI service is not configured. "
                    "Please add GROQ_API_KEY to your .env file and restart the application."
                )
            else:
                # Show welcome AI message if this is the very first user message
                if not _has_started():
                    welcome = get_welcome_message()
                    st.session_state[_CONV_KEY].append({"role": "assistant", "content": welcome})

                with st.spinner("AI is thinking..."):
                    _run_ai_turn(user_input, user_id, current_user, session_id)

                # Clear the input by bumping the version counter — this gives
                # the text_area a new key on the next run, so it starts empty.
                # Direct assignment to the widget key is not allowed after
                # the widget has been instantiated (StreamlitWidgetAlreadyInstantiatedError).
                st.session_state[_INPUT_VER_KEY] = st.session_state.get(_INPUT_VER_KEY, 0) + 1
                st.rerun()

    with right_col:
        # ─── Refresh symptom summary from conversation ────────────────────────
        if _has_started():
            _refresh_summary_if_needed()

        summary = st.session_state.get(_SUMMARY_KEY, {})
        _render_summary_panel(summary, user_initial)

        # ─── AI disclaimer box ────────────────────────────────────────────────
        st.markdown(
            """
            <div style="margin-top:1rem;background:rgba(16,24,39,0.6);border:1px solid rgba(148,163,184,0.12);
            border-radius:10px;padding:0.85rem 1rem;font-size:0.75rem;color:var(--text-muted);line-height:1.6;">
            <strong style="color:var(--soft-cyan);font-size:0.72rem;letter-spacing:0.06em;">
            AI ASSISTANT — NOT A DOCTOR</strong><br>
            This service provides educational health information only. It does not diagnose, prescribe, 
            or replace professional medical care. Always consult a qualified healthcare professional 
            for symptoms that concern you.
            </div>
            """,
            unsafe_allow_html=True,
        )
