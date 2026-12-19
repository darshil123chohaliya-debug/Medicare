"""
MEDICARE — Home Remedies Page (Phase 3 Placeholder)
Clear, honest placeholder explaining cautious self-care guidance.
"""

import streamlit as st
from ui.components.header import render_top_header
from ui.components.cards import render_placeholder_view


def render_remedies_page(current_user: dict | None) -> None:
    user_name = (
        st.session_state.get("medicare_full_name")
        or (current_user.get("full_name") if current_user else None)
        or st.session_state.get("medicare_username")
        or "Patient"
    )

    render_top_header(
        title="Home Remedies",
        description="Explore cautious self-care guidance for common, mild symptoms.",
        user_name=user_name,
        show_profile_shortcut=True,
    )

    render_placeholder_view(
        title="Home Remedies & Self-Care",
        subtitle="Evidence-Based Natural Remedies",
        icon="🌿",
        phase_label="Phase 4 / 5 Feature",
        description=(
            "The Home Remedies advisor will help you discover cautious, well-established self-care steps "
            "for mild discomforts like seasonal cough, sore throat, or mild indigestion."
        ),
        upcoming_items=[
            "Condition-specific home remedy suggestions with preparation steps",
            "Automatic allergy cross-checking using your health profile",
            "Clear contraindications and herb-drug interaction alerts",
            "Definite clinical thresholds indicating when self-care must cease and a doctor must be seen",
        ],
    )
