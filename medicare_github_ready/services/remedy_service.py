"""
MEDICARE — Home Remedies Service (Phase 2 stub)
Provides AI-generated natural remedy suggestions for common conditions.
"""

from services.groq_service import chat_completion

REMEDY_SYSTEM_PROMPT = """
You are MEDICARE's natural remedies advisor — knowledgeable in evidence-based home treatments.
For each condition:
1. List 3–5 safe, commonly available home remedies.
2. Explain how each remedy works and how to use it.
3. State any precautions or contraindications.
4. Clearly note when a doctor should be consulted instead.
Keep responses concise, structured, and practical.
"""


def get_home_remedies(condition: str, user_context: dict | None = None) -> str:
    """
    Return AI-generated home remedy suggestions for a given condition.

    Parameters
    ----------
    condition    : str — The ailment or condition to address.
    user_context : dict — Optional user profile (allergies, conditions).

    Returns
    -------
    str — Remedy suggestions from the LLM.
    """
    caution = ""
    if user_context and user_context.get("allergies"):
        caution = f"\nUser has known allergies to: {user_context['allergies']}. Avoid suggesting remedies containing these."

    messages = [
        {"role": "system",  "content": REMEDY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Suggest home remedies for: {condition}{caution}",
        },
    ]
    return chat_completion(messages)
