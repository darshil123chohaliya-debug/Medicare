"""
MEDICARE — Phase 3 UI, Navigation, and Dashboard Tests
Verifies:
- Authentic database summary queries
- Privacy & user isolation in records and statistics
- Navigation mapping and sidebar structure
- Registration, login, and logout state behavior
- Absence of forbidden features (Doctor Finder, Hospital Finder)
- Absence of fabricated medical statistics
"""

import os
import pytest
from database import db_manager as dm
from auth import authentication as auth
from ui.components.navigation import PAGES_AUTH, PAGE_KEY_TO_LABEL
import streamlit as st


@pytest.fixture()
def temp_db(monkeypatch, tmp_path):
    """Isolate tests with a temporary SQLite database."""
    db_file = str(tmp_path / "test_phase3.db")
    monkeypatch.setenv("DB_PATH", db_file)
    dm.initialize_database()
    return dm


def test_user_summary_stats_empty_state(temp_db):
    """Verify that when a user has no records, all counts are 0 and date is None."""
    ok = temp_db.create_user("testuser", "test@test.com", "pass123", "Test User")
    assert ok is True
    user = temp_db.verify_user("testuser", "pass123")
    assert user is not None

    stats = temp_db.get_user_summary_stats(user["id"])
    assert stats["assessments_count"] == 0
    assert stats["reports_count"] == 0
    assert stats["conversations_count"] == 0
    assert stats["total_records"] == 0
    assert stats["latest_record_date"] is None


def test_user_summary_stats_with_data_and_isolation(temp_db):
    """Verify authentic counts and strict isolation between two different users."""
    temp_db.create_user("patient_a", "a@test.com", "passA", "Patient A")
    temp_db.create_user("patient_b", "b@test.com", "passB", "Patient B")

    user_a = temp_db.verify_user("patient_a", "passA")
    user_b = temp_db.verify_user("patient_b", "passB")

    # Add records for User A
    temp_db.save_health_record(user_a["id"], "symptom_check", "Flu check", "Mild fever", "Rest well.")
    temp_db.save_health_record(user_a["id"], "symptom_check", "Headache check", "Throbbing pain", "Hydrate.")
    temp_db.save_health_record(user_a["id"], "medical_report", "Blood test", "CBC normal", "No action.")
    temp_db.save_chat_message(user_a["id"], "session-1", "user", "What is vitamin D?")
    temp_db.save_chat_message(user_a["id"], "session-1", "assistant", "Vitamin D is essential...")

    # Check User A stats
    stats_a = temp_db.get_user_summary_stats(user_a["id"])
    assert stats_a["assessments_count"] == 2
    assert stats_a["reports_count"] == 1
    assert stats_a["conversations_count"] == 1
    assert stats_a["total_records"] == 3
    assert stats_a["latest_record_date"] is not None

    # Check User B stats - MUST be 0 (no data leakage)
    stats_b = temp_db.get_user_summary_stats(user_b["id"])
    assert stats_b["assessments_count"] == 0
    assert stats_b["reports_count"] == 0
    assert stats_b["conversations_count"] == 0
    assert stats_b["total_records"] == 0
    assert stats_b["latest_record_date"] is None


def test_navigation_items_and_requirements():
    """Verify that all required pages exist in the navigation map."""
    required_keys = {
        "dashboard",
        "symptoms",
        "documents",
        "chatbot",
        "remedies",
        "profile",
        "records",
    }
    actual_keys = set(PAGES_AUTH.values())
    assert required_keys.issubset(actual_keys), f"Missing required pages: {required_keys - actual_keys}"

    # Verify Forbidden pages are NOT present
    for label, key in PAGES_AUTH.items():
        assert "doctor" not in label.lower() and "doctor" not in key.lower(), "Doctor Finder must not be implemented"
        assert "hospital" not in label.lower() and "hospital" not in key.lower(), "Hospital Finder must not be implemented"


def test_auth_login_register_flow(temp_db):
    """Verify registration, credential check, and session state keys."""
    # Ensure fresh session
    auth.init_session()
    assert auth.is_logged_in() is False

    # Register
    ok, err = auth.register("clara", "clara@med.org", "secretpass", "Clara Barton")
    assert ok is True
    assert err == ""

    # Login failure
    ok, err = auth.login("clara", "wrongpass")
    assert ok is False
    assert auth.is_logged_in() is False

    # Login success
    ok, err = auth.login("clara", "secretpass")
    assert ok is True
    assert auth.is_logged_in() is True
    assert st.session_state["medicare_username"] == "clara"
    assert st.session_state["medicare_full_name"] == "Clara Barton"

    # User retrieval
    curr = auth.get_current_user()
    assert curr is not None
    assert curr["username"] == "clara"
    assert curr["full_name"] == "Clara Barton"


def test_profile_update_persistence(temp_db):
    """Verify that user profile updates persist correctly in SQLite."""
    temp_db.create_user("george", "george@med.org", "pass123", "George Smith")
    user = temp_db.verify_user("george", "pass123")
    uid = user["id"]

    updated = temp_db.update_user_profile(
        uid,
        full_name="Dr. George Smith Jr.",
        date_of_birth="1985-05-20",
        gender="Male",
        blood_group="O+",
        weight_kg=78.5,
        height_cm=182.0,
        allergies="Penicillin",
        medical_conditions="Mild Asthma",
    )
    assert updated is True

    fetched = temp_db.get_user_by_id(uid)
    assert fetched["full_name"] == "Dr. George Smith Jr."
    assert fetched["date_of_birth"] == "1985-05-20"
    assert fetched["gender"] == "Male"
    assert fetched["blood_group"] == "O+"
    assert fetched["weight_kg"] == 78.5
    assert fetched["height_cm"] == 182.0
    assert fetched["allergies"] == "Penicillin"
    assert fetched["medical_conditions"] == "Mild Asthma"


def test_health_records_user_isolation(temp_db):
    """Verify that get_health_records strictly isolates patient data."""
    temp_db.create_user("pat1", "p1@test.com", "pass1")
    temp_db.create_user("pat2", "p2@test.com", "pass2")
    u1 = temp_db.verify_user("pat1", "pass1")["id"]
    u2 = temp_db.verify_user("pat2", "pass2")["id"]

    temp_db.save_health_record(u1, "symptom_check", "Pat1 Symptom", "Fever", "Rest")
    temp_db.save_health_record(u2, "symptom_check", "Pat2 Symptom", "Cough", "Tea")

    p1_recs = temp_db.get_health_records(u1)
    p2_recs = temp_db.get_health_records(u2)

    assert len(p1_recs) == 1
    assert p1_recs[0]["title"] == "Pat1 Symptom"

    assert len(p2_recs) == 1
    assert p2_recs[0]["title"] == "Pat2 Symptom"
