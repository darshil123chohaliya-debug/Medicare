"""MEDICARE — UI Pages package."""

from ui.pages.dashboard import render_dashboard_page
from ui.pages.symptom_assessment import render_symptom_page
from ui.pages.document_analyzer import render_document_page
from ui.pages.chatbot import render_chatbot_page
from ui.pages.home_remedies import render_remedies_page
from ui.pages.health_profile import render_profile_page
from ui.pages.health_records import render_records_page
from ui.pages.auth_pages import render_login_page, render_register_page

__all__ = [
    "render_dashboard_page",
    "render_symptom_page",
    "render_document_page",
    "render_chatbot_page",
    "render_remedies_page",
    "render_profile_page",
    "render_records_page",
    "render_login_page",
    "render_register_page",
]
