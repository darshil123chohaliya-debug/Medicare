"""
MEDICARE — Health Records Page (Phase 3)
Allows authenticated users to review genuine saved records from the database.
Guarantees user privacy using parameterized user-specific queries.
"""

import html
import json
import re
from datetime import datetime
import streamlit as st
from database.db_manager import get_health_records
from ui.components.header import render_top_header
from ui.components.cards import render_empty_state


_CHAT_TURN_PATTERN = re.compile(r"(?:^|\s)(ASSISTANT|USER):\s*")


def _format_timestamp(ts_str: str | None) -> str:
    if not ts_str:
        return "Unknown Date"
    try:
        dt = datetime.fromisoformat(ts_str)
        return dt.strftime("%b %d, %Y • %I:%M %p")
    except Exception:
        return str(ts_str)[:16]


def _parse_chat_messages(content: str | None) -> list[dict]:
    """
    Parse saved conversation content into structured [{role, content}] messages.
    Supports both JSON message lists and legacy/plain-text ASSISTANT:/USER: transcripts.
    """
    if not content or not str(content).strip():
        return []

    raw = str(content).strip()

    # Support JSON-encoded message lists if present
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                msgs = [
                    {
                        "role": str(m.get("role", "")).lower(),
                        "content": str(m.get("content", "")).strip(),
                    }
                    for m in parsed
                    if isinstance(m, dict)
                    and str(m.get("role", "")).lower() in ("user", "assistant")
                    and str(m.get("content", "")).strip()
                ]
                if msgs:
                    return msgs
        except Exception:
            pass

    # Support ASSISTANT:/USER: text transcripts (single-line or multi-line)
    matches = list(_CHAT_TURN_PATTERN.finditer(raw))
    if not matches:
        return []

    messages: list[dict] = []
    for idx, match in enumerate(matches):
        role = match.group(1).lower()
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
        text = raw[start:end].strip()
        if text:
            messages.append({"role": role, "content": text})

    return messages


def _format_bubble_text(text: str) -> str:
    """Escape HTML safely, render **bold** spans, and preserve line breaks."""
    escaped = html.escape(str(text))
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return escaped.replace("\n", "<br>")


def _build_chat_transcript_html(messages: list[dict], user_name: str) -> str:
    """Build a compact, blank-line-free HTML chat transcript matching MEDICARE styles."""
    user_initial = html.escape((user_name[0] if user_name else "U").upper())
    user_label = html.escape(user_name or "You")

    rows: list[str] = []
    for msg in messages:
        role = msg.get("role", "user")
        body_html = _format_bubble_text(msg.get("content", ""))

        if role == "assistant":
            rows.append(
                '<div class="chat-bubble-wrap" style="margin-bottom:0.85rem;">'
                '<div class="chat-avatar avatar-ai">AI</div>'
                '<div style="max-width:82%;min-width:0;">'
                '<div class="bubble-meta" style="margin-top:0;margin-bottom:0.25rem;padding-left:0.1rem;">MEDICARE AI</div>'
                f'<div class="chat-bubble bubble-ai" style="max-width:100%;">{body_html}</div>'
                '</div></div>'
            )
        else:
            rows.append(
                '<div class="chat-bubble-wrap user-wrap" style="margin-bottom:0.85rem;">'
                f'<div class="chat-avatar avatar-user">{user_initial}</div>'
                '<div style="max-width:82%;min-width:0;display:flex;flex-direction:column;align-items:flex-end;">'
                f'<div class="bubble-meta" style="margin-top:0;margin-bottom:0.25rem;padding-right:0.1rem;text-align:right;">{user_label}</div>'
                f'<div class="chat-bubble bubble-user" style="max-width:100%;">{body_html}</div>'
                '</div></div>'
            )

    return (
        '<div style="background:rgba(16, 24, 39, 0.45);border:1px solid var(--border-card);'
        'border-radius:var(--radius-md);padding:1rem 1.15rem 0.25rem 1.15rem;'
        'margin-top:0.75rem;max-height:460px;overflow-y:auto;">'
        + "".join(rows)
        + "</div>"
    )


def render_records_page(current_user: dict | None) -> None:
    user_id = st.session_state.get("medicare_user_id") or (current_user.get("id") if current_user else None)
    user_name = (
        st.session_state.get("medicare_full_name")
        or (current_user.get("full_name") if current_user else None)
        or st.session_state.get("medicare_username")
        or "Patient"
    )

    render_top_header(
        title="Health Records",
        description="Review your previously saved assessments and reports.",
        user_name=user_name,
        show_profile_shortcut=True,
    )

    if not user_id:
        st.warning("Please sign in to view your records.")
        return

    # Filter selector
    filter_col, _ = st.columns([1.5, 2.5])
    with filter_col:
        filter_type = st.selectbox(
            "Filter by Record Type",
            ["All Records", "Symptom Assessment", "Home Remedy", "Document Query", "Chat"],
        )

    type_mapping = {
        "All Records": None,
        "Symptom Assessment": "symptom_check",
        "Home Remedy": "remedy",
        "Document Query": "rag_query",
        "Chat": "chat",
    }
    selected_db_type = type_mapping.get(filter_type)

    records = get_health_records(user_id=user_id, record_type=selected_db_type)

    if not records:
        render_empty_state(
            title="No Saved Records Found",
            description=(
                f"There are currently no saved entries under '{filter_type}'. "
                "As you perform health assessments or save recommendations, they will be archived here."
            ),
            icon="📋",
            action_label="Take AI Symptom Assessment →",
            action_page_key="symptoms",
        )
        return

    st.markdown(
        f'<div style="margin: 1rem 0; font-size: 0.9rem; color: var(--text-muted);">'
        f'Showing <strong>{len(records)}</strong> saved record(s) for your account.</div>',
        unsafe_allow_html=True,
    )

    badge_types = {
        "symptom_check": ("🩺 Symptom Assessment", "rgba(22, 140, 131, 0.2)", "#55D6C2"),
        "remedy": ("🌿 Home Remedy", "rgba(18, 59, 58, 0.35)", "#55D6C2"),
        "rag_query": ("📄 Document Query", "rgba(59, 130, 246, 0.2)", "#93C5FD"),
        "chat": ("💬 Conversation", "rgba(139, 92, 246, 0.2)", "#C4B5FD"),
    }

    for rec in records:
        rtype = rec.get("record_type", "record")
        label, bg, color = badge_types.get(rtype, ("📋 Record", "rgba(148, 163, 184, 0.15)", "#F5F7F6"))
        created_display = _format_timestamp(rec.get("created_at"))
        title_safe = html.escape(str(rec.get("title", "Untitled Record")))
        raw_content = rec.get("content", "") or ""
        chat_messages = _parse_chat_messages(raw_content)

        if chat_messages:
            body_html = _build_chat_transcript_html(chat_messages, user_name=user_name)
            msg_count_badge = (
                f'<span style="font-size:0.75rem;color:var(--text-muted);'
                f'background:rgba(148,163,184,0.12);padding:0.15rem 0.55rem;'
                f'border-radius:9999px;margin-left:0.5rem;">{len(chat_messages)} messages</span>'
            )
        else:
            content_safe = html.escape(raw_content).replace("\n", "<br>")
            body_html = (
                f'<p style="color: var(--text-muted); font-size: 0.9rem; line-height: 1.5; '
                f'margin-bottom: 0.25rem;">{content_safe}</p>'
            )
            msg_count_badge = ""

        with st.container():
            st.markdown(
                f'<div style="background: var(--card-bg); border: 1px solid var(--border-card); '
                f'border-radius: var(--radius-md); padding: 1.25rem 1.5rem; margin-bottom: 0.75rem; '
                f'box-shadow: var(--shadow-card);">'
                f'<div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem;">'
                f'<div style="display:flex;align-items:center;">'
                f'<span style="background: {bg}; color: {color}; padding: 0.25rem 0.75rem; '
                f'border-radius: 9999px; font-size: 0.8rem; font-weight: 600;">{label}</span>'
                f'{msg_count_badge}</div>'
                f'<span style="font-size: 0.8rem; color: var(--text-muted);">{created_display}</span>'
                f'</div>'
                f'<h4 style="color: var(--white); margin: 0.35rem 0 0.5rem 0; font-size: 1.15rem;">{title_safe}</h4>'
                f'{body_html}</div>',
                unsafe_allow_html=True,
            )
            if rec.get("ai_response"):
                with st.expander("🔍 View AI Guidance & Details"):
                    st.markdown(rec["ai_response"])
