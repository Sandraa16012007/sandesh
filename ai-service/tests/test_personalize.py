from unittest.mock import Mock

import pytest


@pytest.fixture
def draft():
    return {
        "category": "HEALTH_AWARENESS",
        "audiences": [{"group": "students", "basis": "segment_filter"},
                      {"group": "healthcare_workers", "basis": "aggregate"}],
        "texts": {
            "campaign_title": "Clinic hours",
            "subject": "Clinic schedule",
            "content": "For further information, {{ recipient_name }}, check https://example.org/clinic. Open at 10 AM.",
            "SMS.content": "Visit at 10 AM.",
            "PUSH.content": "A" * 100,
        },
    }


def test_local_personalization_differs_by_audience_without_provider_calls(
    client, auth_headers, draft, override_settings, test_limiter, monkeypatch,
):
    override_settings.AI_PROVIDER = "gemini"
    provider = Mock(side_effect=AssertionError("Local mode must not open a provider"))
    quota = Mock(side_effect=AssertionError("Local mode must not spend quota"))
    monkeypatch.setattr("app.routers.generate.get_provider", provider)
    monkeypatch.setattr(test_limiter, "check_and_record_attempt", quota)
    result = client.post("/v1/personalize", json=draft, headers=auth_headers)
    assert result.status_code == 200, result.json()
    response = result.json()
    assert response["method"] == "local" and response["rules_version"] == 1
    student, worker = response["results"]
    assert (student["target"], worker["target"]) == (1, 2)
    assert student["texts"]["content"].startswith("Start here for the key details in this health update.\n\nFor more")
    assert worker["texts"]["content"].startswith("Review this health update")
    assert "For further information," in worker["texts"]["content"]
    for row in (student, worker):
        texts = row["texts"]
        assert "{{ recipient_name }}, check https://example.org/clinic. Open at 10 AM." in texts["content"]
        assert texts["SMS.content"].endswith("Visit at 10 AM.") and len(texts["SMS.content"]) <= 160
        assert texts["PUSH.content"] == draft["texts"]["PUSH.content"]
        assert texts["campaign_title"] == "Clinic hours" and texts["subject"] == "Clinic schedule"
    provider.assert_not_called()
    quota.assert_not_called()


@pytest.mark.parametrize(("category", "topic"), [
    ("PUBLIC_AWARENESS", "community update"), ("ORGANIZATIONAL_ANNOUNCEMENT", "organization update"),
    ("EDUCATIONAL_NOTIFICATION", "education notice"), ("EMERGENCY_ALERT", None),
])
def test_category_rules(client, auth_headers, draft, category, topic):
    draft["category"] = category
    result = client.post("/v1/personalize", json=draft, headers=auth_headers)
    assert result.status_code == 200
    for row in result.json()["results"]:
        if topic is None:
            assert row["texts"] == draft["texts"]
        else:
            assert topic in row["texts"]["content"]


@pytest.mark.parametrize("invalid", [
    {"audiences": []}, {"audiences": [{"group": "students", "basis": "aggregate", "name": "Private name"}]},
    {"audiences": [{"group": "Private name", "basis": "general"}]},
    {"method": "gemini"}, {"texts": {"content": "Private name"}},
])
def test_internal_validation_does_not_echo_inputs(client, auth_headers, draft, invalid):
    result = client.post("/v1/personalize", json={**draft, **invalid}, headers=auth_headers)
    assert result.status_code == 422
    assert result.json() == {"detail": "Invalid personalization request."}


def test_internal_authentication(client, draft):
    assert client.post("/v1/personalize", json=draft).status_code == 401
