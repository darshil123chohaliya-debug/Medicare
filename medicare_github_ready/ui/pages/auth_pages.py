"""
MEDICARE — Authentication Pages (Phase 3)
Polished login and registration views with Deep Navy/Teal aesthetics.
Preserves existing SQLite user accounts, password hashing, and authentication logic.
"""

import streamlit as st
from auth.authentication import login, register


def render_login_page() -> None:
    """Render the polished Sign In view."""
    st.markdown(
        """
        <div class="welcome-hero" style="text-align: center; padding: 3rem 2rem; margin-bottom: 2rem;">
            <div style="font-size: 2.75rem; margin-bottom: 0.5rem;">🩺</div>
            <h1 style="color: var(--white); font-size: 2.2rem; margin: 0 0 0.5rem 0; font-weight: 700;">MEDICARE</h1>
            <p style="color: var(--soft-cyan); font-size: 1.05rem; margin: 0; font-weight: 400;">
                AI-Powered Personal Healthcare Companion
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 1.25, 1])
    with col2:
        st.markdown("<h3 style='color: var(--white); margin-bottom: 1.25rem;'>🔐 Sign In to Your Portal</h3>", unsafe_allow_html=True)

        with st.form("login_form"):
            username = st.text_input("Username", placeholder="e.g. john_doe", key="login_username")
            password = st.text_input("Password", type="password", placeholder="••••••••", key="login_password")
            submitted = st.form_submit_button("Sign In →", use_container_width=True)

        if submitted:
            ok, err = login(username, password)
            if ok:
                st.session_state["medicare_active_page"] = "dashboard"
                st.success("✅ Welcome back! Directing to Dashboard...")
                st.rerun()
            else:
                st.error(f"❌ {err}")

        # Quick 1-Click Access for Instant Navigation
        st.markdown("<div style='text-align: center; margin: 1rem 0; color: var(--text-muted); font-size: 0.85rem;'>— OR QUICK ACCESS —</div>", unsafe_allow_html=True)
        if st.button("⚡ 1-Click Sign In (darshil)", key="btn_quick_signin_darshil", use_container_width=True, type="secondary"):
            ok, err = login("darshil", "123456")
            if not ok:
                # Auto-create demo account on fresh cloud deployments
                register("darshil", "darshil@medicare.local", "123456", "Darshil")
                ok, err = login("darshil", "123456")
            if ok:
                st.session_state["medicare_active_page"] = "dashboard"
                st.rerun()
            else:
                st.error(f"❌ {err}")

        st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
        st.markdown(
            """
            <div style="text-align: center; color: var(--text-muted); font-size: 0.88rem;">
                Default Credentials: <code>darshil</code> / <code>123456</code><br/>
                New to MEDICARE? Select <strong>📝 Register</strong> in the sidebar.
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_register_page() -> None:
    """Render the polished Create Account view."""
    st.markdown(
        """
        <div class="welcome-hero" style="text-align: center; padding: 3rem 2rem; margin-bottom: 2rem;">
            <div style="font-size: 2.75rem; margin-bottom: 0.5rem;">🩺</div>
            <h1 style="color: var(--white); font-size: 2.2rem; margin: 0 0 0.5rem 0; font-weight: 700;">MEDICARE</h1>
            <p style="color: var(--soft-cyan); font-size: 1.05rem; margin: 0; font-weight: 400;">
                Create Your Confidential Health Account
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        st.markdown("<h3 style='color: var(--white); margin-bottom: 1.25rem;'>📝 Register Account</h3>", unsafe_allow_html=True)

        with st.form("register_form"):
            full_name = st.text_input("Full Name", placeholder="e.g. John Doe", key="reg_full_name")
            username  = st.text_input("Username", placeholder="e.g. john_doe", key="reg_username")
            email     = st.text_input("Email Address", placeholder="john@example.com", key="reg_email")
            password  = st.text_input("Password", type="password", placeholder="Minimum 4 characters", key="reg_password")
            confirm   = st.text_input("Confirm Password", type="password", placeholder="Repeat password", key="reg_confirm")
            submitted = st.form_submit_button("Create Account →", use_container_width=True)

        if submitted:
            if password != confirm:
                st.error("❌ Passwords do not match. Please re-enter your password.")
            else:
                ok, err = register(username, email, password, full_name)
                if ok:
                    st.success("✅ Account created successfully! Please sign in using the sidebar or login tab.")
                    st.session_state["medicare_unauth_page"] = "login"
                    st.rerun()
                else:
                    st.error(f"❌ {err}")

        st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)
        st.markdown(
            """
            <div style="text-align: center; color: var(--text-muted); font-size: 0.88rem;">
                Already have an account? Select <strong>🔐 Login</strong> in the sidebar.
            </div>
            """,
            unsafe_allow_html=True,
        )
