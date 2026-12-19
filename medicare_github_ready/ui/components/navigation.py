"""
MEDICARE — Navigation & Sidebar Component (Phase 3)
Handles page routing, sidebar rendering, and active page state.
Uses index-controlled radio widgets to avoid StreamlitWidgetAlreadyInstantiatedError.
"""

from typing import Optional
import streamlit as st
from auth.authentication import is_logged_in, logout

PAGES_AUTH = {
    "🏠 Dashboard": "dashboard",
    "🩺 Symptom Assessment": "symptoms",
    "📄 Medical Document Analyzer": "documents",
    "💬 AI Healthcare Chatbot": "chatbot",
    "🌿 Home Remedies": "remedies",
    "👤 Health Profile": "profile",
    "📋 Health Records": "records",
}

PAGE_KEY_TO_LABEL = {v: k for k, v in PAGES_AUTH.items()}

PAGES_UNAUTH = {
    "🔐 Login": "login",
    "📝 Register": "register",
}


def navigate_to(page_key: str) -> None:
    """Programmatically navigate to an authenticated page and trigger rerun."""
    st.session_state["medicare_active_page"] = page_key
    st.rerun()


def render_sidebar() -> str:
    """
    Render the MEDICARE sidebar navigation.
    Returns the active page key (e.g. 'dashboard', 'symptoms', 'login').
    """
    with st.sidebar:
        # Branding
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="brand-icon">🩺</div>
                <div>
                    <h2 class="brand-text-title">MEDICARE</h2>
                    <p class="brand-text-tagline">AI Healthcare Companion</p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if is_logged_in():
            user_name = (
                st.session_state.get("medicare_full_name")
                or st.session_state.get("medicare_username")
                or "Patient"
            )
            initial = (user_name[0] if user_name else "P").upper()

            st.markdown(
                f"""
                <div class="sidebar-user-card">
                    <div class="sidebar-user-avatar">{initial}</div>
                    <div class="sidebar-user-details">
                        <div class="sidebar-user-name" title="{user_name}">{user_name}</div>
                        <div class="sidebar-user-role">Authenticated User</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Determine selected index from current active page
            options = list(PAGES_AUTH.keys())
            current_target = st.session_state.get("medicare_active_page", "dashboard")
            expected_label = PAGE_KEY_TO_LABEL.get(current_target, "🏠 Dashboard")
            current_idx = options.index(expected_label) if expected_label in options else 0

            selected_label = st.radio(
                "Navigation Menu",
                options=options,
                index=current_idx,
                label_visibility="collapsed",
            )

            active_key = PAGES_AUTH.get(selected_label, "dashboard")
            st.session_state["medicare_active_page"] = active_key

            st.markdown("<div style='height: 1.5rem;'></div>", unsafe_allow_html=True)
            st.markdown("<hr style='border: none; border-top: 1px solid rgba(85, 214, 194, 0.15); margin: 1rem 0;'>", unsafe_allow_html=True)

            if st.button("🚪 Sign Out", key="sidebar_logout_btn", use_container_width=True):
                if "medicare_active_page" in st.session_state:
                    del st.session_state["medicare_active_page"]
                logout()

            return active_key

        else:
            unauth_options = list(PAGES_UNAUTH.keys())
            curr_unauth = st.session_state.get("medicare_unauth_page", "login")
            curr_unauth_idx = 1 if curr_unauth == "register" else 0

            selected_unauth = st.radio(
                "Access Portal",
                options=unauth_options,
                index=curr_unauth_idx,
                label_visibility="collapsed",
            )
            active_unauth = PAGES_UNAUTH.get(selected_unauth, "login")
            st.session_state["medicare_unauth_page"] = active_unauth

            from auth.authentication import get_last_logged_in_user, quick_relogin
            last_user = get_last_logged_in_user()
            if last_user:
                st.markdown("<div style='height: 1.25rem;'></div>", unsafe_allow_html=True)
                last_uname = last_user.get("username", "User")
                if st.button(f"⚡ 1-Click Sign In ({last_uname})", key="sidebar_quick_login_btn", use_container_width=True, help="Quickly sign back into your account"):
                    ok, _ = quick_relogin()
                    if ok:
                        st.session_state["medicare_active_page"] = "dashboard"
                        st.rerun()

            return active_unauth
