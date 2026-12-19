"""
MEDICARE — Top Header Component (Phase 3)
Renders a consistent, professional top bar across authenticated views.
"""

import streamlit as st
from ui.components.navigation import navigate_to


def render_top_header(
    title: str,
    description: str,
    user_name: str | None = None,
    show_profile_shortcut: bool = True,
) -> None:
    """
    Render the authenticated top header showing:
    - Page title
    - Page description
    - Logged-in user's name
    - Profile shortcut button
    """
    user_display = user_name or st.session_state.get("medicare_full_name") or st.session_state.get("medicare_username") or "User"

    col_title, col_user = st.columns([3.2, 1.2])

    with col_title:
        st.markdown(
            f"""
            <div class="header-left">
                <h1 class="header-title">{title}</h1>
                <p class="header-description">{description}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_user:
        if user_name or st.session_state.get("medicare_logged_in"):
            sub_col1, sub_col2 = st.columns([1.5, 1])
            with sub_col1:
                st.markdown(
                    f"""
                    <div style="display: flex; align-items: center; justify-content: flex-end; height: 100%; padding-top: 0.35rem;">
                        <span class="header-user-badge">👤 {user_display}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with sub_col2:
                if show_profile_shortcut and st.button("⚙️ Profile", key=f"hdr_prof_btn_{title.lower().replace(' ', '_')}", use_container_width=True):
                    navigate_to("profile")
