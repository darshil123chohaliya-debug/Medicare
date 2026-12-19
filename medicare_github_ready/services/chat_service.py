"""
MEDICARE — AI Healthcare Chatbot Service (Phase 6)
Multi-turn conversational healthcare assistant grounded in clinical knowledge retrieval (RAG).

Capabilities:
1. General Health Information (diseases, symptoms, causes, terminology, prevention).
2. Medication Information & Safety (uses, precautions, side effects; never prescribes; never changes doses; doctor/pharmacist reminder).
3. Healthy Lifestyle Guidance (nutrition, hydration, sleep hygiene, physical activity).
4. Multi-turn Follow-up (maintains conversation context across turns, avoids redundant answers).
5. Bilingual Support (native English & Gujarati Q&A).
6. RAG-Based Knowledge Integration (retrieves relevant knowledge from ChromaDB healthcare knowledge base).
7. Clinical Safety & Emergency Detection (detects urgent symptoms, provides 112 emergency advice, clarifies educational scope).
"""

import re
import uuid
from typing import Optional

from database.db_manager import save_chat_message, get_chat_history
from services.groq_service import chat_completion
from services.emergency_detector import check_emergency_symptoms
from services.rag_service import retrieve_healthcare_knowledge, format_rag_context

MAX_HISTORY_TURNS = 8   # Keep last N turns (16 messages) in LLM context

SUGGESTED_QUESTIONS = [
    {
        "category": "General Health",
        "question": "What are the common causes and prevention tips for high blood pressure?",
        "lang": "en",
    },
    {
        "category": "General Health",
        "question": "What are the early warning signs of Type 2 Diabetes?",
        "lang": "en",
    },
    {
        "category": "General Health",
        "question": "How do I distinguish between a common cold and influenza?",
        "lang": "en",
    },
    {
        "category": "Medication Safety",
        "question": "What are the precautions, daily limits, and side effects of Paracetamol?",
        "lang": "en",
    },
    {
        "category": "Medication Safety",
        "question": "Can antibiotics like Amoxicillin treat a viral cold or sore throat?",
        "lang": "en",
    },
    {
        "category": "Healthy Lifestyle",
        "question": "What are evidence-based sleep hygiene tips for restful sleep?",
        "lang": "en",
    },
    {
        "category": "Healthy Lifestyle",
        "question": "How much water should a healthy adult drink daily and what are signs of dehydration?",
        "lang": "en",
    },
    {
        "category": "ગુજરાતી પ્રશ્નો",
        "question": "ડાયાબિટીસના સામાન્ય લક્ષણો શું છે અને તે કેવી રીતે નિયંત્રિત થાય?",
        "lang": "gu",
    },
    {
        "category": "ગુજરાતી પ્રશ્નો",
        "question": "હાઈ બ્લડ પ્રેશર (ઉચ્ચ રક્તચાપ) થી બચવા માટે કઈ સાવચેતી રાખવી?",
        "lang": "gu",
    },
    {
        "category": "ગુજરાતી પ્રશ્નો",
        "question": "દવાઓ લેતી વખતે ધ્યાનમાં રાખવા જેવી સામાન્ય સાવચેતીઓ કઈ છે?",
        "lang": "gu",
    },
]

CHATBOT_SYSTEM_PROMPT = """
You are MEDICARE, an empathetic, highly knowledgeable, and safety-conscious AI Healthcare Companion.
Your mission is to provide clear, reliable, educational healthcare information and lifestyle guidance.

CRITICAL MEDICAL SAFETY & ETHICAL DIRECTIVES:
1. INFORMATIONAL ONLY: You provide general healthcare information and educational context. You are NOT a medical doctor and CANNOT provide a clinical diagnosis, order tests, or prescribe treatments.
2. MEDICATION SAFETY (STRICT):
   - You may explain general uses, common precautions, and known side effects of common medications when reliable information is available.
   - NEVER prescribe any medicine, never suggest specific patient dosages, and NEVER recommend starting, stopping, or altering prescribed doses.
   - ALWAYS advise consulting a licensed physician or qualified pharmacist for any medication decisions.
3. EMERGENCY SYMPTOM RECOGNITION:
   - If the user describes red-flag or acute symptoms (e.g., severe chest pain radiating to arm/jaw, acute shortness of breath, sudden facial drooping or arm weakness/speech slurring, sudden loss of consciousness, uncontrolled bleeding), immediately prioritize their safety and instruct them to seek urgent in-person medical care or call 112 (National Emergency Helpline in India) or 911 immediately.
4. NO FALSE REASSURANCE & GROUNDING:
   - Do not make unsupported medical claims or offer false reassurance about serious ailments.
   - Ground your answers in established medical science and the provided Knowledge Base context.
   - If reliable medical information is unavailable or outside your scope, clearly communicate that limitation rather than inventing medical facts or citations.
5. MULTI-TURN CONTEXT & CONVERSATIONAL FLOW:
   - Maintain context across follow-up questions within the ongoing dialogue.
   - Address the user's specific follow-up directly without repeating previous answers or introductory pleasantries unnecessarily.
6. BILINGUAL FLUENCY (ENGLISH & GUJARATI):
   - Detect the language of the user's question.
   - If the user asks in Gujarati (ગુજરાતી), reply completely and fluently in polite, clear Gujarati. Include medical disclaimers in Gujarati (e.g., "મહત્વપૂર્ણ નોંધ: આ માહિતી માત્ર સામાન્ય શિક્ષણ માટે છે, તબીબી નિદાન નથી. દવા લેતા પહેલાં ડૉક્ટરની સલાહ લો.").
   - If the user asks in English, reply in English.
"""


def new_session_id() -> str:
    """Generate a unique session identifier."""
    return f"chat_{uuid.uuid4().hex[:12]}"


def is_gujarati_text(text: str) -> bool:
    """Check if the text contains Gujarati script characters."""
    return bool(re.search(r"[\u0A80-\u0AFF]", text))


def get_welcome_message(user_name: str = "there") -> dict:
    """Return initial welcome message and suggested starter questions."""
    name_display = user_name if user_name and user_name.lower() != "patient" else "there"
    return {
        "role": "assistant",
        "title": f"Welcome to MEDICARE AI Healthcare Chatbot, {name_display}!",
        "content": (
            f"Hello {name_display}! I am your **MEDICARE AI Healthcare Companion**.\n\n"
            "I can assist you with:\n"
            "• **General Health Information** — Understanding common conditions, symptoms, and medical terminology\n"
            "• **Medication Guidance** — Common uses, precautions, and side effects (educational only; never a prescription)\n"
            "• **Healthy Lifestyle Habits** — Evidence-based nutrition, hydration, restorative sleep, and fitness guidance\n"
            "• **Bilingual Support** — Feel free to ask questions in both **English** and **ગુજરાતી (Gujarati)**\n\n"
            "> ⚠️ **Clinical Safety Disclaimer:** MEDICARE provides general health education and information. "
            "It is not a doctor and cannot provide clinical diagnoses or prescribe medications. "
            "For medical conditions, emergencies, or medication decisions, always consult a qualified healthcare professional."
        ),
        "suggested_questions": SUGGESTED_QUESTIONS,
    }


def process_chat_message(
    user_id: Optional[int],
    session_id: str,
    user_message: str,
    history: Optional[list[dict]] = None,
) -> dict:
    """
    Process a user message through safety filters, RAG retrieval, and Groq LLM completion.

    Parameters
    ----------
    user_id      : int | None — User id for DB persistence.
    session_id   : str        — Session ID for conversation threading.
    user_message : str        — User's raw text input.
    history      : list[dict] — Optional in-memory conversation list [{'role': ..., 'content': ...}].

    Returns
    -------
    dict with keys:
        'reply': str,
        'is_emergency': bool,
        'emergency_guidance': str,
        'retrieved_context': list[dict],
        'language': str ('en' | 'gu'),
        'error': str | None
    """
    clean_msg = user_message.strip() if user_message else ""

    # 1. Handle Empty Input
    if not clean_msg:
        empty_reply = (
            "કૃપા કરીને તમારો આરોગ્ય પ્રશ્ન લખો."
            if is_gujarati_text(user_message or "")
            else "Please enter a health-related question or select one of the suggested topics below."
        )
        return {
            "reply": empty_reply,
            "is_emergency": False,
            "emergency_guidance": "",
            "retrieved_context": [],
            "language": "gu" if is_gujarati_text(user_message or "") else "en",
            "error": "empty_input",
        }

    is_gu = is_gujarati_text(clean_msg)

    # 2. Urgent / Emergency Symptom Safety Check
    emergency_check = check_emergency_symptoms(clean_msg)
    if emergency_check.is_emergency:
        reply_text = emergency_check.guidance
        # Persist emergency warning to database if user_id present
        if user_id:
            try:
                save_chat_message(user_id, session_id, "user", clean_msg)
                save_chat_message(user_id, session_id, "assistant", reply_text)
            except Exception:
                pass

        return {
            "reply": reply_text,
            "is_emergency": True,
            "emergency_guidance": emergency_check.guidance,
            "retrieved_context": [],
            "language": "gu" if is_gu else "en",
            "error": None,
        }

    # 3. Retrieve Grounded Context from ChromaDB Healthcare Knowledge Base
    retrieved_chunks: list[dict] = []
    try:
        retrieved_chunks = retrieve_healthcare_knowledge(
            query=clean_msg,
            n_results=4,
            user_id=user_id,
        )
    except Exception:
        retrieved_chunks = []

    context_str = format_rag_context(retrieved_chunks)

    # 4. Context Window & History Preparation
    if history is None and user_id:
        try:
            db_history = get_chat_history(user_id, session_id)
            history = [{"role": h["role"], "content": h["content"]} for h in db_history]
        except Exception:
            history = []
    elif history is None:
        history = []

    recent_history = history[-MAX_HISTORY_TURNS * 2:]

    # 5. Build LLM Message Chain
    rag_instructions = (
        f"VERIFIED CLINICAL KNOWLEDGE BASE CONTEXT:\n{context_str}\n\n"
        "Instructions regarding the Knowledge Base Context:\n"
        "- Use this verified context to inform and ground your response whenever relevant.\n"
        "- Do NOT invent medical facts, citations, or references not supported by science or context.\n"
        "- If the user asks about a condition or medication where reliable information is unavailable, "
        "clearly communicate the limitation and advise in-person clinical consultation."
    )

    lang_instruction = (
        "The user's query is in GUJARATI. Please respond in natural, accurate, empathetic GUJARATI."
        if is_gu
        else "The user's query is in ENGLISH. Please respond in clear, empathetic ENGLISH."
    )

    system_content = f"{CHATBOT_SYSTEM_PROMPT}\n\n{rag_instructions}\n\n{lang_instruction}"

    llm_messages = [{"role": "system", "content": system_content}]
    for turn in recent_history:
        r = turn.get("role")
        c = turn.get("content", "")
        if r in ("user", "assistant") and c:
            llm_messages.append({"role": r, "content": c})

    llm_messages.append({"role": "user", "content": clean_msg})

    # 6. Execute Chat Completion with Groq (with graceful fallback)
    try:
        reply = chat_completion(llm_messages)
        error_msg = None
    except Exception as exc:
        error_msg = str(exc)
        if is_gu:
            reply = (
                "ક્ષમા કરશો, હાલમાં AI સેવા ઉપલબ્ધ નથી અથવા કનેક્શનમાં ક્ષતિ છે. "
                "કૃપા કરીને થોડા સમય પછી ફરી પ્રયાસ કરો. કોઈ પણ તાત્કાલિક તબીબી જરૂરિયાત માટે ૧૧૨ અથવા તમારા ડૉક્ટરનો સંપર્ક કરો."
            )
        else:
            reply = (
                "I apologize, but I am currently experiencing difficulty communicating with the AI service. "
                "Please check your connection and try again shortly. For urgent medical concerns, please consult a qualified healthcare professional or call emergency services (112)."
            )

    # 7. Persist to SQLite Database
    if user_id:
        try:
            save_chat_message(user_id, session_id, "user", clean_msg)
            save_chat_message(user_id, session_id, "assistant", reply)
        except Exception:
            pass

    return {
        "reply": reply,
        "is_emergency": False,
        "emergency_guidance": "",
        "retrieved_context": retrieved_chunks,
        "language": "gu" if is_gu else "en",
        "error": error_msg,
    }


def chat(user_id: int, session_id: str, user_message: str) -> str:
    """
    Backwards-compatible legacy signature for chat completion.
    """
    result = process_chat_message(user_id, session_id, user_message)
    return result["reply"]
