"""
MEDICARE — Card & Placeholder Components (Phase 3)
Reusable UI cards for features, statistics, empty states, and placeholders.
"""

from typing import Optional
import streamlit as st
from ui.components.navigation import navigate_to


def render_feature_card(
    title: str,
    description: str,
    icon: str,
    page_key: str,
    button_label: str = "Launch",
) -> None:
    """
    Renders a unified feature card with icon, title, description,
    and a functional Streamlit button that routes to page_key.
    """
    st.markdown(
        f"""
        <div class="feature-card-wrapper">
            <div>
                <div class="feature-card-header">
                    <div class="feature-card-icon-box">{icon}</div>
                    <h3 class="feature-card-title">{title}</h3>
                </div>
                <p class="feature-card-desc">{description}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button(f"{button_label} →", key=f"btn_nav_{page_key}", use_container_width=True):
        navigate_to(page_key)


def render_stat_card(
    label: str,
    value: str | int,
    icon: str,
    subtext: str = "",
) -> None:
    """
    Renders an authentic status/metric card.
    Never fabricates statistics.
    """
    subtext_html = f'<p class="stat-card-subtext">{subtext}</p>' if subtext else ''
    st.markdown(
        f"""
        <div class="medicare-stat-card">
            <div class="stat-card-top">
                <span class="stat-card-label">{label}</span>
                <span class="stat-card-icon">{icon}</span>
            </div>
            <div class="stat-card-value">{value}</div>
            {subtext_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(
    title: str,
    description: str,
    icon: str = "📋",
    action_label: Optional[str] = None,
    action_page_key: Optional[str] = None,
) -> None:
    """
    Renders an honest, attractive empty state when no records exist.
    """
    st.markdown(
        f"""
        <div class="medicare-empty-state">
            <div class="empty-state-icon">{icon}</div>
            <h4 class="empty-state-title">{title}</h4>
            <p class="empty-state-text">{description}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if action_label and action_page_key:
        col1, col2, col3 = st.columns([1, 1.2, 1])
        with col2:
            if st.button(action_label, key=f"empty_action_{action_page_key}", use_container_width=True):
                navigate_to(action_page_key)


def render_placeholder_view(
    title: str,
    subtitle: str,
    icon: str,
    phase_label: str,
    description: str,
    upcoming_items: list[str],
) -> None:
    """
    Renders a consistent, honest placeholder for upcoming phases.
    Never pretends to run AI analysis or fabricate patient outcomes.
    """
    items_html = "".join(f"<li>{item}</li>" for item in upcoming_items)

    st.markdown(
        f"""
        <div class="medicare-placeholder-card">
            <span class="placeholder-phase-tag">{phase_label}</span>
            <h2 class="placeholder-heading">{icon} {title}</h2>
            <p class="placeholder-body">{description}</p>
            <div class="placeholder-features-list">
                <strong style="color: var(--white); font-size: 0.95rem;">Scheduled Capabilities:</strong>
                <ul>
                    {items_html}
                </ul>
            </div>
            <p style="color: var(--text-muted); font-size: 0.85rem; margin-top: 1rem;">
                ℹ️ <em>This module interface will be activated in an upcoming development phase. All underlying infrastructure is configured and ready.</em>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 1.5, 1])
    with col1:
        if st.button("← Return to Dashboard", key=f"back_dash_{title.lower().replace(' ', '_')}", use_container_width=True):
            navigate_to("dashboard")
