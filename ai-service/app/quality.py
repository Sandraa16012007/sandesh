"""Deterministic screening for saved campaign copy."""
import hashlib
import json
import re
import unicodedata

from app.prompts.campaign import SANDESH_SUPPORTED_PLACEHOLDERS
from app.schemas.generation import CampaignCategoryEnum as Category
from app.schemas.quality import QualityFinding, QualityPolicy, QualityReport, QualityRequest
from app.schemas.translation import validate_unicode

RULES_VERSION = 1
PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
UNFINISHED = re.compile(r"\b(?:TODO|TBD|lorem ipsum|insert (?:date|name|details|location) here)\b", re.I)
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+\b")
PHONE = re.compile(
    r"(?<![\d-])(?:(?:\+?91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}|\+\d{1,3}[ .-](?:\d[ .-]?){7,13}\d)(?!\d)"
)
IDENTITY = re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)|\b[A-Z]{5}\d{4}[A-Z]\b", re.I)
CLAIM = re.compile(
    r"\b(?:guarantee[ds]?|100\s*%\s*(?:safe|effective|success)|zero risk|no side effects|"
    r"clinically proven|officially (?:approved|endorsed)|always works|instant cure)\b", re.I
)
HEALTH = re.compile(
    r"\b(?:stop (?:taking )?(?:your )?(?:medication|medicines|prescriptions)|"
    r"cures? (?:all|cancer|diabetes|covid)|(?:skip|avoid) (?:the |your )?doctor|"
    r"(?:take|give)\s+\d+(?:\.\d+)?\s*(?:mg|mcg|ml|tablets?))\b", re.I
)
EMERGENCY = re.compile(
    r"\b(?:ignore|disregard) (?:all |any |official |the )*(?:alerts?|warnings?|evacuation (?:orders?|instructions?))\b|"
    r"\b(?:do not|don't|never) (?:evacuate|call (?:the )?emergency services)\b|"
    r"\b(?:forward|share) (?:this (?:message )?)?(?:immediately|to everyone)\b", re.I
)
SCRIPTS = {
    "en": "LATIN", "hi": "DEVANAGARI", "mr": "DEVANAGARI", "bn": "BENGALI", "as": "BENGALI",
    "te": "TELUGU", "ta": "TAMIL", "gu": "GUJARATI", "ur": "ARABIC", "kn": "KANNADA",
    "or": "ORIYA", "ml": "MALAYALAM", "pa": "GURMUKHI",
}


def policy_fingerprint(policy: QualityPolicy) -> str:
    data = json.dumps([RULES_VERSION, policy.model_dump(exclude_unset=True)], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def screen_copy(request: QualityRequest, policy: QualityPolicy) -> QualityReport:
    findings: list[QualityFinding] = []
    allowed = set(request.allowed_placeholders if request.allowed_placeholders is not None else SANDESH_SUPPORTED_PLACEHOLDERS)

    def add(code, status, field, reason, recommendation):
        findings.append(QualityFinding(code=code, status=status, field=field, reason=reason, recommendation=recommendation))

    def check(field, value, limit, *, required=True):
        value = value or ""
        if len(value) > limit:
            add("LENGTH_LIMIT", "BLOCKED", field, f"The field exceeds {limit} characters.",
                "Shorten the copy to fit the field or channel.")
        if not value.strip():
            if required:
                add("REQUIRED_COPY", "BLOCKED", field, "Required copy is missing.",
                    "Add text for this field.")
            return
        try:
            validate_unicode(value)
        except ValueError:
            add("INVALID_TEXT", "BLOCKED", field, "The field contains invalid or unsafe characters.",
                "Remove control characters and re-enter the affected copy.")
            return

        placeholders = set(PLACEHOLDER.findall(value))
        if placeholders - allowed:
            add("UNKNOWN_PLACEHOLDER", "BLOCKED", field, "The field uses an unsupported placeholder.",
                "Replace it with a supported template placeholder or approved generic wording.")
        literal = PLACEHOLDER.sub(" ", value)
        if "{" in literal or "}" in literal:
            add("MALFORMED_PLACEHOLDER", "BLOCKED", field, "The field has unmatched or invalid placeholder braces.",
                "Use double braces around a supported placeholder name.")

        normalized = unicodedata.normalize("NFKC", literal)
        normalized = "".join(
            str(unicodedata.decimal(char)) if char.isdecimal() else char
            for char in normalized if unicodedata.category(char) != "Cf"
        )
        prose = re.sub(r"https?://\S+", " ", EMAIL.sub(" ", normalized))
        letters = [char for char in prose if char.isalpha()]
        script = SCRIPTS[request.language]
        if len(letters) >= 4 and sum(unicodedata.name(char, "").startswith(script + " ") for char in letters) * 2 < len(letters):
            add("LANGUAGE_SCRIPT_MISMATCH", "WARNING", field, "Most letters use a script other than the expected script.",
                "Verify the selected language and any intentional transliteration or mixed-script text.")
        if required and not any(char.isalnum() for char in prose):
            add("MISSING_MESSAGE_TEXT", "BLOCKED", field, "The field contains no standalone message text.",
                "Add wording that makes sense with or without placeholder values.")
        if UNFINISHED.search(prose):
            add("UNFINISHED_COPY", "BLOCKED", field, "The field appears to contain an editing marker.",
                "Replace temporary wording with confirmed details.")
        if any(len(sentence.split()) > policy.sentence_word_limit for sentence in re.split(r"[.!?।॥؟\r\n]+", prose)):
            add("LONG_SENTENCE", "WARNING", field, "A sentence exceeds the configured clarity threshold.",
                "Break long instructions into shorter sentences or steps.")
        if CLAIM.search(prose):
            add("UNSUPPORTED_CLAIM", policy.unsupported_claims, field, "The field contains an absolute or verification-sensitive claim.",
                "Verify the claim against an authoritative source and qualify or remove unconfirmed wording.")
        if HEALTH.search(prose):
            add("HEALTH_WORDING", policy.unsafe_health_wording, field, "The field may give unsafe medical or dosage instructions.",
                "Use guidance approved by the responsible health authority and remove unsafe instructions.")
        if EMERGENCY.search(prose):
            add("EMERGENCY_WORDING", policy.unsafe_emergency_wording, field, "The field may contradict official guidance or amplify an urgent message.",
                "Verify the instruction and publication details with the responsible emergency authority.")
        if EMAIL.search(normalized) or PHONE.search(normalized) or "email" in placeholders:
            add("POSSIBLE_CONTACT_DATA", policy.possible_contact_data, field, "The field may expose contact details.",
                "Confirm that any published contact is authorized and remove personal contact details.")
        if IDENTITY.search(normalized):
            add("POSSIBLE_IDENTITY_DATA", policy.possible_identity_data, field, "The field may expose an identity number.",
                "Remove personal identifiers and use generic wording.")

    check("campaign_title", request.campaign_title, 200)
    check("subject", request.subject, policy.subject_limit)
    check("content", request.content, policy.primary_body_limit)
    seen = set()
    for variant in request.variants:
        channel = variant.channel.value
        prefix = f"variants.{channel}"
        if channel in seen:
            add("DUPLICATE_CHANNEL", "BLOCKED", prefix, "The channel has more than one variant.",
                "Keep one variant per channel.")
        seen.add(channel)
        check(f"{prefix}.subject", variant.subject, policy.subject_limit, required=channel == "EMAIL")
        check(f"{prefix}.content", variant.content, getattr(policy, f"{channel.lower()}_body_limit"))

    if request.category in {Category.HEALTH_AWARENESS, Category.EMERGENCY_ALERT}:
        add("SENSITIVE_CATEGORY", policy.sensitive_category, "category", "This category requires extra care with public instructions.",
            "Confirm facts, timing, public contacts and instructions with the responsible authority before approval.")
    if not findings:
        add("CHECKS_PASSED", "PASS", "copy", "The configured checks found no issues.",
            "Verify facts and suitability during human review.")
    ranking = {"PASS": 0, "WARNING": 1, "BLOCKED": 2}
    return QualityReport(language=request.language, policy_fingerprint=policy_fingerprint(policy), findings=findings,
                         status=max((finding.status for finding in findings), key=ranking.__getitem__))
