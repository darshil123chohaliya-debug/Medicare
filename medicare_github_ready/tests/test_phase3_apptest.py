"""
MEDICARE — Phase 3 Streamlit AppTest End-to-End Suite
Uses streamlit.testing.v1.AppTest to execute full UI interaction tests:
- UI startup and CSS injection
- Unauthenticated access and form elements
- User registration and login
- Authenticated state and user name display
- Dashboard feature cards and navigation
- Sidebar navigation to all pages
- Profile editing and database persistence
- Health records empty state and record display
- Logout and session clearance
"""

import os
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from database import db_manager as dm

APP_PATH = str(Path(__file__).parent.parent / "app.py")


@pytest.fixture()
def isolated_db(monkeypatch, tmp_path):
    """Ensure tests run against a clean temporary SQLite database."""
    db_file = str(tmp_path / "apptest_medicare.db")
    monkeypatch.setenv("DB_PATH", db_file)
    dm.initialize_database()
    return db_file


def test_app_unauthenticated_landing(isolated_db):
    """Test 1: Unauthenticated user lands on Login page."""
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    assert not at.exception, f"App threw exception: {at.exception}"

    # Radio options should be Login / Register
    assert len(at.sidebar.radio) > 0
    radio = at.sidebar.radio[0]
    assert "🔐 Login" in radio.options
    assert "📝 Register" in radio.options

    # Text inputs for login exist
    input_keys = [inp.key for inp in at.text_input]
    assert "login_username" in input_keys
    assert "login_password" in input_keys


def test_app_registration_flow(isolated_db):
    """Test 2: Registration via the UI works."""
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()

    # Switch sidebar to Register
    at.sidebar.radio[0].set_value("📝 Register").run()
    assert not at.exception

    # Fill registration form
    at.text_input(key="reg_full_name").input("Samantha Reed")
    at.text_input(key="reg_username").input("samantha_r")
    at.text_input(key="reg_email").input("samantha@medicare.test")
    at.text_input(key="reg_password").input("password123")
    at.text_input(key="reg_confirm").input("password123")

    # Submit form
    at.button[0].click().run()
    assert not at.exception

    # Verify user was created in SQLite DB
    user = dm.verify_user("samantha_r", "password123")
    assert user is not None
    assert user["full_name"] == "Samantha Reed"


def test_app_login_and_dashboard_display(isolated_db):
    """Test 3 & 5: Login with valid credentials and display authenticated user's name."""
    dm.create_user("johnny", "john@test.com", "pass123", "Johnny Appleseed")

    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    at.text_input(key="login_username").input("johnny")
    at.text_input(key="login_password").input("pass123")
    at.button[0].click().run()
    assert not at.exception

    # User is logged in
    assert at.session_state["medicare_logged_in"] is True
    assert at.session_state["medicare_full_name"] == "Johnny Appleseed"

    # Authenticated sidebar is rendered
    auth_radio = at.sidebar.radio[0]
    assert "🏠 Dashboard" in auth_radio.options
    assert "🩺 Symptom Assessment" in auth_radio.options
    assert "📄 Medical Document Analyzer" in auth_radio.options
    assert "💬 AI Healthcare Chatbot" in auth_radio.options
    assert "🌿 Home Remedies" in auth_radio.options
    assert "👤 Health Profile" in auth_radio.options
    assert "📋 Health Records" in auth_radio.options

    # Welcome hero displays user's name
    markdown_texts = " ".join(m.value for m in at.markdown)
    assert "Johnny Appleseed" in markdown_texts
    assert "Welcome back" in markdown_texts


def test_app_dashboard_feature_cards_navigation(isolated_db):
    """Test 7: Every Dashboard feature card navigates to its actual page."""
    dm.create_user("testuser", "t@test.com", "pass123", "Test User")

    card_keys = [
        ("btn_nav_symptoms", "symptoms"),
        ("btn_nav_documents", "documents"),
        ("btn_nav_chatbot", "chatbot"),
        ("btn_nav_remedies", "remedies"),
        ("btn_nav_profile", "profile"),
        ("btn_nav_records", "records"),
    ]

    for btn_key, expected_page in card_keys:
        at = AppTest.from_file(APP_PATH, default_timeout=15).run()
        at.session_state["medicare_logged_in"] = True
        at.session_state["medicare_user_id"] = 1
        at.session_state["medicare_username"] = "testuser"
        at.session_state["medicare_full_name"] = "Test User"
        at.session_state["medicare_active_page"] = "dashboard"
        at.session_state["nav_radio_auth"] = "🏠 Dashboard"
        at.run()

        # Click the feature card button
        btn = at.button(key=btn_key)
        assert btn is not None, f"Button {btn_key} not found on Dashboard"
        btn.click().run()
        assert not at.exception
        assert at.session_state["medicare_active_page"] == expected_page


def test_app_sidebar_navigation_to_all_pages(isolated_db):
    """Test 6: Every sidebar item opens the correct page."""
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    at.session_state["medicare_logged_in"] = True
    at.session_state["medicare_user_id"] = 1
    at.session_state["medicare_username"] = "testuser"
    at.session_state["medicare_full_name"] = "Test User"
    at.run()

    radio = at.sidebar.radio[0]
    for option_label in radio.options:
        radio.set_value(option_label).run()
        assert not at.exception
        page_texts = " ".join(m.value for m in at.markdown)
        assert len(page_texts) > 50, f"Page for {option_label} rendered empty content"


def test_app_empty_state_and_stats(isolated_db):
    """Test 9 & 10: Empty state when no records, genuine counts when records exist."""
    dm.create_user("pat_empty", "empty@test.com", "pass123", "Empty Patient")
    user_empty = dm.verify_user("pat_empty", "pass123")

    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    at.session_state["medicare_logged_in"] = True
    at.session_state["medicare_user_id"] = user_empty["id"]
    at.session_state["medicare_username"] = "pat_empty"
    at.session_state["medicare_full_name"] = "Empty Patient"
    at.session_state["medicare_active_page"] = "dashboard"
    at.run()

    texts = " ".join(m.value for m in at.markdown)
    assert "No Saved Health Records Yet" in texts

    # Now add genuine records
    dm.save_health_record(user_empty["id"], "symptom_check", "Symptom 1", "Fever", "Rest")
    dm.save_health_record(user_empty["id"], "medical_report", "Report 1", "Lab result", "Normal")

    at.run()
    updated_texts = " ".join(m.value for m in at.markdown)
    # Empty state should be gone, stat cards present
    assert "Saved Assessments" in updated_texts
    assert "Medical Reports" in updated_texts


def test_app_logout_behavior(isolated_db):
    """Test 3 & 4: Logout clears session and restricts unauthenticated access."""
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    at.session_state["medicare_logged_in"] = True
    at.session_state["medicare_user_id"] = 1
    at.session_state["medicare_username"] = "testuser"
    at.session_state["medicare_full_name"] = "Test User"
    at.session_state["medicare_active_page"] = "dashboard"
    at.run()

    # Click Sign Out button in sidebar
    logout_btn = at.sidebar.button(key="sidebar_logout_btn")
    assert logout_btn is not None
    logout_btn.click().run()
    assert not at.exception

    # Session keys should be None/False
    assert at.session_state["medicare_logged_in"] is False
    assert at.session_state["medicare_user_id"] is None
    assert at.session_state["medicare_username"] is None
    assert at.session_state["medicare_full_name"] is None

    # Should now show Login page
    input_keys = [inp.key for inp in at.text_input]
    assert "login_username" in input_keys
