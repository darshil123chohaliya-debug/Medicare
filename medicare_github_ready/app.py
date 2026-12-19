"""
MEDICARE — Main Streamlit Application (Phase 3)
Entry point. Handles routing between auth and feature pages with a unified design system.
Run with:  streamlit run app.py
"""

from pathlib import Path
from dotenv import load_dotenv

# ── Load environment FIRST before any other app imports ───────────────────────
load_dotenv()

import streamlit as st

# ── Internal modules ──────────────────────────────────────────────────────────
from auth.authentication import init_session, is_logged_in, get_current_user, logout
from database.db_manager import initialize_database
from ui.styles import inject_global_css
from ui.components.navigation import render_sidebar, navigate_to
from ui.pages.dashboard import render_dashboard_page
from ui.pages.symptom_assessment import render_symptom_page
from ui.pages.document_analyzer import render_document_page
from ui.pages.chatbot import render_chatbot_page
from ui.pages.home_remedies import render_remedies_page
from ui.pages.health_profile import render_profile_page
from ui.pages.health_records import render_records_page
from ui.pages.auth_pages import render_login_page, render_register_page

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="MEDICARE — AI Health Assistant",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com/your-repo/medicare",
        "About": "MEDICARE — Your AI-powered personal health assistant.",
    },
)

# ── Inject Global Design System ───────────────────────────────────────────────
inject_global_css()

# Auto-expand sidebar if closed
st.components.v1.html(
    """
    <script>
    (function ensureSidebarOpen() {
        function tryClick() {
            try {
                const btn = window.parent.document.querySelector('[data-testid="collapsedControl"] button, [data-testid="collapsedControl"]');
                if (btn) {
                    btn.click();
                }
            } catch (e) {}
        }
        setTimeout(tryClick, 100);
        setTimeout(tryClick, 400);
    })();
    </script>
    """,
    height=0,
)

# ── Bootstrap ─────────────────────────────────────────────────────────────────
initialize_database()
init_session()

# Ensure required local storage directories exist
for d in ["data", "data/chroma_db", "data/uploaded_pdfs"]:
    Path(d).mkdir(parents=True, exist_ok=True)


# ── Backwards-Compatible Page Aliases ─────────────────────────────────────────
render_dashboard = lambda: render_dashboard_page(get_current_user())


# ── Main Application Router ───────────────────────────────────────────────────
def main() -> None:
    page = render_sidebar()

    if not is_logged_in():
        if page == "register":
            render_register_page()
        else:
            render_login_page()
        return

    # Authenticated routes
    current_user = get_current_user()

    route_map = {
        "dashboard": lambda: render_dashboard_page(current_user),
        "symptoms":  lambda: render_symptom_page(current_user),
        "documents": lambda: render_document_page(current_user),
        "chatbot":   lambda: render_chatbot_page(current_user),
        "remedies":  lambda: render_remedies_page(current_user),
        "profile":   lambda: render_profile_page(current_user),
        "records":   lambda: render_records_page(current_user),
    }

    render_fn = route_map.get(page, lambda: render_dashboard_page(current_user))
    render_fn()


if __name__ == "__main__":
    main()
