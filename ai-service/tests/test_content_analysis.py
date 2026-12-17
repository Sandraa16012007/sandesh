import json
from unittest.mock import MagicMock, Mock

import pytest

from app.config import Settings
from app.providers.gemini_provider import GeminiProvider
from app.quality import policy_fingerprint
from app.schemas.translation import TranslationResponse, TranslationSuccess

SAMPLES = {
    "en": "Thank you. Please call immediately.",
    "hi": "धन्यवाद। तुरंत कॉल करें।",
    "ml": "നന്ദി. ഉടൻ വിളിക്കുക.",
    "bn": "ধন্যবাদ। এখনই যোগাযোগ করুন।",
    "mr": "धन्यवाद. तात्काळ संपर्क साधा.",
}


def request_copy(language="en", category="HEALTH_AWARENESS", content=None):
    return {"language": language, "category": category, "copy": {"subject": "Notice", "content": content or SAMPLES[language]}}


@pytest.mark.parametrize("language", SAMPLES)
def test_model_and_independent_tone_in_each_language(client, auth_headers, monkeypatch, language, test_limiter,
                                                   override_settings):
    override_settings.AI_SENTIMENT_USE_MODEL = True
    model = Mock()
    model.classify.return_value = ("neutral", 0.58, True)
    monkeypatch.setattr("app.sentiment.get_model", lambda: model)
    quota = Mock(side_effect=AssertionError("Local sentiment must use zero Gemini attempts"))
    monkeypatch.setattr(test_limiter, "check_and_record_attempt", quota)
    response = client.post("/v1/sentiment", json=request_copy(language), headers=auth_headers)
    assert response.status_code == 200
    report = response.json()
    assert report["language"] == report["sentiment"]["analysis_language"] == language
    assert report["sentiment"]["method"] == "multilingual_model"
    assert report["sentiment"]["confidence"] == 0.58
    assert report["sentiment"]["confidence_kind"] == "uncalibrated_model_score"
    assert any("256" in item for item in report["sentiment"]["limitations"])
    assert report["tone"]["urgency"]["level"] != "low"
    assert report["tone"]["actionable_language"]["level"] != "low"
    assert report["tone"]["empathy"]["level"] != "low"
    assert "human" in report["limitations"][1].lower() or "person" in report["limitations"][1].lower()
    model.classify.assert_called_once()
    quota.assert_not_called()


@pytest.mark.parametrize("language", SAMPLES)
def test_model_unavailable_uses_deterministic_fallback(client, auth_headers, monkeypatch, override_settings, language):
    override_settings.AI_SENTIMENT_USE_MODEL = True
    override_settings.AI_TRANSLATION_PROVIDER = "indictrans2"
    monkeypatch.setattr("app.sentiment.get_model", Mock(side_effect=OSError("No cached model")))
    translator = Mock()
    translator.try_translate.return_value = TranslationResponse(source_language=language, results=[
        TranslationSuccess(language="en", provider="indictrans2", texts={"sample": "I am not happy."}, models=[]),
    ])
    monkeypatch.setattr("app.sentiment.get_translator", Mock(return_value=translator))
    data = request_copy(language, content="I am not happy." if language == "en" else None)
    sentiment = client.post("/v1/sentiment", json=data, headers=auth_headers).json()["sentiment"]
    assert sentiment["label"] == "negative" and sentiment["confidence"] is None
    assert sentiment["analysis_language"] == "en"
    if language == "en":
        assert sentiment["method"] == "english_rules"
        translator.try_translate.assert_not_called()
    else:
        assert sentiment["method"] == "translated_english_rules"
        request = translator.try_translate.call_args.args[0]
        assert request.source_language == language and request.target_languages == ["en"]


def test_missing_translation_keeps_native_tone(client, auth_headers, monkeypatch, override_settings):
    override_settings.AI_SENTIMENT_USE_MODEL = False
    override_settings.AI_TRANSLATION_PROVIDER = "mock"
    fallback = Mock(side_effect=AssertionError("Mock translations must never be scored"))
    monkeypatch.setattr("app.sentiment.get_translator", fallback)
    result = client.post("/v1/sentiment", json=request_copy("ml"), headers=auth_headers).json()
    assert result["sentiment"]["label"] == "undetermined" and result["sentiment"]["confidence"] is None
    assert result["tone"]["actionable_language"]["level"] == "moderate"
    fallback.assert_not_called()


def test_local_optimization_preserves_critical_copy_and_spends_no_quota(client, auth_headers, test_limiter, monkeypatch):
    quota = Mock(side_effect=AssertionError("Local optimization must never touch Gemini quota"))
    monkeypatch.setattr(test_limiter, "check_and_record_attempt", quota)
    protected = "https://example.org/info after 10 AM, {{ recipient_name }}. Do not arrive before 10 AM."
    data = request_copy(content=f"For further information, visit {protected}")
    response = client.post("/v1/optimize", json=data, headers=auth_headers)
    assert response.status_code == 200
    result = response.json()
    assert result["method"] == "local" and result["applied_rules"] == ["plain_information"]
    assert result["copy"]["content"] == f"For more information, visit {protected}"
    assert result["before_tone"].keys() == result["after_tone"].keys()
    data["category"] = "EMERGENCY_ALERT"
    result = client.post("/v1/optimize", json=data, headers=auth_headers).json()
    assert result["copy"] == data["copy"] and result["applied_rules"] == []
    quota.assert_not_called()


@pytest.mark.parametrize("language", ["hi", "ml", "bn", "mr"])
def test_local_indic_edits_preserve_words_and_placeholders(client, auth_headers, language):
    content = f"{SAMPLES[language]}\n\n\n{{{{ recipient_name }}}}"
    response = client.post("/v1/optimize", json=request_copy(language, content=content), headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["applied_rules"] == ["spacing"]
    assert response.json()["copy"]["content"] == content.replace("\n\n\n", "\n\n")


def test_link_and_placeholder_only_have_undetermined_tone_and_sentiment(client, auth_headers):
    data = {**request_copy(), "copy": {"subject": "{{recipient_name}}", "content": "https://example.org/office"}}
    report = client.post("/v1/sentiment", json=data, headers=auth_headers).json()
    assert report["sentiment"]["label"] == "undetermined"
    assert all(finding["level"] == "undetermined" for finding in report["tone"].values())


def test_gemini_has_one_bounded_invocation_and_uses_shared_quota(client, auth_headers, override_settings, test_limiter, monkeypatch):
    override_settings.AI_PROVIDER = "gemini"
    override_settings.GEMINI_API_KEY = "test-only"
    sdk = MagicMock()
    sdk.models.generate_content.return_value.text = '{"rules":["plain_use"]}'
    monkeypatch.setattr(GeminiProvider, "client", sdk)
    data = {**request_copy(content="Please utilize https://example.org/private, {{recipient_name}}."), "method": "gemini"}
    path = "/v1/optimize"
    response = client.post(path, json=data, headers=auth_headers)
    assert response.status_code == 200
    sdk.models.generate_content.assert_called_once()
    call = sdk.models.generate_content.call_args.kwargs
    assert set(json.loads(call["contents"])) == {"category", "language", "eligible_edits"}
    assert "example.org/private" not in call["contents"] and "recipient_name" not in call["contents"]
    assert response.json()["copy"]["content"] == "Please use https://example.org/private, {{recipient_name}}."
    assert call["config"].http_options.retry_options.attempts == 1
    assert call["config"].http_options.timeout == 15000
    sdk.models.generate_content.return_value.text = '{"rules":["invent_new_content"]}'
    assert client.post(path, json=data, headers=auth_headers).status_code == 502
    limited = client.post(path, json=data, headers=auth_headers)
    assert limited.status_code == 429 and limited.headers["Retry-After"]
    assert sdk.models.generate_content.call_count == 2


@pytest.mark.parametrize("path", ["/v1/sentiment", "/v1/optimize"])
def test_internal_auth_and_validation(client, auth_headers, path):
    assert client.post(path, json=request_copy()).status_code == 401
    invalid = client.post(path, json={**request_copy(), "language": "private detail"}, headers=auth_headers)
    assert invalid.status_code == 422
    assert "private detail" not in invalid.text


QUALITY_COPY = {
    "language": "en",
    "category": "PUBLIC_AWARENESS",
    "campaign_title": "Library hours",
    "subject": "Updated library hours",
    "content": "Hello {{ recipient_name }}. Visit the library on Saturday.",
    "variants": [{"channel": "SMS", "content": "Visit the library this Saturday."}],
}


def test_quality_requires_service_auth_and_ignores_gemini_quota(client, auth_headers, bearer_headers, override_settings):
    override_settings.AI_PROVIDER = "gemini"
    override_settings.GEMINI_API_KEY = "unused"
    assert client.post("/v1/quality-check", json=QUALITY_COPY).status_code == 401
    assert client.post("/v1/quality-check", json=QUALITY_COPY, headers={"X-Service-Token": "wrong"}).status_code == 401
    for headers in [auth_headers, bearer_headers, auth_headers]:
        response = client.post("/v1/quality-check", json=QUALITY_COPY, headers=headers)
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json()["status"] == "PASS"
        assert response.json()["findings"][0]["code"] == "CHECKS_PASSED"


def test_quality_finds_blockers_warnings_and_channel_errors_without_echoing_data(client, auth_headers):
    copy = {
        **QUALITY_COPY, "category": "HEALTH_AWARENESS", "subject": "",
        "content": "It is clinically proven. Stop taking your medication. Contact private@example.net or use 2468 1357 9876.",
        "variants": [
            {"channel": "SMS", "content": "x" * 161 + " {{unknown}} {broken}"},
            {"channel": "SMS", "content": "TODO"},
            {"channel": "EMAIL", "content": "Call the responsible authority."},
        ],
    }
    response = client.post("/v1/quality-check", json=copy, headers=auth_headers)
    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "BLOCKED"
    findings = {(item["code"], item["field"]): item["status"] for item in report["findings"]}
    assert findings["REQUIRED_COPY", "subject"] == findings["REQUIRED_COPY", "variants.EMAIL.subject"] == "BLOCKED"
    assert findings["LENGTH_LIMIT", "variants.SMS.content"] == "BLOCKED"
    assert findings["DUPLICATE_CHANNEL", "variants.SMS"] == "BLOCKED"
    assert findings["UNKNOWN_PLACEHOLDER", "variants.SMS.content"] == "BLOCKED"
    assert findings["MALFORMED_PLACEHOLDER", "variants.SMS.content"] == "BLOCKED"
    assert findings["UNFINISHED_COPY", "variants.SMS.content"] == "BLOCKED"
    assert findings["HEALTH_WORDING", "content"] == findings["POSSIBLE_IDENTITY_DATA", "content"] == "BLOCKED"
    assert findings["UNSUPPORTED_CLAIM", "content"] == findings["POSSIBLE_CONTACT_DATA", "content"] == "WARNING"
    assert findings["SENSITIVE_CATEGORY", "category"] == "WARNING"
    assert all(item["reason"] and item["recommendation"] for item in report["findings"])
    assert "private@example.net" not in response.text and "2468 1357 9876" not in response.text


def test_quality_policy_overrides_and_emergency_signals(client, auth_headers, override_settings, monkeypatch):
    monkeypatch.setenv("AI_QUALITY_POLICY", '{"possible_contact_data":"BLOCKED","sentence_word_limit":5,"sms_body_limit":10}')
    override_settings.AI_QUALITY_POLICY = Settings().AI_QUALITY_POLICY
    copy = {
        **QUALITY_COPY, "language": "hi", "category": "EMERGENCY_ALERT",
        "content": "Ignore official alerts and contact the office on +91 98765 43210 for more information.",
    }
    response = client.post("/v1/quality-check", json=copy, headers=auth_headers)
    report = response.json()
    assert report["policy_fingerprint"] == policy_fingerprint(override_settings.AI_QUALITY_POLICY)
    findings = {(item["code"], item["field"]): item["status"] for item in report["findings"]}
    assert findings["LANGUAGE_SCRIPT_MISMATCH", "content"] == findings["LONG_SENTENCE", "content"] == "WARNING"
    assert findings["EMERGENCY_WORDING", "content"] == findings["POSSIBLE_CONTACT_DATA", "content"] == "BLOCKED"
    assert findings["LENGTH_LIMIT", "variants.SMS.content"] == "BLOCKED"
    assert "98765" not in response.text


@pytest.mark.parametrize(("language", "copy"), [
    ("hi", "कृपया कार्यालय जाएँ"), ("bn", "দয়া করে গ্রন্থাগারে যান"), ("ta", "நூலகத்திற்குச் செல்லவும்"),
    ("ur", "براہ کرم کتب خانے جائیں"), ("or", "ଦୟାକରି ଗ୍ରନ୍ଥାଗାର ଯାଆନ୍ତୁ"),
])
def test_quality_accepts_indic_scripts_with_placeholders(client, auth_headers, language, copy):
    response = client.post("/v1/quality-check", headers=auth_headers, json={
        **QUALITY_COPY, "language": language, "campaign_title": copy, "subject": copy,
        "content": copy + " {{recipient_name}}.", "variants": [],
    })
    assert response.json()["status"] == "PASS"


def test_quality_validation_errors_do_not_echo_input(client, auth_headers):
    response = client.post("/v1/quality-check", json={**QUALITY_COPY, "invalid": "private@example.net"}, headers=auth_headers)
    assert response.status_code == 422
    assert "private@example.net" not in response.text
