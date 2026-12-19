"""
MEDICARE — Symptom Assessment Service (Phase 4)
Implements a multi-turn, adaptive, doctor-style medical consultation engine.
Each conversation turn uses the full prior context to determine the next
clinically relevant question. Includes structured symptom summary extraction
and cautious assessment report generation.

CLINICAL DISCLAIMER:
AI-generated guidance does not replace a qualified healthcare professional.
This system cannot diagnose conditions or provide definitive medical advice.
"""

import json
import re
from typing import Optional
from services.groq_service import chat_completion


# ─── Clinical Aspects & Keywords ──────────────────────────────────────────────

CLINICAL_ASPECTS = [
    "onset_and_duration",
    "severity_and_progression",
    "associated_symptoms",
    "relevant_medical_history",
    "current_medications_or_allergies",
    "warning_signs_and_risk_factors",
]

ASPECT_DISPLAY_NAMES = {
    "onset_and_duration": "Symptom Onset and Duration",
    "severity_and_progression": "Severity and Progression",
    "associated_symptoms": "Associated Symptoms",
    "relevant_medical_history": "Relevant Medical History",
    "current_medications_or_allergies": "Current Medications or Allergies",
    "warning_signs_and_risk_factors": "Warning Signs and Risk Factors",
}

ASPECT_KEYWORDS = {
    "onset_and_duration": [
        "when", "start", "started", "how long", "duration", "days", "hours",
        "weeks", "months", "begin", "began", "since when", "timeline", "yesterday", "sudden"
    ],
    "severity_and_progression": [
        "severity", "severe", "scale", "1 to 10", "1-10", "rate", "mild", "moderate",
        "intense", "intensity", "how bad", "pain level", "worse", "better", "progress",
        "getting worse", "constant", "come and go"
    ],
    "associated_symptoms": [
        "associated", "other symptom", "along with", "also feel", "fever", "nausea",
        "vomit", "dizz", "chills", "fatigue", "shortness of breath", "cough", "headache",
        "any other", "else"
    ],
    "relevant_medical_history": [
        "medical history", "past medical", "history of", "diagnosed", "chronic",
        "condition", "asthma", "diabetes", "blood pressure", "hypertension", "pre-existing",
        "had this before", "prior"
    ],
    "current_medications_or_allergies": [
        "medication", "medicine", "taking", "taken", "painkiller", "treatment",
        "remedy", "allerg", "drugs", "prescription", "supplement"
    ],
    "warning_signs_and_risk_factors": [
        "warning sign", "red flag", "risk", "smoking", "tobacco", "alcohol",
        "pregnant", "pregnancy", "travel", "family history", "emergency", "chest pain",
        "breath"
    ],
}


# ─── System Prompts ──────────────────────────────────────────────────────────

INTAKE_SYSTEM_PROMPT = """You are MEDICARE's AI Health Assistant — an empathetic, adaptive medical intake assistant.
Your goal is to conduct a natural, doctor-style intake conversation to understand the user's health concern.

RULES:
1. Read the FULL conversation history before responding.
2. Ask EXACTLY ONE focused, unique follow-up question at a time. Never ask multiple questions at once.
3. Adapt your question to genuinely missing information. Prioritize:
   - Symptom onset and duration
   - Severity and progression
   - Associated symptoms
   - Relevant medical history
   - Current medications or allergies
   - Warning signs and risk factors
4. NEVER repeat a question that has already been asked or answered, even with different phrasing or wording.
5. NEVER ask for information the patient has already provided.
6. Use simple, empathetic, and clear language.
7. Do NOT attempt to diagnose or prescribe. Do NOT claim to be a doctor.
8. If the user reports potentially serious symptoms, acknowledge concern and urge medical evaluation.
9. Keep responses concise (1-3 sentences total including the single question). Avoid long preamble."""

SUMMARY_EXTRACTION_SYSTEM_PROMPT = """You are a structured medical data extractor.
Given a patient consultation conversation, extract a JSON summary with these exact keys:
{
  "main_complaint": "...",
  "reported_symptoms": ["...", "..."],
  "duration": "...",
  "severity": "...",
  "associated_symptoms": ["...", "..."],
  "relevant_context": "...",
  "information_still_needed": ["...", "..."],
  "current_next_steps": "..."
}

Rules:
- Only include information the user explicitly stated or confirmed.
- Use null for unknown fields. Use empty arrays [] if none reported.
- Do NOT infer, fabricate, or add information not in the conversation.
- "severity" must only reflect what the user described (e.g. "mild", "moderate", "severe", "user said 7/10").
- "information_still_needed" = questions that are relevant but not yet answered.
- Return ONLY valid JSON, no other text."""

ASSESSMENT_SYSTEM_PROMPT = """You are MEDICARE's AI Health Assistant generating a cautious, structured final health assessment.

CLINICAL RULES:
1. Base the assessment SOLELY on what was explicitly reported by the user in this consultation. Never invent, assume, or fabricate symptoms, clinical findings, lab tests, vital signs, or measurements.
2. Clearly distinguish possible explanations from confirmed diagnoses. Label potential conditions as possible causes/considerations, NEVER confirmed diagnoses.
3. NEVER prescribe medications, specific dosages, or medical treatments.
4. NEVER advise the user to stop or alter any prescribed treatment they are currently taking.
5. If the user provided very limited information, explicitly acknowledge this limitation and provide cautious, general educational guidance with clear limitations instead of continuing indefinitely.
6. Always include explicit urgency guidance (e.g., Routine, Urgent, or Emergency with timeframes).
7. Always include specific red flag warning signs that require emergency care.
8. Always include a prominent medical disclaimer.

You MUST structure the assessment with these EXACT section titles:

## 1. Consultation Summary
[Summarize the primary concern/main complaint, reported symptoms, timeline, and contextual factors. If limited information was provided, clearly state the limitations and assumptions.]

## 2. Possible Causes / Conditions
[List 2 to 4 plausible possibilities that could explain the symptoms. Clearly state that these are possibilities to discuss with a doctor, NOT confirmed diagnoses.]

## 3. Recommended Next Steps
[Clear, actionable guidance appropriate to the severity: consulting a physician, symptom tracking, and safe non-medicinal comfort measures.]

## 4. Urgency Guidance
[Clear classification:
- ROUTINE: Non-urgent, schedule an appointment with a primary care provider if symptoms persist.
- URGENT: Seek medical evaluation within 24-48 hours.
- EMERGENCY: Seek immediate emergency medical care if acute symptoms arise.
Explain the clinical rationale for the recommended urgency level.]

## 5. Warning Signs
[Bullet list of red flags and severe symptoms that require immediate emergency evaluation.]

## 6. Medical Disclaimer
*IMPORTANT: This assessment was generated by an AI assistant for informational and educational purposes only. It does not constitute a medical diagnosis, clinical judgment, or treatment plan. MEDICARE cannot prescribe medication or advise stopping prescribed treatments. Always consult a qualified physician or healthcare provider for diagnosis and medical care. In an emergency, call 112 (India) or your local emergency number immediately.*"""


# ─── Helper Functions: Question Classification & Deduplication ───────────────

def classify_question_aspect(question: str) -> str:
    """Classify which clinical aspect a question addresses."""
    if not question:
        return "general"
    lowered = question.lower()
    scores = {}
    for aspect, kws in ASPECT_KEYWORDS.items():
        score = sum(1 for kw in kws if re.search(r"\b" + re.escape(kw), lowered))
        if score > 0:
            scores[aspect] = score
    if not scores:
        return "general"
    return max(scores, key=scores.get)


def is_duplicate_question(candidate: str, previous_questions: list[str]) -> bool:
    """
    Check whether candidate question is an exact or paraphrased duplicate of any previously asked question.
    Rejects exact matches, high token Jaccard overlap, and same-aspect redundant questions.
    """
    if not candidate or not previous_questions:
        return False

    cand_norm = re.sub(r"[^\w\s]", "", candidate.strip().lower())
    stopwords = {
        "what", "is", "your", "the", "a", "an", "and", "or", "do", "you", "have", "can",
        "tell", "me", "about", "are", "there", "any", "how", "often", "to", "for", "in",
        "of", "with", "this", "that", "it", "my", "i", "be", "been", "would", "please",
        "experiencing", "feel", "feeling"
    }
    cand_tokens = {w for w in cand_norm.split() if w not in stopwords and len(w) >= 3}
    cand_aspect = classify_question_aspect(candidate)

    for prev in previous_questions:
        prev_norm = re.sub(r"[^\w\s]", "", prev.strip().lower())
        # 1. Exact match (normalized)
        if cand_norm == prev_norm:
            return True

        # 2. Token Jaccard similarity
        prev_tokens = {w for w in prev_norm.split() if w not in stopwords and len(w) >= 3}
        if cand_tokens and prev_tokens:
            intersection = cand_tokens & prev_tokens
            union = cand_tokens | prev_tokens
            if union:
                jaccard = len(intersection) / len(union)
                if jaccard >= 0.40:
                    return True

        # 3. Same specific clinical aspect
        prev_aspect = classify_question_aspect(prev)
        if cand_aspect != "general" and cand_aspect == prev_aspect:
            return True

    return False


def is_information_already_provided(
    question: str,
    conversation_history: list[dict],
    summary: Optional[dict] = None,
) -> bool:
    """
    Determine if the information asked by candidate question has already been supplied
    by the user in conversation history or structured summary.
    """
    if not question:
        return False
    aspect = classify_question_aspect(question)
    if aspect == "general":
        return False

    # Check extracted summary first if available
    if summary:
        if aspect == "onset_and_duration" and summary.get("duration"):
            return True
        if aspect == "severity_and_progression" and summary.get("severity"):
            return True
        if aspect == "associated_symptoms" and summary.get("associated_symptoms"):
            if len(summary.get("associated_symptoms", [])) > 0:
                return True
        if aspect == "relevant_medical_history" and summary.get("relevant_context"):
            return True

    # Check all user messages
    user_text = " ".join(
        m.get("content", "").lower()
        for m in conversation_history
        if m.get("role") == "user"
    )

    if aspect == "onset_and_duration":
        duration_pat = r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|several)\s+(day|days|hour|hours|week|weeks|month|months)|yesterday|today|since\s+\w+|started\s+\w+\b"
        if re.search(duration_pat, user_text):
            return True

    if aspect == "severity_and_progression":
        severity_pat = r"\b(mild|moderate|severe|unbearable|intense|terrible|bad|\d+/10|\d+\s+out\s+of\s+10|rate\s+it\s+\d+|worst\s+pain)\b"
        if re.search(severity_pat, user_text):
            return True

    if aspect == "current_medications_or_allergies":
        med_pat = r"\b(taking\s+\w+|took\s+\w+|medication|medicine|paracetamol|ibuprofen|aspirin|no\s+meds|no\s+medications|not\s+taking\s+anything|no\s+allergies|allergic\s+to)\b"
        if re.search(med_pat, user_text):
            return True

    if aspect == "relevant_medical_history":
        history_pat = r"\b(no\s+(past\s+)?medical\s+history|no\s+prior\s+conditions|healthy|history\s+of|diagnosed\s+with|asthma|diabetes|hypertension)\b"
        if re.search(history_pat, user_text):
            return True

    return False


def check_final_advice_requested(text: str) -> bool:
    """Detect if the user explicitly requests final advice, assessment, or completion."""
    if not text or not text.strip():
        return False
    lowered = text.strip().lower()
    patterns = [
        r"\b(final\s+advice|final\s+assessment|final\s+recommendation|final\s+verdict)\b",
        r"\b(give\s+me|show\s+me|provide|generate|what\s+is)\s+(the\s+|your\s+)?(final\s+)?(advice|assessment|verdict|recommendation|summary|report)\b",
        r"\b(what\s+should\s+i\s+do(\s+now)?|what\s+is\s+the\s+conclusion)\b",
        r"\b(summarize|summarise|conclude|conclusion)\b",
        r"\b(i'?m\s+done|that'?s\s+all|that\s+is\s+all|nothing\s+else|no\s+more\s+(symptoms|questions|details))\b",
        r"\b(enough\s+questions|stop\s+asking|can\s+you\s+just\s+tell\s+me|just\s+give\s+me\s+advice)\b",
        r"\b(ready\s+for\s+(the\s+)?(assessment|advice|summary))\b",
    ]
    for pat in patterns:
        if re.search(pat, lowered):
            return True
    return False


def clean_single_question(text: str) -> str:
    """Ensure the assistant asks only ONE question at a time."""
    if not text:
        return text
    # If text contains more than one question mark, keep up to the first question
    q_count = text.count("?")
    if q_count > 1:
        idx = text.find("?")
        return text[: idx + 1].strip()
    return text.strip()


def get_uncovered_aspects(
    conversation_history: list[dict],
    questions_asked: list[str],
    summary: Optional[dict] = None,
) -> list[str]:
    """Return list of clinical aspects that have NOT been asked or answered yet."""
    asked_aspects = {classify_question_aspect(q) for q in questions_asked}
    uncovered = []
    for aspect in CLINICAL_ASPECTS:
        if aspect in asked_aspects:
            continue
        dummy_q = f"dummy question about {aspect} " + " ".join(ASPECT_KEYWORDS[aspect][:3])
        if is_information_already_provided(dummy_q, conversation_history, summary):
            continue
        uncovered.append(aspect)
    return uncovered


def process_consultation_turn(
    conversation_history: list[dict],
    questions_asked: list[str],
    user_context: Optional[dict] = None,
    max_questions: int = 8,
    min_questions_for_auto: int = 3,
) -> dict:
    """
    Main consultation turn processor.
    Decides whether to:
    1. Deliver emergency guidance (life-threatening symptoms)
    2. Finalize and generate assessment (user requested, 8 questions reached, or sufficient info)
    3. Ask ONE unique, relevant follow-up question
    """
    from services.emergency_detector import check_emergency_symptoms

    last_user_msg = next(
        (m["content"] for m in reversed(conversation_history) if m.get("role") == "user"), ""
    )

    # 1. Emergency safety check
    emer = check_emergency_symptoms(last_user_msg)
    if emer.is_emergency:
        return {
            "type": "emergency",
            "content": (
                f"🚨 **EMERGENCY WARNING**\n\n"
                f"{emer.guidance}\n\n"
                f"**Emergency Services Number: {emer.emergency_number}**\n\n"
                f"{emer.disclaimer}"
            ),
            "emergency_result": emer,
            "is_final": True,
        }

    # 2. Explicit final advice request
    if check_final_advice_requested(last_user_msg):
        return {
            "type": "assessment",
            "reason": "user_requested",
            "is_final": True,
        }

    # 3. Maximum question limit (enforced via Python logic)
    if len(questions_asked) >= max_questions:
        return {
            "type": "assessment",
            "reason": "max_questions_reached",
            "is_final": True,
        }

    # 4. Check if sufficient info already collected
    uncovered = get_uncovered_aspects(conversation_history, questions_asked)
    if len(questions_asked) >= min_questions_for_auto and len(uncovered) == 0:
        return {
            "type": "assessment",
            "reason": "sufficient_info_collected",
            "is_final": True,
        }

    # 5. Build prompt for next turn
    system_content = (
        INTAKE_SYSTEM_PROMPT
        + f"\n\nQUESTIONS ALREADY ASKED ({len(questions_asked)} of {max_questions} max):\n"
        + ("\n".join(f"- {q}" for q in questions_asked) if questions_asked else "None yet.")
        + f"\n\nCLINICAL ASPECTS NOT YET COVERED:\n"
        + ("\n".join(f"- {ASPECT_DISPLAY_NAMES.get(a, a)}" for a in uncovered) if uncovered else "All key aspects covered.")
    )

    if user_context:
        ctx = []
        if user_context.get("allergies"):
            ctx.append(f"Allergies: {user_context['allergies']}")
        if user_context.get("medical_conditions"):
            ctx.append(f"Conditions: {user_context['medical_conditions']}")
        if ctx:
            system_content += "\n\nPATIENT PROFILE (do not ask for these):\n" + "\n".join(ctx)

    system_content += (
        "\n\nDECISION INSTRUCTION:\n"
        f"- If you have gathered sufficient information (especially if {len(questions_asked)} or more questions asked), "
        "or if all essential clinical aspects are clear, output: [GENERATE_ASSESSMENT]\n"
        "- Otherwise, ask EXACTLY ONE focused, unique follow-up question targeting an uncovered clinical aspect.\n"
        "- NEVER repeat or paraphrase a previously asked question.\n"
        "- NEVER ask for information the patient already stated."
    )

    messages = [{"role": "system", "content": system_content}] + conversation_history
    raw_response = chat_completion(messages).strip()

    if "[GENERATE_ASSESSMENT]" in raw_response or (
        len(questions_asked) >= min_questions_for_auto and "enough information" in raw_response.lower()
    ):
        return {
            "type": "assessment",
            "reason": "sufficient_info_collected",
            "is_final": True,
        }

    candidate = clean_single_question(raw_response)

    # Validate candidate question: reject if duplicate or asks for already provided info
    if is_duplicate_question(candidate, questions_asked) or is_information_already_provided(candidate, conversation_history):
        if len(questions_asked) >= min_questions_for_auto:
            return {
                "type": "assessment",
                "reason": "sufficient_info_collected",
                "is_final": True,
            }
        # Try asking about an uncovered aspect specifically
        if uncovered:
            target_aspect = uncovered[0]
            aspect_name = ASPECT_DISPLAY_NAMES.get(target_aspect, target_aspect)
            retry_prompt = [
                {"role": "system", "content": (
                    f"You are MEDICARE AI. Ask EXACTLY ONE concise, empathetic question regarding {aspect_name}. "
                    "Do not repeat previous questions or ask for already known information."
                )},
                {"role": "user", "content": f"Full consultation so far:\n{last_user_msg}"}
            ]
            retry_resp = clean_single_question(chat_completion(retry_prompt).strip())
            if not is_duplicate_question(retry_resp, questions_asked) and not is_information_already_provided(retry_resp, conversation_history):
                candidate = retry_resp
            else:
                if len(questions_asked) >= min_questions_for_auto:
                    return {"type": "assessment", "reason": "sufficient_info_collected", "is_final": True}
                candidate = f"Could you share any details regarding your {aspect_name.lower()}?"

    return {
        "type": "question",
        "content": candidate,
        "is_final": False,
    }


# ─── Multi-turn consultation ──────────────────────────────────────────────────

def get_welcome_message() -> str:
    """Return the opening message for a new consultation session."""
    return (
        "Hello! I'm MEDICARE's AI Health Assistant. I'll ask you a few questions "
        "to better understand what you're experiencing and help you explore appropriate next steps. "
        "Everything you share is kept within your session.\n\n"
        "**What problem or symptoms are you experiencing today?**"
    )


def get_next_consultation_response(
    conversation_history: list[dict],
    user_context: Optional[dict] = None,
    questions_asked: Optional[list[str]] = None,
) -> str:
    """
    Given the full conversation history (list of {role, content} dicts),
    return the AI's next adaptive response.
    Preserves backwards compatibility with existing callers.
    """
    if questions_asked is not None:
        turn = process_consultation_turn(
            conversation_history=conversation_history,
            questions_asked=questions_asked,
            user_context=user_context,
        )
        if turn["type"] == "question":
            return turn["content"]
        elif turn["type"] == "emergency":
            return turn["content"]
        else:
            return "[GENERATE_ASSESSMENT]"

    system_content = INTAKE_SYSTEM_PROMPT

    if user_context:
        context_parts = []
        if user_context.get("date_of_birth"):
            context_parts.append(f"Patient date of birth: {user_context['date_of_birth']}")
        if user_context.get("allergies") and user_context["allergies"].strip():
            context_parts.append(f"Known allergies: {user_context['allergies']}")
        if user_context.get("medical_conditions") and user_context["medical_conditions"].strip():
            context_parts.append(f"Known medical conditions: {user_context['medical_conditions']}")
        if user_context.get("blood_group"):
            context_parts.append(f"Blood group: {user_context['blood_group']}")
        if context_parts:
            system_content += (
                "\n\nPATIENT PROFILE (do not ask for information already provided here):\n"
                + "\n".join(context_parts)
            )

    messages = [{"role": "system", "content": system_content}] + conversation_history
    return chat_completion(messages)



def extract_symptom_summary(conversation_history: list[dict]) -> dict:
    """
    Extract a structured symptom summary from the conversation.
    Returns a dict with the extracted fields. Falls back gracefully on JSON parse errors.

    Parameters
    ----------
    conversation_history : list[dict]
        Full conversation so far.

    Returns
    -------
    dict — Structured symptom summary.
    """
    default_summary = {
        "main_complaint": None,
        "reported_symptoms": [],
        "duration": None,
        "severity": None,
        "associated_symptoms": [],
        "relevant_context": None,
        "information_still_needed": [],
        "current_next_steps": None,
    }

    if not conversation_history:
        return default_summary

    # Build a compact conversation text for the extractor
    conv_text = "\n".join(
        f"{m['role'].upper()}: {m['content']}"
        for m in conversation_history
        if m.get("role") != "system"
    )

    messages = [
        {"role": "system", "content": SUMMARY_EXTRACTION_SYSTEM_PROMPT},
        {"role": "user", "content": f"Extract summary from this consultation:\n\n{conv_text}"},
    ]

    try:
        raw = chat_completion(messages)
        # Try to find JSON block in case model wraps it in markdown
        json_match = re.search(r"\{.*\}", raw, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            # Ensure all expected keys are present, fill missing with defaults
            for key, default_val in default_summary.items():
                if key not in parsed:
                    parsed[key] = default_val
            return parsed
        return default_summary
    except Exception:
        return default_summary


def generate_assessment_report(
    conversation_history: list[dict],
    user_context: Optional[dict] = None,
) -> str:
    """
    Generate a structured, cautious assessment report from the full consultation.

    Parameters
    ----------
    conversation_history : list[dict]
    user_context : dict, optional

    Returns
    -------
    str — Formatted assessment report text.
    """
    conv_text = "\n".join(
        f"{m['role'].upper()}: {m['content']}"
        for m in conversation_history
        if m.get("role") != "system"
    )

    context_note = ""
    if user_context:
        parts = []
        if user_context.get("allergies") and user_context["allergies"].strip():
            parts.append(f"Allergies on record: {user_context['allergies']}")
        if user_context.get("medical_conditions") and user_context["medical_conditions"].strip():
            parts.append(f"Medical conditions on record: {user_context['medical_conditions']}")
        if parts:
            context_note = "\n\nADDITIONAL PATIENT CONTEXT:\n" + "\n".join(parts)

    messages = [
        {"role": "system", "content": ASSESSMENT_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Generate a cautious health assessment based on this consultation:\n\n"
                f"{conv_text}{context_note}"
            ),
        },
    ]

    try:
        return chat_completion(messages)
    except Exception as exc:
        return (
            f"**Assessment could not be generated.**\n\n"
            f"An error occurred while connecting to the AI service: {str(exc)[:120]}\n\n"
            "Please try again. If the problem persists, consult a healthcare professional directly."
        )


def determine_consultation_stage(conversation_history: list[dict]) -> int:
    """
    Determine the current consultation stage (1-5) based on actual conversation length
    and content heuristics. Does NOT mark Stage 5 (Assessment) until explicitly requested.

    Stages:
    1 — Understanding main complaint
    2 — Clarifying symptoms and duration
    3 — Targeted follow-up questions
    4 — Summarizing information
    5 — Assessment presented (set externally when report is generated)

    Returns
    -------
    int — Stage number 1–5
    """
    user_turns = [m for m in conversation_history if m.get("role") == "user"]
    n = len(user_turns)
    if n == 0:
        return 1
    elif n == 1:
        return 1
    elif n <= 3:
        return 2
    elif n <= 6:
        return 3
    else:
        return 4


# Preserve the old assess_symptoms function for backwards compatibility with any existing code.
def assess_symptoms(symptoms: str, user_context: dict | None = None) -> str:
    """
    Legacy single-turn symptom assessment. Kept for backwards compatibility.
    Phase 4 uses get_next_consultation_response() for multi-turn conversations.
    """
    messages = [
        {"role": "system", "content": INTAKE_SYSTEM_PROMPT},
        {"role": "user", "content": f"My symptoms: {symptoms}"},
    ]
    return chat_completion(messages)
