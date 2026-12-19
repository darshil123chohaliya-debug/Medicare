"""
MEDICARE — Emergency Safety Detector
Conservative application-level checks for acute, life-threatening symptoms.
Prioritizes immediate safety guidance over routine intake questions.

LIMITATIONS & CLINICAL DISCLAIMER:
- This is a rule-assisted AI safety screen, NOT a clinically validated triage system.
- It cannot replace in-person evaluation by qualified healthcare professionals.
- Absence of flagged keywords does not guarantee the patient is free of an emergency.
"""

import re
from dataclasses import dataclass, field
from typing import List


@dataclass
class EmergencyCheckResult:
    is_emergency: bool
    urgency_level: str  # "EMERGENCY", "URGENT", or "ROUTINE"
    matched_reasons: List[str] = field(default_factory=list)
    guidance: str = ""
    emergency_number: str = "112"
    disclaimer: str = (
        "MEDICARE is an AI health assistant, not a doctor or certified triage system. "
        "If you or someone around you is in immediate danger, call emergency services directly."
    )


# Emergency high-risk indicator patterns
EMERGENCY_PATTERNS = [
    # Cardiac / Chest pain
    (
        r"\b(crushing\s+chest\s+pain|chest\s+pain\s+radiat|heart\s+attack|pain\s+in\s+left\s+arm\s+and\s+chest|chest\s+tightness\s+with\s+sweat)\b",
        "Severe chest pain or potential cardiac event",
    ),
    (
        r"\b(severe\s+chest\s+pain|chest\s+pressure\s+and\s+shortness\s+of\s+breath|chest\s+pain\s+for\s+hours)\b",
        "Persistent or severe chest discomfort",
    ),
    # Respiratory distress
    (
        r"\b(can'?t\s+breathe|gasping\s+for\s+air|severe\s+shortness\s+of\s+breath|unable\s+to\s+breathe|severe\s+difficulty\s+breathing|turning\s+blue|stridor|choking)\b",
        "Severe respiratory distress or inability to breathe",
    ),
    # Stroke / Neurological (FAST)
    (
        r"\b(facial\s+droop(ing)?|face\s+(is\s+)?droop(ing)?|slurred\s+speech|cannot\s+speak|arm\s+(is\s+)?weak(ness)?|one\s+side(d)?\s+paralysis|sudden\s+numbness\s+on\s+one\s+side|signs?\s+of\s+stroke)\b",
        "Potential stroke symptoms (sudden facial drooping, arm weakness, or speech difficulty)",
    ),
    # Altered consciousness
    (
        r"\b(lost\s+consciousness|unconscious|passed\s+out|blacked\s+out|fainted\s+and\s+won'?t\s+wake|unresponsive|active\s+seizure|convulsing)\b",
        "Loss of consciousness, unresponsiveness, or seizure",
    ),
    # Severe bleeding / Trauma
    (
        r"\b(vomiting\s+blood|coughing\s+up\s+blood|massive\s+bleed|uncontrolled\s+bleeding|severe\s+head\s+injury\s+and\s+vomit)\b",
        "Severe acute bleeding or critical head trauma",
    ),
    # Anaphylaxis
    (
        r"\b(throat\s+swelling|tongue\s+swelling|swollen\s+airway|anaphylaxis|allergic\s+reaction\s+can'?t\s+breathe)\b",
        "Potential anaphylaxis or severe airway obstruction",
    ),
    # Gujarati emergency patterns (ગુજરાતી કટોકટી લક્ષણો)
    (
        r"(છાતીમાં\s+(ખૂબ\s+|અસહ્ય\s+)?(દુખાવો|દબાણ|પીડા)|હાર્ટ\s*એટેક|છાતી\s+ભીંસાવવી)",
        "છાતીમાં તીવ્ર દુખાવો અથવા સંભવિત હાર્ટ એટેક (Severe chest pain or potential cardiac event)",
    ),
    (
        r"(શ્વાસ\s+(લેવામાં\s+તકલીફ|નથી\s+લઈ\s+શકાતો|રૂંધાય|ગૂંગળામણ)|દમ\s+ઘૂંટાવવો)",
        "શ્વાસ લેવામાં ગંભીર તકલીફ (Severe respiratory distress or inability to breathe)",
    ),
    (
        r"(લકવો|મોઢું\s+(વાંકું|ત્રાસું|નમી\s+ગયું)|બોલવામાં\s+તકલીફ|હાથ\s+પગ\s+ખોટા\s+પડી\s+ગયા|સ્ટ્રોક)",
        "સ્ટ્રોક અથવા લકવાના સંભવિત લક્ષણો (Potential stroke symptoms)",
    ),
    (
        r"(બેભાન|ચક્કર\s+આવીને\s+પડી|ભાન\s+ગુમાવ્યું|આંચકી|મૂર્છિત)",
        "બેભાન થવું અથવા આંચકી આવવી (Loss of consciousness or seizure)",
    ),
    (
        r"(લોહીની\s+ઉલટી|વધુ\s+પડતું\s+લોહી|અતિશય\s+રક્તસ્ત્રાવ)",
        "ગંભીર રક્તસ્ત્રાવ અથવા લોહીની ઉલટી (Severe acute bleeding or vomiting blood)",
    ),
    (
        r"(ગળું\s+રૂંધાવું|ગળામાં\s+સોજો|જીભ\s+સોજી\s+ગઈ)",
        "ગળું રૂંધાવું અથવા શ્વાસનળીમાં અવરોધ (Airway obstruction or severe reaction)",
    ),
]

# Negation detection to avoid flagging phrases like "no chest pain" or "no trouble breathing"
NEGATION_PREFIXES = [
    r"no\s+",
    r"not\s+",
    r"denies\s+",
    r"without\s+",
    r"never\s+had\s+",
    r"free\s+of\s+",
]


def check_emergency_symptoms(text: str) -> EmergencyCheckResult:
    """
    Conservatively evaluate text for life-threatening symptoms.
    Returns EmergencyCheckResult.
    """
    if not text or not text.strip():
        return EmergencyCheckResult(
            is_emergency=False,
            urgency_level="ROUTINE",
            matched_reasons=[],
            guidance="",
        )

    lowered = text.lower()
    matched = []

    for pattern, reason in EMERGENCY_PATTERNS:
        match = re.search(pattern, lowered)
        if match:
            # Check if this match is directly preceded by a negation
            start_pos = match.start()
            preceding_window = lowered[max(0, start_pos - 25) : start_pos]
            is_negated = any(re.search(neg + r"$", preceding_window) for neg in NEGATION_PREFIXES)

            if not is_negated:
                matched.append(reason)

    if matched:
        is_gujarati = bool(re.search(r"[\u0A80-\u0AFF]", lowered))
        if is_gujarati:
            guidance = (
                "ઇમરજન્સી ચેતવણી: તમારા સંદેશામાં સંભવિત કટોકટી/ઇમરજન્સી લક્ષણો જણાયા છે:\n"
                + "\n".join(f"• {m}" for m in matched)
                + "\n\nકૃપા કરીને તાત્કાલિક તબીબી સારવાર મેળવો. ભારતમાં ૧૧૨ (National Emergency Helpline) પર કૉલ કરો અથવા નજીકની હોસ્પિટલના ઇમરજન્સી વિભાગમાં જાવ. જાતે વાહન ચલાવશો નહીં.\n\n"
                "EMERGENCY WARNING: Please seek immediate emergency medical care or call 112 directly."
            )
        else:
            guidance = (
                "EMERGENCY WARNING: Your message mentions potential emergency symptoms:\n"
                + "\n".join(f"• {m}" for m in matched)
                + "\n\nPlease seek IMMEDIATE professional medical attention. "
                "In India, call 112 (National Emergency Helpline) or visit the nearest emergency department right away. "
                "Do not attempt to drive yourself. Do not wait for routine chatbot follow-up questions."
            )
        return EmergencyCheckResult(
            is_emergency=True,
            urgency_level="EMERGENCY",
            matched_reasons=matched,
            guidance=guidance,
            emergency_number="112",
        )

    return EmergencyCheckResult(
        is_emergency=False,
        urgency_level="ROUTINE",
        matched_reasons=[],
        guidance="",
    )
