"""
MEDICARE — Health Records Page (Phase 3)
Allows authenticated users to review genuine saved records from the database.
Guarantees user privacy using parameterized user-specific queries.
"""

from datetime import datetime
import streamlit as st
from database.db_manager import get_health_records
from ui.components.header import render_top_header
from ui.components.cards import render_empty_state


def _format_timestamp(ts_str: str | None) -> str:
    if not ts_str:
        return "Unknown Date"
    try:
        dt = datetime.fromisoformat(ts_str)
        return dt.strftime("%b %d, %Y • %I:%M %p")
    except Exception:
        return str(ts_str)[:16]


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
    filter_col, search_col = st.columns([1.5, 2.5])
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
        f"""
        <div style="margin: 1rem 0; font-size: 0.9rem; color: var(--text-muted);">
            Showing <strong>{len(records)}</strong> saved record(s) for your account.
        </div>
        """,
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

        with st.container():
            st.markdown(
                f"""
                <div style="
                    background: var(--card-bg);
                    border: 1px solid var(--border-card);
                    border-radius: var(--radius-md);
                    padding: 1.25rem 1.5rem;
                    margin-bottom: 1rem;
                    box-shadow: var(--shadow-card);
                ">
                    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem;">
                        <span style="
                            background: {bg};
                            color: {color};
                            padding: 0.25rem 0.75rem;
                            border-radius: 9999px;
                            font-size: 0.8rem;
                            font-weight: 600;
                        ">{label}</span>
                        <span style="font-size: 0.8rem; color: var(--text-muted);">{created_display}</span>
                    </div>
                    <h4 style="color: var(--white); margin: 0.35rem 0 0.5rem 0; font-size: 1.15rem;">
                        {rec.get('title', 'Untitled Record')}
                    </h4>
                    <p style="color: var(--text-muted); font-size: 0.9rem; line-height: 1.5; margin-bottom: 0.75rem;">
                        {rec.get('content', '')}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if rec.get("ai_response"):
                with st.expander("🔍 View AI Guidance & Details"):
                    st.markdown(rec["ai_response"])
