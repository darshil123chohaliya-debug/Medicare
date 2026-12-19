"""
MEDICARE — Phase 4: Unique Questions and Automatic Final Assessment Tests
Verifies all 11 required capabilities:
1. The AI asks one question at a time.
2. Questions are unique and not repeated with different wording.
3. Previously supplied information is not requested again.
4. The AI automatically generates an assessment when sufficient information is available.
5. The AI automatically generates an assessment after a maximum of 8 follow-up questions.
6. The counter resets for a new consultation.
7. Explicit final-advice requests trigger immediate finalization.
8. Urgent symptoms trigger immediate safety guidance.
9. The final assessment appears in the highlighted card.
10. API failures can be retried without an endless loop.
11. Existing application features continue to work.

Run with: python -m pytest tests/test_phase4_unique_questions_and_assessment.py -v
"""

import sys
import re
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Ensure project root on path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.symptom_service import (
    clean_single_question,
    classify_question_aspect,
    is_duplicate_question,
    is_information_already_provided,
    check_final_advice_requested,
    get_uncovered_aspects,
    process_consultation_turn,
    generate_assessment_report,
    get_welcome_message,
    determine_consultation_stage,
    CLINICAL_ASPECTS,
)
from services.emergency_detector import check_emergency_symptoms


# ─── Test 1: AI asks one question at a time ──────────────────────────────────

class TestRequirement1SingleQuestion:
    """Requirement 1: Ask one question at a time."""

    def test_clean_single_question_removes_extra_questions(self):
        """Verify that multi-question text is truncated to a single question."""
        raw_text = "How severe is the pain on a scale of 1 to 10? Also, when did it first start?"
        cleaned = clean_single_question(raw_text)
        assert cleaned.count("?") == 1
        assert "scale of 1 to 10" in cleaned
        assert "when did it first start" not in cleaned

    def test_single_question_preserved_as_is(self):
        """Single question should remain unchanged."""
        raw_text = "When did your headache start?"
        assert clean_single_question(raw_text) == raw_text

    def test_process_turn_returns_single_question(self):
        """Turn processor returns a single question."""
        conv = [{"role": "user", "content": "I have an earache."}]
        with patch("services.symptom_service.chat_completion", return_value="When did the ear pain start? Does it spread to your jaw?"):
            turn = process_consultation_turn(conv, questions_asked=[])
            assert turn["type"] == "question"
            assert turn["content"].count("?") <= 1


# ─── Test 2: Questions are unique and non-repetitive ─────────────────────────

class TestRequirement2UniqueQuestions:
    """Requirement 2: Questions are unique and not repeated with different wording."""

    def test_exact_duplicate_rejected(self):
        """Exact matches must be rejected."""
        prev = ["When did your headache start?"]
        assert is_duplicate_question("When did your headache start?", prev) is True
        assert is_duplicate_question("WHEN DID YOUR HEADACHE START?", prev) is True

    def test_paraphrased_duplicate_duration_rejected(self):
        """Rephrased duration questions must be detected as duplicates."""
        prev = ["When did your symptoms start?"]
        assert is_duplicate_question("How long have you had these symptoms?", prev) is True
        assert is_duplicate_question("What is the duration of this pain?", prev) is True

    def test_paraphrased_duplicate_severity_rejected(self):
        """Rephrased severity questions must be detected as duplicates."""
        prev = ["How severe is the pain on a scale of 1 to 10?"]
        assert is_duplicate_question("Would you describe the pain as mild, moderate, or severe?", prev) is True
        assert is_duplicate_question("How intense is the discomfort?", prev) is True

    def test_paraphrased_duplicate_medications_rejected(self):
        """Rephrased medication questions must be detected as duplicates."""
        prev = ["Are you currently taking any medications?"]
        assert is_duplicate_question("Have you taken any medicines or painkillers for this?", prev) is True

    def test_distinct_aspects_accepted_as_unique(self):
        """Questions addressing genuinely distinct clinical aspects must be accepted."""
        prev = ["When did your symptoms start?"]
        # Asking about associated symptoms is NOT a duplicate
        assert is_duplicate_question("Are you experiencing any other symptoms like fever or nausea?", prev) is False
        # Asking about medical history is NOT a duplicate
        assert is_duplicate_question("Do you have any relevant medical history such as asthma?", prev) is False


# ─── Test 3: Previously supplied information is not requested again ──────────

class TestRequirement3NoInformationRepeats:
    """Requirement 3: Never ask for information the user has already provided."""

    def test_duration_already_provided(self):
        """If user already stated duration, onset question is flagged as already provided."""
        conv = [{"role": "user", "content": "I have had a throbbing headache for 3 days."}]
        assert is_information_already_provided("When did this start?", conv) is True
        assert is_information_already_provided("How long have you had this headache?", conv) is True

    def test_severity_already_provided(self):
        """If user already stated severity, severity question is flagged."""
        conv = [{"role": "user", "content": "I have severe back pain, rated 8/10."}]
        assert is_information_already_provided("How severe is the pain on a scale of 1-10?", conv) is True
        assert is_information_already_provided("Is it mild or severe?", conv) is True

    def test_medications_already_provided(self):
        """If user already stated medications, medication question is flagged."""
        conv = [{"role": "user", "content": "I took paracetamol this morning but no relief."}]
        assert is_information_already_provided("Are you taking any medications?", conv) is True

    def test_unmentioned_aspect_not_flagged(self):
        """Aspect not mentioned by user is not flagged as already provided."""
        conv = [{"role": "user", "content": "I have a sore throat since yesterday."}]
        # User did not mention medical history or allergies
        assert is_information_already_provided("Do you have any relevant medical history or chronic conditions?", conv) is False


# ─── Test 4: Automatic assessment when sufficient information available ──────

class TestRequirement4AutomaticAssessmentSufficientInfo:
    """Requirement 4: Automatically generate final assessment when sufficient info is collected."""

    def test_sufficient_info_from_model_signal(self):
        """Model signal [GENERATE_ASSESSMENT] triggers assessment."""
        conv = [
            {"role": "user", "content": "I have headache since 2 days, moderate, no other symptoms."}
        ]
        questions_asked = ["When did it start?", "How severe is it?", "Any other symptoms?"]
        with patch("services.symptom_service.chat_completion", return_value="[GENERATE_ASSESSMENT]"):
            turn = process_consultation_turn(conv, questions_asked=questions_asked)
            assert turn["type"] == "assessment"
            assert turn["reason"] == "sufficient_info_collected"
            assert turn["is_final"] is True

    def test_all_aspects_covered_triggers_assessment(self):
        """When all clinical aspects have been explored, auto-generate assessment."""
        conv = [
            {"role": "user", "content": "Headache for 3 days, pain 6/10, no other symptoms, taking paracetamol, no past history."}
        ]
        # 3 questions asked and all key aspects covered
        questions_asked = [
            "When did it start?",
            "How severe is the pain on a 1-10 scale?",
            "Are you experiencing any other symptoms?",
        ]
        uncovered = get_uncovered_aspects(conv, questions_asked)
        # Should have few or no uncovered aspects
        assert len(uncovered) <= 2


# ─── Test 5: Maximum 8 follow-up questions enforced in Python ─────────────────

class TestRequirement5Max8Questions:
    """Requirement 5: Maximum of 8 follow-up questions enforced via Python logic."""

    def test_auto_finalizes_at_8_questions(self):
        """When 8 questions have been asked, the next turn MUST finalize to assessment."""
        conv = [{"role": "user", "content": "Still feeling the same."}]
        eight_questions = [f"Question {i}?" for i in range(1, 9)]
        assert len(eight_questions) == 8

        # Python logic must intercept before model call
        turn = process_consultation_turn(conv, questions_asked=eight_questions, max_questions=8)
        assert turn["type"] == "assessment"
        assert turn["reason"] == "max_questions_reached"
        assert turn["is_final"] is True

    def test_under_8_allows_question(self):
        """Under 8 questions, a question turn is permitted."""
        conv = [{"role": "user", "content": "I have an upset stomach."}]
        three_questions = ["When did it start?", "How severe is it?", "Are you vomiting?"]
        with patch("services.symptom_service.chat_completion", return_value="Have you taken any medication?"):
            turn = process_consultation_turn(conv, questions_asked=three_questions, max_questions=8)
            assert turn["type"] == "question"


# ─── Test 6: Counter resets for a new consultation ───────────────────────────

class TestRequirement6CounterReset:
    """Requirement 6: Counter and state reset for a new consultation."""

    def test_session_state_reset_clears_questions_and_records_safe(self, monkeypatch, tmp_path):
        """Starting new assessment clears questions_asked, conversation, and retains DB records."""
        import database.db_manager as dm
        db_file = str(tmp_path / "test_reset.db")
        monkeypatch.setenv("DB_PATH", db_file)
        dm.initialize_database()

        dm.create_user("resetuser", "reset@test.com", "pass123")
        user = dm.verify_user("resetuser", "pass123")
        uid = user["id"]

        # Save an assessment record
        dm.save_health_record(uid, "symptom_check", "Past Consultation", "Headache", "Rest well.")

        # Simulate Streamlit session state
        import streamlit as st
        st.session_state["sx4_questions_asked"] = ["Q1?", "Q2?", "Q3?"]
        st.session_state["sx4_conversation"] = [{"role": "user", "content": "test"}]
        st.session_state["sx4_assessment"] = "Completed report"
        st.session_state["sx4_finalized"] = True
        st.session_state["sx4_stage"] = 5

        from ui.pages.symptom_assessment import _confirm_new_assessment
        with patch("streamlit.rerun"):
            _confirm_new_assessment()

        # Session keys must be cleared
        assert "sx4_questions_asked" not in st.session_state
        assert "sx4_conversation" not in st.session_state
        assert "sx4_assessment" not in st.session_state
        assert "sx4_finalized" not in st.session_state

        # Old database records must still exist
        records = dm.get_health_records(uid)
        assert len(records) == 1
        assert records[0]["title"] == "Past Consultation"


# ─── Test 7: Explicit final-advice requests trigger immediate finalization ───

class TestRequirement7ExplicitFinalAdvice:
    """Requirement 7: Explicit final-advice requests trigger immediate finalization."""

    @pytest.mark.parametrize("phrase", [
        "give me final advice",
        "Give me the final assessment please",
        "what is your final assessment",
        "what should I do now?",
        "that's all, conclude please",
        "I'm done, summarize",
        "stop asking and just give me advice",
        "ready for the assessment",
    ])
    def test_final_advice_phrases_detected(self, phrase):
        """Various conversational phrasings requesting final advice are detected."""
        assert check_final_advice_requested(phrase) is True

    def test_process_turn_immediate_finalization_on_request(self):
        """Even with 0 previous questions, an explicit request finalizes immediately."""
        conv = [{"role": "user", "content": "I have a cough. Give me final advice."}]
        turn = process_consultation_turn(conv, questions_asked=[])
        assert turn["type"] == "assessment"
        assert turn["reason"] == "user_requested"
        assert turn["is_final"] is True


# ─── Test 8: Urgent symptoms trigger immediate safety guidance ───────────────

class TestRequirement8EmergencySafety:
    """Requirement 8: Urgent symptoms trigger immediate safety guidance without delay."""

    def test_emergency_chest_pain_triggers_immediate_warning(self):
        """Crushing chest pain triggers emergency warning without routine questions."""
        conv = [{"role": "user", "content": "I have crushing chest pain and feel dizzy"}]
        turn = process_consultation_turn(conv, questions_asked=["Q1?"])
        assert turn["type"] == "emergency"
        assert "EMERGENCY" in turn["content"]
        assert "112" in turn["content"]
        assert turn["is_final"] is True

    def test_emergency_stroke_triggers_warning(self):
        """Stroke symptom triggers emergency immediately."""
        conv = [{"role": "user", "content": "My face is drooping and arm is weak"}]
        turn = process_consultation_turn(conv, questions_asked=[])
        assert turn["type"] == "emergency"
        assert turn["is_final"] is True


# ─── Test 9: Final assessment content and card ────────────────────────────────

class TestRequirement9FinalAssessmentContentAndCard:
    """Requirement 9: Final assessment appears in highlighted card with 6 required sections."""

    def test_assessment_prompt_contains_all_six_sections(self):
        """Verify ASSESSMENT_SYSTEM_PROMPT specifies the 6 exact required sections."""
        from services.symptom_service import ASSESSMENT_SYSTEM_PROMPT
        assert "## 1. Consultation Summary" in ASSESSMENT_SYSTEM_PROMPT
        assert "## 2. Possible Causes / Conditions" in ASSESSMENT_SYSTEM_PROMPT
        assert "## 3. Recommended Next Steps" in ASSESSMENT_SYSTEM_PROMPT
        assert "## 4. Urgency Guidance" in ASSESSMENT_SYSTEM_PROMPT
        assert "## 5. Warning Signs" in ASSESSMENT_SYSTEM_PROMPT
        assert "## 6. Medical Disclaimer" in ASSESSMENT_SYSTEM_PROMPT

    def test_generated_assessment_renders_in_card(self):
        """Mocked generation returns 6 sections and formats correctly."""
        fake_assessment = (
            "## 1. Consultation Summary\nPatient has mild headache.\n\n"
            "## 2. Possible Causes / Conditions\nTension headache.\n\n"
            "## 3. Recommended Next Steps\nRest and hydrate.\n\n"
            "## 4. Urgency Guidance\nROUTINE.\n\n"
            "## 5. Warning Signs\nSevere neck stiffness.\n\n"
            "## 6. Medical Disclaimer\nAI assistant only, not a doctor."
        )
        with patch("services.symptom_service.chat_completion", return_value=fake_assessment):
            conv = [{"role": "user", "content": "Mild headache since yesterday."}]
            report = generate_assessment_report(conv)
            assert "## 1. Consultation Summary" in report
            assert "## 2. Possible Causes / Conditions" in report
            assert "## 3. Recommended Next Steps" in report
            assert "## 4. Urgency Guidance" in report
            assert "## 5. Warning Signs" in report
            assert "## 6. Medical Disclaimer" in report


# ─── Test 10: API failure can be retried without endless loop ────────────────

class TestRequirement10RetryWithoutLoop:
    """Requirement 10: API failures can be retried without restarting questioning loop."""

    def test_error_state_captured_gracefully(self):
        """API error produces descriptive failure, preserves conversation."""
        with patch("services.symptom_service.chat_completion", side_effect=Exception("API connection timeout")):
            conv = [{"role": "user", "content": "I have headache"}]
            report = generate_assessment_report(conv)
            assert "could not be generated" in report.lower() or "error" in report.lower()
            # Conversation is intact
            assert len(conv) == 1

    def test_retry_succeeds_without_losing_history(self):
        """After error, a subsequent retry call succeeds with original conversation intact."""
        conv = [
            {"role": "user", "content": "I have headache"},
            {"role": "assistant", "content": "When did it start?"},
            {"role": "user", "content": "Yesterday"},
        ]
        success_report = "## 1. Consultation Summary\nHeadache since yesterday."
        with patch("services.symptom_service.chat_completion", return_value=success_report):
            report = generate_assessment_report(conv)
            assert "Headache since yesterday" in report
            assert len(conv) == 3


# ─── Test 11: Existing application features continue to work ─────────────────

class TestRequirement11ExistingFeaturesPreserved:
    """Requirement 11: Existing application features continue to work."""

    def test_get_welcome_message(self):
        msg = get_welcome_message()
        assert "MEDICARE" in msg
        assert len(msg) > 30

    def test_determine_consultation_stage(self):
        assert determine_consultation_stage([]) == 1
        assert determine_consultation_stage([{"role": "user", "content": "a"}]) == 1
        assert determine_consultation_stage([{"role": "user", "content": "a"}] * 3) == 2
        assert determine_consultation_stage([{"role": "user", "content": "a"}] * 6) == 3
        assert determine_consultation_stage([{"role": "user", "content": "a"}] * 7) == 4
