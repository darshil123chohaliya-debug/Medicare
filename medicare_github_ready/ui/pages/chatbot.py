"""
MEDICARE — AI Healthcare Chatbot Page (Phase 6)
Interactive AI healthcare chatbot answering general healthcare questions,
medication guidance, and healthy lifestyle tips with RAG-based clinical knowledge
and bilingual (English & Gujarati) support.
"""

import html
from datetime import datetime
from typing import Optional
import streamlit as st

from ui.components.header import render_top_header
from services.chat_service import (
    process_chat_message,
    new_session_id,
    get_welcome_message,
    SUGGESTED_QUESTIONS,
    is_gujarati_text,
)

# Session state keys
_CONV_KEY = "chatbot_messages"
_SID_KEY = "chatbot_session_id"
_INPUT_VER_KEY = "chatbot_input_ver"
_PENDING_PROMPT_KEY = "chatbot_pending_prompt"
_LOADING_KEY = "chatbot_loading"


def _safe(text: str) -> str:
    """HTML-escape a string for safe embedding."""
    return html.escape(str(text)) if text else ""


def _format_time(iso_str: Optional[str] = None) -> str:
    """Return a clean time string like '02:30 PM'."""
    try:
        if iso_str:
            dt = datetime.fromisoformat(iso_str)
        else:
            dt = datetime.now()
        return dt.strftime("%I:%M %p")
    except Exception:
        return ""


def _render_chat_bubble(
    role: str,
    content: str,
    user_initial: str,
    timestamp: str = "",
    is_emergency: bool = False,
    retrieved_context: Optional[list] = None,
) -> None:
    """Render a single conversation turn adhering to the MEDICARE design system."""
    time_display = timestamp or _format_time()

    if is_emergency:
        # Prominent Emergency Banner
        escaped_body = html.escape(content).replace("\n", "<br>")
        st.markdown(
            f"""
            <div class="emergency-banner" style="margin-bottom: 1rem;">
                <div class="emergency-banner-title">🚨 Immediate Medical Emergency Warning</div>
                <div class="emergency-banner-body">{escaped_body}</div>
                <div class="emergency-number">Emergency Helpline: 112 (India) / 911 (US)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    if role == "assistant":
        avatar_html = '<div class="chat-avatar avatar-ai">🩺</div>'
        # Convert markdown newlines to readable html breaks while escaping special chars
        escaped = html.escape(content).replace("\n", "<br>")
        # Restore bold markdown formatting (**text** -> <strong>text</strong>)
        import re
        escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
        escaped = re.sub(r"•\s*", r"&bull; ", escaped)

        meta_html = f'<div class="bubble-meta">MEDICARE AI &bull; {time_display}</div>'
        bubble_html = f'<div class="chat-bubble bubble-ai">{escaped}{meta_html}</div>'
        wrap_class = ""
    else:
        avatar_html = f'<div class="chat-avatar avatar-user">{_safe(user_initial)}</div>'
        escaped = html.escape(content).replace("\n", "<br>")
        meta_html = f'<div class="bubble-meta">You &bull; {time_display}</div>'
        bubble_html = f'<div class="chat-bubble bubble-user">{escaped}{meta_html}</div>'
        wrap_class = "user-wrap"

    st.markdown(
        f'<div class="chat-bubble-wrap {wrap_class}">{avatar_html}{bubble_html}</div>',
        unsafe_allow_html=True,
    )

    # Optional RAG knowledge grounding drawer
    if role == "assistant" and retrieved_context:
        with st.expander(f"📚 Verified Knowledge Sources ({len(retrieved_context)} references)", expanded=False):
            for i, chunk in enumerate(retrieved_context, 1):
                topic = chunk.get("topic", "Healthcare Topic")
                source = chunk.get("source", "Knowledge Base")
                c_snippet = chunk.get("content", "")[:280] + "..." if len(chunk.get("content", "")) > 280 else chunk.get("content", "")
                st.caption(f"**[{i}] {topic}** — *{source}*")
                st.markdown(f"> {c_snippet}")


def _render_suggested_pills(title: str, questions: list[dict], key_prefix: str) -> None:
    """Render responsive clickable suggested question buttons."""
    st.markdown(
        f'<div style="font-size:0.85rem;font-weight:600;color:var(--soft-cyan);margin:0.5rem 0 0.25rem 0;">{title}</div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(min(len(questions), 3))
    for idx, item in enumerate(questions):
        col = cols[idx % len(cols)]
        with col:
            q_text = item["question"]
            label = q_text if len(q_text) <= 60 else q_text[:57] + "..."
            if st.button(
                f"💬 {label}",
                key=f"{key_prefix}_{idx}",
                help=q_text,
                use_container_width=True,
            ):
                st.session_state[_PENDING_PROMPT_KEY] = q_text
                st.rerun()


def render_chatbot_page(current_user: Optional[dict]) -> None:
    """
    Renders the complete Phase 6 AI Healthcare Chatbot workspace.
    Maintains exact sidebar navigation and MEDICARE SaaS styling.
    """
    user_id = st.session_state.get("medicare_user_id") or (current_user.get("id") if current_user else None)
    user_name = (
        st.session_state.get("medicare_full_name")
        or (current_user.get("full_name") if current_user else None)
        or st.session_state.get("medicare_username")
        or "Patient"
    )
    user_initial = (user_name[0] if user_name else "P").upper()

    # ── Top Header ────────────────────────────────────────────────────────────
    render_top_header(
        title="AI Healthcare Chatbot",
        description="Ask general health, medication, and lifestyle questions with grounded clinical knowledge.",
        user_name=user_name,
        show_profile_shortcut=True,
    )

    # ── Medical Informational Disclaimer Banner ───────────────────────────────
    st.markdown(
        """
        <div style="background:rgba(22, 140, 131, 0.12); border:1px solid rgba(85, 214, 194, 0.28);
                    border-radius:10px; padding:0.75rem 1rem; margin-bottom:1.25rem;">
            <div style="display:flex; align-items:center; gap:0.6rem;">
                <span style="font-size:1.2rem;">⚠️</span>
                <div style="font-size:0.82rem; color:var(--text-primary); line-height:1.45;">
                    <strong style="color:var(--soft-cyan);">Medical Safety Notice:</strong>
                    MEDICARE provides general healthcare information for educational purposes only.
                    It is <strong>NOT a medical diagnosis</strong>, treatment plan, or personal prescription.
                    Always consult a qualified doctor or licensed pharmacist for medication and treatment decisions.
                    In an emergency, immediately call <strong>112</strong> (India) or <strong>911</strong> (US).
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Session State Initialization ──────────────────────────────────────────
    if _CONV_KEY not in st.session_state:
        st.session_state[_CONV_KEY] = []
    if _SID_KEY not in st.session_state:
        st.session_state[_SID_KEY] = new_session_id()
    if _INPUT_VER_KEY not in st.session_state:
        st.session_state[_INPUT_VER_KEY] = 0
    if _PENDING_PROMPT_KEY not in st.session_state:
        st.session_state[_PENDING_PROMPT_KEY] = None
    if _LOADING_KEY not in st.session_state:
        st.session_state[_LOADING_KEY] = False

    messages = st.session_state[_CONV_KEY]
    session_id = st.session_state[_SID_KEY]

    # ── Welcome & Suggested Prompts (When Chat Is Fresh) ─────────────────────
    if not messages:
        welcome_info = get_welcome_message(user_name)
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="padding:0.25rem 0.5rem;">
                    <h3 style="color:var(--white); margin:0 0 0.5rem 0; font-size:1.25rem;">
                        🩺 {welcome_info['title']}
                    </h3>
                    <div style="color:var(--text-muted); font-size:0.9rem; line-height:1.6; margin-bottom:1rem;">
                        Your intelligent personal healthcare companion for clear, grounded health information.
                        Support is available in both <strong>English</strong> and <strong>ગુજરાતી (Gujarati)</strong>.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Categorized Suggested Questions
            st.markdown("#### 💡 Suggested Topics to Get Started")
            st.caption("Click any question below to immediately ask the healthcare chatbot:")

            general_qs = [q for q in SUGGESTED_QUESTIONS if q["category"] == "General Health"]
            med_qs = [q for q in SUGGESTED_QUESTIONS if q["category"] == "Medication Safety"]
            lifestyle_qs = [q for q in SUGGESTED_QUESTIONS if q["category"] == "Healthy Lifestyle"]
            guj_qs = [q for q in SUGGESTED_QUESTIONS if q["category"] == "ગુજરાતી પ્રશ્નો"]

            tab_en, tab_gu = st.tabs(["🌐 English Questions", "🇮🇳 ગુજરાતી પ્રશ્નો"])
            with tab_en:
                _render_suggested_pills("Common Diseases & Symptoms", general_qs, "starter_gen")
                _render_suggested_pills("Medication Precautions & Safety", med_qs, "starter_med")
                _render_suggested_pills("Healthy Lifestyle Habits", lifestyle_qs, "starter_life")

            with tab_gu:
                _render_suggested_pills("સામાન્ય રોગો, લક્ષણો અને સાવચેતી", guj_qs, "starter_guj")

    # ── Render Conversation History ───────────────────────────────────────────
    if messages:
        st.markdown('<div class="chat-workspace">', unsafe_allow_html=True)
        for msg in messages:
            _render_chat_bubble(
                role=msg.get("role", "assistant"),
                content=msg.get("content", ""),
                user_initial=user_initial,
                timestamp=msg.get("timestamp", ""),
                is_emergency=msg.get("is_emergency", False),
                retrieved_context=msg.get("retrieved_context"),
            )
        st.markdown("</div>", unsafe_allow_html=True)

        # Quick Suggested Questions Accordion for Ongoing Conversation
        with st.expander("💡 View Suggested Healthcare Questions", expanded=False):
            q_cols = st.columns(3)
            for idx, q in enumerate(SUGGESTED_QUESTIONS[:6]):
                with q_cols[idx % 3]:
                    if st.button(f"💬 {q['question'][:45]}...", key=f"ongoing_q_{idx}", use_container_width=True):
                        st.session_state[_PENDING_PROMPT_KEY] = q["question"]
                        st.rerun()

    # ── Input Area & Control Buttons ──────────────────────────────────────────
    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

    input_ver = st.session_state[_INPUT_VER_KEY]
    input_widget_key = f"chatbot_user_query_{input_ver}"

    # Check if a pending prompt was queued from a pill button
    pending_prompt = st.session_state.get(_PENDING_PROMPT_KEY)
    default_text = pending_prompt if pending_prompt else ""

    col_input, col_actions = st.columns([4, 1.2])

    with col_input:
        user_query = st.text_area(
            label="Chat Input",
            value=default_text,
            placeholder="Type your healthcare question in English or ગુજરાતી... (e.g., 'What are the precautions for Paracetamol?')",
            key=input_widget_key,
            height=85,
            label_visibility="collapsed",
            disabled=st.session_state[_LOADING_KEY],
        )

    with col_actions:
        send_clicked = st.button(
            "🚀 Send",
            key="chatbot_send_btn",
            use_container_width=True,
            type="primary",
            disabled=st.session_state[_LOADING_KEY],
        )
        clear_clicked = st.button(
            "🧹 Clear Chat",
            key="chatbot_clear_btn",
            use_container_width=True,
            disabled=st.session_state[_LOADING_KEY],
            help="Clear current conversation history and start a fresh chat session.",
        )

    # ── Handle Clear Chat ─────────────────────────────────────────────────────
    if clear_clicked:
        st.session_state[_CONV_KEY] = []
        st.session_state[_SID_KEY] = new_session_id()
        st.session_state[_PENDING_PROMPT_KEY] = None
        st.session_state[_INPUT_VER_KEY] += 1
        st.rerun()

    # ── Handle Message Submission ─────────────────────────────────────────────
    # Either user clicked send, or pending prompt was set and we trigger send
    should_send = send_clicked or (pending_prompt is not None and not default_text.strip())

    # If pending prompt was provided, we consume it
    text_to_process = (pending_prompt or user_query or "").strip()

    if send_clicked or pending_prompt:
        if not text_to_process:
            st.warning("Please type a healthcare question before sending.")
            return

        # Clear pending prompt and reset input field
        st.session_state[_PENDING_PROMPT_KEY] = None
        st.session_state[_INPUT_VER_KEY] += 1

        # Add user message to state
        timestamp_now = datetime.now().isoformat()
        st.session_state[_CONV_KEY].append(
            {
                "role": "user",
                "content": text_to_process,
                "timestamp": timestamp_now,
                "is_emergency": False,
                "retrieved_context": [],
            }
        )

        # Execute response with loading indicator
        with st.spinner("🩺 MEDICARE is retrieving clinical knowledge and formulating response..."):
            st.session_state[_LOADING_KEY] = True
            result = process_chat_message(
                user_id=user_id,
                session_id=session_id,
                user_message=text_to_process,
                history=st.session_state[_CONV_KEY][:-1],
            )
            st.session_state[_LOADING_KEY] = False

        # Add assistant response to state
        st.session_state[_CONV_KEY].append(
            {
                "role": "assistant",
                "content": result["reply"],
                "timestamp": datetime.now().isoformat(),
                "is_emergency": result["is_emergency"],
                "retrieved_context": result.get("retrieved_context", []),
            }
        )

        st.rerun()
