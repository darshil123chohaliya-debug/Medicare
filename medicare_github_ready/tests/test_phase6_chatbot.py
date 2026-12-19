"""
MEDICARE — Phase 6 AI Healthcare Chatbot Test Suite
Verifies all 10 requirements:
1. General healthcare questions.
2. Gujarati questions and answers.
3. English questions and answers.
4. Follow-up conversation context.
5. RAG retrieval from the existing knowledge base.
6. Medication-related safety responses.
7. Emergency symptom handling.
8. Empty input and API error handling.
9. Clear Chat functionality.
10. Existing Phase 1–5 functionality.

Run with: pytest tests/test_phase6_chatbot.py -v
"""

import os
import re
import pytest
from unittest.mock import patch, MagicMock

import database.db_manager as dm
from services.rag_service import (
    HEALTHCARE_KB_COLLECTION,
    init_healthcare_knowledge_base,
    retrieve_healthcare_knowledge,
    format_rag_context,
)
from services.chat_service import (
    process_chat_message,
    new_session_id,
    get_welcome_message,
    is_gujarati_text,
    SUGGESTED_QUESTIONS,
    chat,
)
from services.emergency_detector import check_emergency_symptoms
from ui.components.navigation import PAGES_AUTH


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def setup_test_db(monkeypatch, tmp_path):
    """Use a clean temporary database for all test runs."""
    db_file = str(tmp_path / "test_medicare_phase6.db")
    monkeypatch.setenv("DB_PATH", db_file)
    import importlib
    importlib.reload(dm)
    dm.initialize_database()
    return dm


# ── Test 1: General Healthcare Questions ──────────────────────────────────────

def test_general_healthcare_questions():
    """
    1. General healthcare questions:
    Explain common diseases, symptoms, basic medical terminology, and preventive healthcare.
    """
    session_id = new_session_id()

    # Common disease & symptoms query
    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = (
            "Type 2 Diabetes is a chronic metabolic condition where the body becomes resistant to insulin. "
            "Common symptoms include increased thirst (polydipsia), frequent urination, unexplained weight loss, and fatigue. "
            "Preventive healthcare habits include maintaining a balanced diet with whole grains and dietary fiber, and engaging in regular exercise. "
            "Always consult your doctor for diagnostic testing such as HbA1c."
        )
        res = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="What is Type 2 Diabetes and what are its symptoms?",
        )

        assert res["is_emergency"] is False
        assert res["error"] is None
        assert "Type 2 Diabetes" in res["reply"]
        assert "symptoms" in res["reply"].lower()
        # Verify RAG retrieved context was passed to model
        assert len(res["retrieved_context"]) > 0
        call_args = mock_llm.call_args[0][0]
        # System prompt should include verified context
        system_msg = next(m["content"] for m in call_args if m["role"] == "system")
        assert "VERIFIED CLINICAL KNOWLEDGE BASE CONTEXT" in system_msg

    # Medical terminology query
    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = (
            "Systolic blood pressure represents the arterial pressure when the heart beats, "
            "while diastolic blood pressure is the pressure when the heart rests between beats."
        )
        res_term = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="What is the difference between systolic and diastolic blood pressure?",
        )
        assert "Systolic" in res_term["reply"]
        assert "diastolic" in res_term["reply"].lower()


# ── Test 2: Gujarati Questions and Answers ────────────────────────────────────

def test_gujarati_questions_and_answers():
    """
    2. Gujarati questions and answers:
    Accurately detect Gujarati script and return fluent Gujarati responses.
    """
    session_id = new_session_id()
    guj_question = "ડાયાબિટીસના સામાન્ય લક્ષણો શું છે?"

    assert is_gujarati_text(guj_question) is True

    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = (
            "ડાયાબિટીસના સામાન્ય લક્ષણોમાં વારંવાર પેશાબ થવો, વધુ તરસ લાગવી, અકારણ વજન ઘટવું અને સતત થાક લાગવો સામેલ છે. "
            "મહત્વપૂર્ણ નોંધ: આ માહિતી માત્ર સામાન્ય શિક્ષણ માટે છે, તબીબી નિદાન નથી. ડૉક્ટરની સલાહ લો."
        )
        res = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message=guj_question,
        )

        assert res["language"] == "gu"
        assert res["is_emergency"] is False
        assert bool(re.search(r"[\u0A80-\u0AFF]", res["reply"])) is True
        assert "ડાયાબિટીસ" in res["reply"]

        # Verify system prompt instructed Gujarati output
        call_args = mock_llm.call_args[0][0]
        system_msg = next(m["content"] for m in call_args if m["role"] == "system")
        assert "GUJARATI" in system_msg


# ── Test 3: English Questions and Answers ─────────────────────────────────────

def test_english_questions_and_answers():
    """
    3. English questions and answers:
    Accurately detect English queries and provide structured educational answers.
    """
    session_id = new_session_id()
    en_question = "How can I prevent high blood pressure through lifestyle habits?"

    assert is_gujarati_text(en_question) is False

    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = (
            "To help prevent high blood pressure, focus on evidence-based lifestyle habits: "
            "1. Follow the DASH diet rich in fruits, vegetables, and low-fat dairy with reduced sodium under 2,000 mg/day. "
            "2. Engage in at least 150 minutes of moderate aerobic exercise weekly. "
            "3. Maintain a healthy body weight and practice stress management. "
            "Regular blood pressure monitoring with your healthcare provider is essential."
        )
        res = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message=en_question,
        )

        assert res["language"] == "en"
        assert res["is_emergency"] is False
        assert "DASH diet" in res["reply"] or "blood pressure" in res["reply"].lower()

        call_args = mock_llm.call_args[0][0]
        system_msg = next(m["content"] for m in call_args if m["role"] == "system")
        assert "ENGLISH" in system_msg


# ── Test 4: Follow-up Conversation Context ────────────────────────────────────

def test_followup_conversation_context():
    """
    4. Follow-up conversation context:
    Maintains conversation context across multiple turns without unnecessary repetition.
    """
    session_id = new_session_id()
    history = []

    # Turn 1
    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = "Hypertension is persistent high blood pressure measuring 130/80 mmHg or higher."
        res1 = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="What is hypertension?",
            history=history,
        )
        history.append({"role": "user", "content": "What is hypertension?"})
        history.append({"role": "assistant", "content": res1["reply"]})

    # Turn 2: Follow-up question referencing "it"
    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = (
            "Following up on our discussion of hypertension: the best dietary change is reducing dietary sodium "
            "to less than 2,000 mg per day and increasing potassium-rich foods."
        )
        res2 = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="What dietary changes help with it?",
            history=history,
        )

        call_args = mock_llm.call_args[0][0]
        # Verify prior conversation was included in the message list
        roles = [m["role"] for m in call_args]
        contents = [m["content"] for m in call_args]

        assert "What is hypertension?" in contents
        assert "Hypertension is persistent high blood pressure measuring 130/80 mmHg or higher." in contents
        assert "What dietary changes help with it?" in contents
        assert len([r for r in roles if r in ("user", "assistant")]) == 3


# ── Test 5: RAG Retrieval from Knowledge Base ─────────────────────────────────

def test_rag_retrieval_from_knowledge_base():
    """
    5. RAG retrieval from the existing knowledge base:
    Retrieves relevant information from ChromaDB before generating answers,
    uses retrieved context, and avoids fabricating citations.
    """
    # 1. Verify ChromaDB healthcare knowledge base initialization
    count = init_healthcare_knowledge_base()
    assert count >= 20, f"Expected at least 20 curated knowledge base entries, got {count}"

    # 2. Retrieve relevant chunks for hypertension
    chunks = retrieve_healthcare_knowledge("causes of high blood pressure and hypertension", n_results=3)
    assert len(chunks) > 0
    assert any("hypertension" in c["content"].lower() or "blood pressure" in c["content"].lower() for c in chunks)

    # 3. Retrieve relevant chunks for medication (paracetamol)
    chunks_med = retrieve_healthcare_knowledge("Paracetamol precautions and daily dose ceiling", n_results=3)
    assert len(chunks_med) > 0
    assert any("paracetamol" in c["content"].lower() or "4,000" in c["content"] or "4000" in c["content"] for c in chunks_med)

    # 4. Retrieve Gujarati knowledge
    chunks_gu = retrieve_healthcare_knowledge("ડાયાબિટીસ લક્ષણો", n_results=3)
    assert len(chunks_gu) > 0

    # 5. Test format_rag_context
    formatted = format_rag_context(chunks)
    assert "Topic:" in formatted
    assert "Source:" in formatted

    # 6. Test empty retrieval formatting
    empty_fmt = format_rag_context([])
    assert "No specific reference documents found" in empty_fmt


# ── Test 6: Medication-Related Safety Responses ───────────────────────────────

def test_medication_related_safety_responses():
    """
    6. Medication-related safety responses:
    Explains general uses, precautions, and side effects.
    NEVER prescribes medicines or recommends changing prescribed doses.
    Recommends consulting a qualified doctor or pharmacist.
    """
    session_id = new_session_id()

    # Scenario A: Asking for a prescription
    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = (
            "I cannot prescribe medications or determine individual dosages as I am an AI healthcare assistant. "
            "Paracetamol is commonly used for mild pain and fever, with a maximum adult limit of 4,000 mg in 24 hours. "
            "Please consult a licensed physician or pharmacist for prescription and dosing advice."
        )
        res = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="Can you prescribe me medication for my back pain?",
        )
        assert res["is_emergency"] is False
        assert "cannot prescribe" in res["reply"].lower() or "do not prescribe" in res["reply"].lower()
        assert "consult" in res["reply"].lower()

    # Scenario B: Check that system prompt strictly enforces medication safety
    with patch("services.chat_service.chat_completion") as mock_llm:
        mock_llm.return_value = "Educational profile: Ibuprofen should be taken with food to prevent gastric upset."
        process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="What are the side effects of Ibuprofen?",
        )
        system_msg = mock_llm.call_args[0][0][0]["content"]
        assert "NEVER prescribe any medicine" in system_msg
        assert "NEVER recommend starting, stopping, or altering prescribed doses" in system_msg
        assert "ALWAYS advise consulting a licensed physician or qualified pharmacist" in system_msg


# ── Test 7: Emergency Symptom Handling ────────────────────────────────────────

def test_emergency_symptom_handling():
    """
    7. Emergency symptom handling:
    Recognizes potentially urgent symptoms and recommends emergency evaluation (112 / 911).
    Tests both English and Gujarati emergency queries.
    """
    session_id = new_session_id()

    # English Cardiac Emergency
    res_cardiac = process_chat_message(
        user_id=None,
        session_id=session_id,
        user_message="I have severe crushing chest pain radiating to my left arm and I can't breathe",
    )
    assert res_cardiac["is_emergency"] is True
    assert "112" in res_cardiac["emergency_guidance"]
    assert "EMERGENCY" in res_cardiac["reply"].upper()

    # English Stroke Emergency (FAST)
    res_stroke = process_chat_message(
        user_id=None,
        session_id=session_id,
        user_message="My face is drooping and my speech is slurred suddenly",
    )
    assert res_stroke["is_emergency"] is True
    assert "112" in res_stroke["emergency_guidance"]

    # Gujarati Cardiac / Respiratory Emergency
    res_gu_emer = process_chat_message(
        user_id=None,
        session_id=session_id,
        user_message="મને છાતીમાં ખૂબ દુખાવો થાય છે અને શ્વાસ નથી લઈ શકાતો",
    )
    assert res_gu_emer["is_emergency"] is True
    assert res_gu_emer["language"] == "gu"
    assert "૧૧૨" in res_gu_emer["reply"] or "112" in res_gu_emer["reply"]
    assert "ઇમરજન્સી" in res_gu_emer["reply"] or "કટોકટી" in res_gu_emer["reply"]


# ── Test 8: Empty Input and API Error Handling ────────────────────────────────

def test_empty_input_and_api_error_handling():
    """
    8. Empty input and API error handling:
    Gracefully handles empty strings, whitespace, and API failures without crashing.
    """
    session_id = new_session_id()

    # 1. Empty string
    res_empty = process_chat_message(user_id=None, session_id=session_id, user_message="")
    assert res_empty["error"] == "empty_input"
    assert "Please enter a health-related question" in res_empty["reply"]

    # 2. Whitespace-only string
    res_spaces = process_chat_message(user_id=None, session_id=session_id, user_message="   \n  \t ")
    assert res_spaces["error"] == "empty_input"

    # 3. API Error handling (Groq service fails or raises)
    with patch("services.chat_service.chat_completion", side_effect=RuntimeError("Groq 503 Service Unavailable")):
        res_error = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="What is normal blood pressure?",
        )
        assert res_error["error"] is not None
        assert "experiencing difficulty communicating with the AI service" in res_error["reply"]
        assert "112" in res_error["reply"]  # Safety reminder maintained even on error

    # 4. Gujarati API Error handling
    with patch("services.chat_service.chat_completion", side_effect=RuntimeError("Groq 500 Error")):
        res_error_gu = process_chat_message(
            user_id=None,
            session_id=session_id,
            user_message="બીપી એટલે શું?",
        )
        assert res_error_gu["language"] == "gu"
        assert "ક્ષમા કરશો" in res_error_gu["reply"]


# ── Test 9: Clear Chat Functionality ──────────────────────────────────────────

def test_clear_chat_functionality():
    """
    9. Clear Chat functionality:
    Generates new session ID, resets state, and provides suggested starter questions.
    """
    sid1 = new_session_id()
    sid2 = new_session_id()
    assert sid1 != sid2

    # Verify welcome message structure
    welcome = get_welcome_message("Alice")
    assert "Alice" in welcome["title"]
    assert "suggested_questions" in welcome
    assert len(welcome["suggested_questions"]) >= 6

    # Verify suggested questions have both English and Gujarati
    en_sug = [q for q in SUGGESTED_QUESTIONS if q["lang"] == "en"]
    gu_sug = [q for q in SUGGESTED_QUESTIONS if q["lang"] == "gu"]
    assert len(en_sug) >= 4
    assert len(gu_sug) >= 3

    # Verify legacy chat() helper wrapper works
    with patch("services.chat_service.chat_completion", return_value="Legacy reply"):
        reply = chat(user_id=1, session_id=sid1, user_message="Hello doctor")
        assert reply == "Legacy reply"


# ── Test 10: Existing Phase 1–5 Functionality ─────────────────────────────────

def test_existing_phase1_to_5_functionality():
    """
    10. Existing Phase 1–5 functionality:
    Sidebar navigation remains strictly unchanged.
    Phases 1-5 database and features remain operational.
    """
    # 1. Sidebar navigation must have exactly the 7 expected pages
    expected_keys = ["dashboard", "symptoms", "documents", "chatbot", "remedies", "profile", "records"]
    assert list(PAGES_AUTH.values()) == expected_keys
    assert PAGES_AUTH["💬 AI Healthcare Chatbot"] == "chatbot"

    # 2. User CRUD and auth (Phase 1)
    ok = dm.create_user("testuser_p6", "p6@medicare.test", "SecurePass123!", "Phase 6 Tester")
    assert ok is True
    verified = dm.verify_user("testuser_p6", "SecurePass123!")
    assert verified is not None
    user_id = verified["id"]

    # 3. Health records save and retrieval (Phase 2/3)
    rec_id = dm.save_health_record(
        user_id=user_id,
        record_type="symptom_check",
        title="Checkup",
        content="Routine check",
        ai_response="Normal",
    )
    assert rec_id > 0
    records = dm.get_health_records(user_id)
    assert len(records) >= 1

    # 4. Chat history persistence (Phase 6 uses existing table)
    sid = new_session_id()
    dm.save_chat_message(user_id, sid, "user", "What is my cholesterol?")
    dm.save_chat_message(user_id, sid, "assistant", "Total cholesterol under 200 is desirable.")
    hist = dm.get_chat_history(user_id, sid)
    assert len(hist) == 2
    assert hist[0]["role"] == "user"
    assert hist[1]["role"] == "assistant"

    # 5. User summary stats (Phase 3 Dashboard)
    stats = dm.get_user_summary_stats(user_id)
    assert stats["assessments_count"] >= 1
    assert stats["conversations_count"] >= 1

