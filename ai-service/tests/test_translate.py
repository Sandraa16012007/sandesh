from pathlib import Path
from unittest.mock import Mock

import pytest

from app.indictrans2 import EN_INDIC, INDIC_EN, IndicTrans2Provider
from app.schemas.translation import ModelVersion, TranslationRequest
from app.translation import BATCH_SIZE, LANGUAGES, MockTranslationProvider, TranslationAdapter


def payload(targets=None, text="Please visit the office."):
    return {"source_language": "en", "target_languages": targets or ["hi"], "texts": {"content": text}}


def test_all_languages_and_identity(client, auth_headers):
    fields = payload(["en", "hi", "ml", "bn", "mr"])
    response = client.post("/v1/translate", json=fields, headers=auth_headers)
    assert response.status_code == 200
    rows = response.json()["results"]
    assert [row["language"] for row in rows] == fields["target_languages"]
    assert rows[0]["provider"] == "identity"
    assert rows[0]["texts"] == fields["texts"]
    for row in rows[1:]:
        assert row["provider"] == "mock"
        assert row["texts"]["content"].startswith(f"[{LANGUAGES[row['language']]}]")


def test_service_token_required(client):
    assert client.post("/v1/translate", json=payload()).status_code == 401


@pytest.mark.parametrize("data", [
    payload(["ta"]),
    payload(["hi", "hi"]),
    payload(text=" \n "),
    payload(text="safe\x00private"),
    payload(text="private\u202e"),
    payload(text="a" * 10001),
    {**payload(), "source_language": "ta"},
    {**payload(), "texts": {"": "private"}},
])
def test_validation_hides_input(client, auth_headers, data):
    response = client.post("/v1/translate", json=data, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_translation_input"
    assert "private" not in response.text


def test_unpaired_surrogate(client, auth_headers):
    response = client.post(
        "/v1/translate",
        content=b'{"source_language":"en","target_languages":["hi"],"texts":{"content":"\\ud800"}}',
        headers={**auth_headers, "Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_adapter_preserves_tokens_and_batches():
    calls = []
    provider = MockTranslationProvider()
    provider.for_pair = lambda *_: (lambda batch: calls.append(batch) or [text.upper() for text in batch], [])
    adapter = TranslationAdapter(provider, concurrency=1)
    text = (
        "Please visit {{ recipient_name }}. Bring id-405 and pay ₹99.50.\r\n"
        "See https://example.org/{{ id }}/status?q=1#top or email team@example.org. {{ recipient_name }}"
    )
    request = TranslationRequest(**payload(text=text))
    request.texts["sentences"] = " ".join(f"Go {chr(97 + index)}." for index in range(BATCH_SIZE + 1))
    result = adapter.try_translate(request).results[0]
    assert result.texts["content"] == (
        "PLEASE VISIT {{ recipient_name }}. BRING id-405 AND PAY ₹99.50.\r\n"
        "SEE https://example.org/{{ id }}/status?q=1#top OR EMAIL team@example.org. {{ recipient_name }}"
    )
    assert len(calls) > 1
    assert all(len(batch) <= BATCH_SIZE for batch in calls)
    assert not any("example.org" in part or "{{" in part for batch in calls for part in batch)


def test_partial_failure_when_model_output_is_invalid():
    provider = MockTranslationProvider()
    provider.for_pair = lambda source, target: (
        lambda batch: ["{{unexpected}}"] if target == "hin_Deva" else batch, [],
    )
    response = TranslationAdapter(provider, 1).try_translate(TranslationRequest(**payload(["hi", "ml"])))
    assert response.results[0].code == "translation_failed"
    assert response.results[1].status == "ok"


def test_busy_reports_retry_after(client, auth_headers, monkeypatch):
    adapter = TranslationAdapter(MockTranslationProvider(), 1)
    monkeypatch.setattr("app.routers.translate.get_translator", lambda *args: adapter)
    with adapter.slots:
        response = client.post("/v1/translate", json=payload(), headers=auth_headers)
    assert response.status_code == 503
    assert response.headers["retry-after"] == "5"
    assert client.post("/v1/translate", json=payload(), headers=auth_headers).status_code == 200


def test_local_model_load_is_lazy_cached_and_pivots_through_english(monkeypatch):
    provider = IndicTrans2Provider("forward-sha", "reverse-sha")
    load = Mock(side_effect=lambda model_id: (
        object(), object(), ModelVersion(id=model_id, revision=provider.revisions[model_id]),
    ))
    inference = Mock(side_effect=lambda tokenizer, model, batch, source, target: batch)
    monkeypatch.setattr(provider, "_load_snapshot", load)
    monkeypatch.setattr(provider, "_infer", inference)
    adapter = TranslationAdapter(provider, 1)
    assert load.call_count == 0
    adapter.try_translate(TranslationRequest(**payload(["hi", "mr"])))
    assert load.call_count == 1
    result = adapter.try_translate(TranslationRequest(
        source_language="hi", target_languages=["bn"], texts={"content": "कृपया यहाँ आएँ।"},
    )).results[0]
    assert [(model.id, model.revision) for model in result.models] == [
        (INDIC_EN, "reverse-sha"), (EN_INDIC, "forward-sha"),
    ]
    assert load.call_count == 2
    assert [call.args[-2:] for call in inference.call_args_list[-2:]] == [
        ("hin_Deva", "eng_Latn"), ("eng_Latn", "ben_Beng"),
    ]


def test_deadline_releases_slot_and_does_not_return_truncated_results(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("app.translation.perf_counter", lambda: clock[0])
    provider = MockTranslationProvider()

    def slow(batch):
        clock[0] += 2
        return batch

    provider.for_pair = lambda *_: (slow, [])
    adapter = TranslationAdapter(provider, 1)
    request = TranslationRequest(**payload(), time_budget_seconds=1)
    assert adapter.try_translate(request).results[0].code == "translation_timeout"
    assert adapter.try_translate(TranslationRequest(**payload())).results[0].status == "ok"


def test_profile_reads_cache_without_loading_weights(client, auth_headers, monkeypatch, override_settings):
    override_settings.AI_TRANSLATION_PROVIDER = "indictrans2"
    provider = IndicTrans2Provider("main", "main")
    monkeypatch.setattr(provider, "_snapshot_path", lambda _: Path("a" * 40))
    load = Mock(side_effect=AssertionError("Profile lookup loaded weights"))
    monkeypatch.setattr(provider, "_load_snapshot", load)
    monkeypatch.setattr("app.routers.translate.configured_adapter", lambda _: TranslationAdapter(provider, 1))
    assert client.get("/v1/translation-profile").status_code == 401
    assert client.get("/v1/translation-profile", headers=auth_headers).json() == {
        "provider": "indictrans2", "revision": "a" * 40,
    }
    load.assert_not_called()


def test_translation_is_independent_of_gemini(client, auth_headers, override_settings, monkeypatch):
    override_settings.AI_PROVIDER = "gemini"
    override_settings.GEMINI_API_KEY = "unused-test-key"
    generation_provider = Mock(side_effect=AssertionError("Translation called the generation provider"))
    monkeypatch.setattr("app.routers.generate.get_provider", generation_provider)
    assert client.post("/v1/translate", json=payload(), headers=auth_headers).json()["results"][0]["status"] == "ok"
    generation_provider.assert_not_called()
