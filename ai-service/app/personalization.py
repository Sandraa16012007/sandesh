"""Apply editorial rules without adding claims or replacing source instructions."""
from app.schemas.generation import CampaignCategoryEnum as Category
from app.schemas.personalization import (
    PersonalizationRequest,
    PersonalizationResponse,
    PersonalizationResult,
)

RULES_VERSION = 1

# These phrases describe the message itself, with no assumptions about the campaign's facts.
TOPICS = {
    Category.PUBLIC_AWARENESS: "community update",
    Category.HEALTH_AWARENESS: "health update",
    Category.EDUCATIONAL_NOTIFICATION: "education notice",
    Category.ORGANIZATIONAL_ANNOUNCEMENT: "organization update",
}
INTRODUCTIONS = {
    "general": "Read this {topic} for details.",
    "students": "Start here for the key details in this {topic}.",
    "young_people": "Take a moment to see what this {topic} means for you.",
    "educators": "Review the details in this {topic} for reference.",
    "healthcare_workers": "Review this {topic} for the information and instructions provided.",
    "farmers": "Check this {topic} for practical details.",
    "older_adults": "Please read the details in this {topic}.",
    "employees": "Review this {topic} and check what applies to you.",
}
PLAIN_LANGUAGE_GROUPS = {"general", "students", "young_people", "farmers", "older_adults"}
PLAIN_LANGUAGE_OPENINGS = {
    "For further information, ": "For more information, ",
    "Please utilize ": "Please use ",
    "If you require additional information, ": "If you need more information, ",
}
CHANNEL_CONTENT_LIMITS = {"SMS.content": 160, "PUSH.content": 100}


def adapt_body(text, field, category, group):
    # Emergency instructions retain their original wording, order, and prominence.
    if category == Category.EMERGENCY_ALERT:
        return text
    body = text
    if group in PLAIN_LANGUAGE_GROUPS:
        for opening, simpler in PLAIN_LANGUAGE_OPENINGS.items():
            if body.startswith(opening):
                body = simpler + body[len(opening):]
                break

    introduction = INTRODUCTIONS[group].format(topic=TOPICS[category])
    separator = " " if field in CHANNEL_CONTENT_LIMITS else "\n\n"
    limit = CHANNEL_CONTENT_LIMITS.get(field, 10000)
    candidate = introduction + separator + body
    return candidate if len(candidate) <= limit else body


def personalize(request: PersonalizationRequest) -> PersonalizationResponse:
    results = [
        PersonalizationResult(target=index, texts={
            field: adapt_body(text, field, request.category, audience.group)
            if field == "content" or field.endswith(".content") else text
            for field, text in request.texts.items()
        })
        for index, audience in enumerate(request.audiences, start=1)
    ]
    return PersonalizationResponse(rules_version=RULES_VERSION, results=results)
