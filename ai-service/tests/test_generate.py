"""Campaign generation validation, schema, and content tests."""
import pytest
from fastapi import status
from app.prompts.campaign import build_campaign_prompt
from app.schemas.generation import GenerateCampaignRequest, PromptType


def test_generate_campaign_full_response_structure(client, auth_headers):
    """Test full structured response contains all required fields and channel variants."""
    payload = {
        "objective": "Urgent dengue prevention drive: inspect standing water and use nets",
        "category": "HEALTH_AWARENESS",
        "audience_profile": {
            "target_group": "Families with young children",
            "location": "Pune District, Maharashtra",
            "language": "en",
        },
        "channels": ["EMAIL", "SMS", "WHATSAPP"],
        "tone": "empathetic",
        "key_points": [
            "Check flower pots and coolers weekly",
            "Free testing available at primary health centers",
        ],
    }

    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK

    data = response.json()
    assert "campaign_title" in data and len(data["campaign_title"]) > 0
    assert "subject" in data and len(data["subject"]) > 0
    assert "content" in data and len(data["content"]) > 0
    assert data["category"] == "HEALTH_AWARENESS"
    assert data["provider"] == "mock"
    assert data["estimated_reading_time_seconds"] > 0

    # Variants validation
    variants = data["variants"]
    assert len(variants) == 3
    channel_map = {v["channel"]: v for v in variants}

    assert "SMS" in channel_map
    assert channel_map["SMS"]["char_count"] <= 160, "SMS variant must be <= 160 characters"

    assert "WHATSAPP" in channel_map
    assert "EMAIL" in channel_map
    assert channel_map["EMAIL"]["subject"] is not None

    # Placeholders check: must contain {{recipient_name}}, etc.
    assert "placeholders" in data
    assert any("recipient_name" in p for p in data["placeholders"])


@pytest.mark.parametrize("category", [
    "PUBLIC_AWARENESS",
    "HEALTH_AWARENESS",
    "EMERGENCY_ALERT",
    "EDUCATIONAL_NOTIFICATION",
    "ORGANIZATIONAL_ANNOUNCEMENT",
])
def test_all_five_sandesh_categories(client, auth_headers, category):
    """Verify that all five SANDESH campaign categories generate valid responses."""
    payload = {
        "objective": f"Test campaign for category {category}",
        "category": category,
        "channels": ["SMS"],
    }
    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["category"] == category


def test_generate_validation_empty_objective(client, auth_headers):
    """Empty objective string must return 422 Unprocessable Entity."""
    payload = {
        "objective": "    ",
        "category": "PUBLIC_AWARENESS",
    }
    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_generate_validation_short_objective(client, auth_headers):
    """Objective with fewer than 5 characters must return 422."""
    payload = {
        "objective": "abc",
        "category": "PUBLIC_AWARENESS",
    }
    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_generate_validation_invalid_category(client, auth_headers):
    """Invalid category must return 422."""
    payload = {
        "objective": "Clean water initiative",
        "category": "INVALID_CATEGORY_NAME",
    }
    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_generate_validation_invalid_channel(client, auth_headers):
    """Invalid channel name must return 422."""
    payload = {
        "objective": "Clean water initiative",
        "category": "PUBLIC_AWARENESS",
        "channels": ["TELEGRAM"],
    }
    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == 422


@pytest.mark.parametrize("prompt_type", list(PromptType))
def test_prompt_templates_are_versioned(client, auth_headers, prompt_type):
    payload = {
        "objective": "Share the opening date with residents.",
        "category": "PUBLIC_AWARENESS",
        "prompt_type": prompt_type.value,
        "channels": ["EMAIL", "PUSH", "WEB"],
    }
    prompt = build_campaign_prompt(GenerateCampaignRequest(**payload))
    assert f"Template: {prompt_type.value} v1" in prompt
    assert "- PUSH:" in prompt and "- EMAIL:" in prompt and "- WEB:" in prompt
    assert "- SMS:" not in prompt
    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["prompt_type"] == prompt_type.value
    assert response.json()["prompt_version"] == "1"
    assert [item["channel"] for item in response.json()["variants"]] == payload["channels"]


@pytest.mark.parametrize("extra", [
    {"prompt_type": "unknown"},
    {"channels": ["EMAIL", "EMAIL"]},
    {"audience_profile": {"language": "hi"}},
    {"key_points": [" "]},
    {"tone": "x" * 51},
    {"objective": "x" * 5001},
])
def test_generate_rejects_invalid_prompt_input(client, auth_headers, extra):
    payload = {"objective": "Campaign details", "category": "PUBLIC_AWARENESS", **extra}
    assert client.post("/v1/generate", json=payload, headers=auth_headers).status_code == 422
