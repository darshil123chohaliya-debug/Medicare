"""
MEDICARE — Premium Dashboard Page (Phase 3)
Features:
- Personalized welcome section using authentic user identity
- Real account status summary (counts, recent activity date) or honest empty state
- Six functional feature cards navigating to respective pages
- System connectivity indicator (Groq API)
"""

from datetime import datetime
import streamlit as st
from services.groq_service import is_api_key_configured
from database.db_manager import get_user_summary_stats
from ui.components.header import render_top_header
from ui.components.cards import render_feature_card, render_stat_card, render_empty_state


def _format_date(date_str: str | None) -> str:
    """Format an ISO date string into readable text or return None."""
    if not date_str:
        return "None"
    try:
        dt = datetime.fromisoformat(date_str)
        return dt.strftime("%b %d, %Y")
    except Exception:
        return str(date_str)[:10]


def render_dashboard_page(current_user: dict | None) -> None:
    """Render the primary authenticated dashboard."""
    user_name = (
        st.session_state.get("medicare_full_name")
        or (current_user.get("full_name") if current_user else None)
        or st.session_state.get("medicare_username")
        or (current_user.get("username") if current_user else None)
        or "Patient"
    )
    user_id = st.session_state.get("medicare_user_id") or (current_user.get("id") if current_user else None)

    # 1. Top Header
    render_top_header(
        title="Dashboard",
        description="Overview of your personal healthcare companion and records.",
        user_name=user_name,
        show_profile_shortcut=True,
    )

    # 2. Welcome Hero Section
    st.markdown(
        f"""
        <div class="welcome-hero">
            <h2 class="welcome-hero-greeting">Welcome back, <span>{user_name}</span></h2>
            <p class="welcome-hero-subtitle">Your personal AI healthcare companion.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # System Status & API Badge
    api_connected = is_api_key_configured()
    badge_html = (
        '<span class="medicare-badge badge-connected">✓ Groq AI Connected</span>'
        if api_connected
        else '<span class="medicare-badge badge-disconnected">⚠ Groq API Key Missing</span>'
    )
    st.markdown(
        f"""
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.25rem;">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
                <span style="font-size: 0.85rem; color: var(--text-muted); font-weight: 500;">SYSTEM STATUS:</span>
                {badge_html}
            </div>
            <div style="font-size: 0.8rem; color: var(--text-muted);">
                🔒 End-to-End Encrypted Session
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 3. Account Status and Summary Section (Genuine DB queries)
    st.markdown(
        """
        <div class="status-summary-header">
            <h3 class="status-summary-title">📊 Account Activity & Records</h3>
        </div>
        """,
        unsafe_allow_html=True,
    )

    stats = get_user_summary_stats(user_id) if user_id else {
        "assessments_count": 0,
        "reports_count": 0,
        "conversations_count": 0,
        "total_records": 0,
        "latest_record_date": None,
    }

    has_any_data = (
        stats["assessments_count"] > 0
        or stats["reports_count"] > 0
        or stats["conversations_count"] > 0
        or stats["total_records"] > 0
    )

    if has_any_data:
        stat_cols = st.columns(4)
        with stat_cols[0]:
            render_stat_card(
                label="Saved Assessments",
                value=stats["assessments_count"],
                icon="🩺",
                subtext="Symptom analyses",
            )
        with stat_cols[1]:
            render_stat_card(
                label="Medical Reports",
                value=stats["reports_count"],
                icon="📄",
                subtext="Document records",
            )
        with stat_cols[2]:
            render_stat_card(
                label="Conversations",
                value=stats["conversations_count"],
                icon="💬",
                subtext="Chat sessions",
            )
        with stat_cols[3]:
            formatted_date = _format_date(stats["latest_record_date"])
            render_stat_card(
                label="Latest Activity",
                value=formatted_date,
                icon="📅",
                subtext="Most recent saved entry",
            )
    else:
        render_empty_state(
            title="No Saved Health Records Yet",
            description="Your account is ready. Once you take symptom assessments, upload clinical documents, or explore home remedies, your authentic history will appear here.",
            icon="📂",
            action_label="Explore Symptom Assessment →",
            action_page_key="symptoms",
        )

    st.markdown("<div style='height: 1.5rem;'></div>", unsafe_allow_html=True)

    # 4. Main Feature Cards (Six cards with functional navigation)
    st.markdown(
        """
        <div class="status-summary-header">
            <h3 class="status-summary-title">✨ Healthcare Services</h3>
        </div>
        """,
        unsafe_allow_html=True,
    )

    features = [
        {
            "title": "AI Symptom Assessment",
            "desc": "Explore your symptoms through a guided AI health conversation.",
            "icon": "🩺",
            "key": "symptoms",
            "btn_label": "Start Assessment",
        },
        {
            "title": "Medical Document Analyzer",
            "desc": "Upload a medical PDF and ask questions about its contents.",
            "icon": "📄",
            "key": "documents",
            "btn_label": "Analyze Documents",
        },
        {
            "title": "AI Healthcare Chatbot",
            "desc": "Ask general health-related questions and get AI-generated guidance.",
            "icon": "💬",
            "key": "chatbot",
            "btn_label": "Open Chatbot",
        },
        {
            "title": "Home Remedies",
            "desc": "Explore cautious self-care guidance for common, mild symptoms.",
            "icon": "🌿",
            "key": "remedies",
            "btn_label": "View Remedies",
        },
        {
            "title": "Health Profile",
            "desc": "Manage your profile and relevant health information.",
            "icon": "👤",
            "key": "profile",
            "btn_label": "Manage Profile",
        },
        {
            "title": "Health Records",
            "desc": "Review your previously saved assessments and reports.",
            "icon": "📋",
            "key": "records",
            "btn_label": "Review Records",
        },
    ]

    # Render in 2 rows of 3 columns
    for row_idx in range(0, len(features), 3):
        row_cols = st.columns(3)
        row_features = features[row_idx:row_idx+3]
        for col, feat in zip(row_cols, row_features):
            with col:
                render_feature_card(
                    title=feat["title"],
                    description=feat["desc"],
                    icon=feat["icon"],
                    page_key=feat["key"],
                    button_label=feat["btn_label"],
                )
        st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
