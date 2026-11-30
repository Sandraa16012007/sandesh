"""Explain text signals and propose copy edits that preserve source facts."""
import re
from dataclasses import dataclass

from app.schemas.tone import Copy, Suggestion, ToneFinding, ToneReport

PROTECTED = re.compile(r"\{\{[^{}]*\}\}|https?://[^\s]+|[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.IGNORECASE)
CUES = {
    "en": (
        ("urgent", "immediately", "now", "without delay", "emergency"),
        ("hereby", "kindly", "pursuant to", "official notice", "please note"),
        ("we understand", "we know", "thank you", "we are here to help", "we are sorry"),
        ("call", "visit", "apply", "register", "bring", "submit", "contact", "check", "evacuate"),
    ),
    "hi": (("तुरंत", "तत्काल", "आपातकाल"), ("एतद्द्वारा", "कृपया ध्यान दें", "सूचना"),
           ("धन्यवाद", "हम समझते हैं", "खेद"), ("करें", "जाएं", "लाएं", "भरें", "कॉल करें")),
    "ml": (("ഉടൻ", "അടിയന്തര", "ഇപ്പോൾ"), ("അറിയിപ്പ്", "ഔദ്യോഗിക", "ദയവായി"),
           ("നന്ദി", "ക്ഷമിക്കണം", "ഞങ്ങൾ മനസ്സിലാക്കുന്നു"), ("ചെയ്യുക", "വിളിക്കുക", "സന്ദർശിക്കുക", "നൽകുക")),
    "bn": (("জরুরি", "অবিলম্বে", "এখনই"), ("বিজ্ঞপ্তি", "এতদ্বারা", "অনুগ্রহ করে"),
           ("ধন্যবাদ", "দুঃখিত", "আমরা বুঝতে পারি"), ("করুন", "যান", "আনুন", "জমা দিন")),
    "mr": (("तातडीने", "तात्काळ", "आपत्कालीन"), ("सूचना", "कृपया लक्ष द्या", "याद्वारे"),
           ("धन्यवाद", "क्षमस्व", "आम्ही समजतो"), ("करा", "जा", "आणा", "संपर्क साधा", "भरा")),
}
GUIDANCE = {
    "PUBLIC_AWARENESS": "Use calm, accessible wording and make the relevant next step easy to find.",
    "HEALTH_AWARENESS": "Use calm, supportive wording and verify any health instructions against approved guidance.",
    "EMERGENCY_ALERT": "Lead with the verified safety action and use time-sensitive language when warranted.",
    "EDUCATIONAL_NOTIFICATION": "Make the required action and any approved deadline easy for learners to locate.",
    "ORGANIZATIONAL_ANNOUNCEMENT": "Use professional language and identify who needs to act, when applicable.",
}
ACTION_GUIDANCE = {
    "PUBLIC_AWARENESS": "State the relevant next step if the campaign asks readers to take one.",
    "HEALTH_AWARENESS": "Make any approved health instructions easy to find.",
    "EMERGENCY_ALERT": "Put the verified safety instruction first.",
    "EDUCATIONAL_NOTIFICATION": "Identify the required task and the approved deadline, when applicable.",
    "ORGANIZATIONAL_ANNOUNCEMENT": "Identify who should act and what they should do, when applicable.",
}
CLARITY_WORDS = 25
STYLE_PREFIXES = {
    "plain_information": ("For further information, ", "For more information, "),
    "plain_use": ("Please utilize ", "Please use "),
    "plain_contact": ("Please get in touch with ", "Please contact "),
    "plain_information_request": ("If you require additional information, ", "If you need more information, "),
}
STYLE_RULES = {
    **{code: f"Replace ‘{old.strip()}’ with ‘{new.strip()}’ at the start of a paragraph."
       for code, (old, new) in STYLE_PREFIXES.items()},
    "spacing": "Remove surplus blank lines and outer whitespace.",
}


@dataclass(frozen=True)
class CueCounts:
    urgency: int
    formality: int
    empathy: int
    action: int
    longest_sentence: int


def plain_text(text):
    return PROTECTED.sub(" ", text)


def cue_count(text, phrases, language):
    if language != "en":
        return sum(text.count(phrase) for phrase in phrases)
    return sum(len(re.findall(rf"\b{re.escape(phrase)}\b", text)) for phrase in phrases)


def assess_tone(copy, language, category):
    subject, body = plain_text(copy.subject), plain_text(copy.content)
    text = f"{subject}\n{body}".casefold()
    has_words = any(char.isalpha() for char in text)
    urgency, formality, empathy, action = (cue_count(text, phrases, language) for phrases in CUES[language])
    longest = max(len(sentence.split()) for sentence in re.split(r"[.!?।॥\n]+", body))
    counts = CueCounts(urgency, formality, empathy, action, longest)

    def finding(count, kind, guidance):
        level = "high" if count > 1 else "moderate" if count else "low"
        if not has_words:
            level = "undetermined"
        return ToneFinding(level=level, evidence=f"Detected {count} {kind} cue(s).", guidance=guidance)

    emergency = category == "EMERGENCY_ALERT"
    clarity_level = "high"
    if not any(char.isalpha() for char in body):
        clarity_level = "undetermined"
    elif longest > 2 * CLARITY_WORDS:
        clarity_level = "low"
    elif longest > CLARITY_WORDS:
        clarity_level = "moderate"
    clarity = ToneFinding(
        level=clarity_level,
        evidence=f"The longest sentence-like span has {longest} space-delimited words.",
        guidance="Check that readers see the safety action first." if emergency else
        "Check that readers can scan the message and find its most important information.",
    )
    report = ToneReport(
        urgency=finding(urgency, "urgency", "Make verified urgency clear." if emergency else
                        "Match urgency to the actual timing and consequences."),
        formality=finding(formality, "formal-language", "Use a clear professional register for organizational copy."
                          if category == "ORGANIZATIONAL_ANNOUNCEMENT" else "Use a register appropriate to the audience."),
        clarity=clarity,
        empathy=finding(empathy, "supportive-language", "Acknowledge health concerns using approved wording."
                        if category == "HEALTH_AWARENESS" else "Use supportive language where it helps the audience."),
        actionable_language=finding(action, "action", ACTION_GUIDANCE[category]),
    )
    return report, counts


def trim_spacing(text):
    return re.sub(r"(?:\r?\n[ \t]*){3,}", "\n\n", text.strip())


def apply_rules(copy, codes):
    subject, body = copy.subject, copy.content
    for code in codes:
        if code == "spacing":
            subject, body = trim_spacing(subject), trim_spacing(body)
        else:
            old, new = STYLE_PREFIXES[code]
            body = re.sub(rf"(?m)^{re.escape(old)}", new, body)
    return Copy(subject=subject, content=body)


def eligible_rules(copy, language, category):
    if category == "EMERGENCY_ALERT":
        return []
    allowed = STYLE_RULES if language == "en" else ("spacing",)
    return [code for code in allowed if apply_rules(copy, [code]) != copy]


def suggest(copy, language, category, counts):
    suggestions = [Suggestion(code="category", guidance=GUIDANCE[category])]
    suggestions.extend(Suggestion(code=code, guidance=STYLE_RULES[code], auto_applicable=True)
                       for code in eligible_rules(copy, language, category))
    if counts.longest_sentence > CLARITY_WORDS:
        suggestions.append(Suggestion(code="short_sentences", guidance="Consider splitting the longest sentence."))
    if not counts.action:
        suggestions.append(Suggestion(code="next_step", guidance="Check whether an approved next step should be stated explicitly."))
    if category == "EMERGENCY_ALERT" and not counts.urgency:
        suggestions.append(Suggestion(code="verify_urgency", guidance="Confirm whether a verified time-sensitive instruction is missing."))
    if category == "HEALTH_AWARENESS" and not counts.empathy:
        suggestions.append(Suggestion(code="supportive_language", guidance="Consider acknowledging concerns using approved wording."))
    return suggestions
