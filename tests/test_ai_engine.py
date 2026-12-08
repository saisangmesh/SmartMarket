"""Unit tests for MarketMate AI deterministic content and recommendation engine."""

from marketmate.ai_engine import (
    DEMO_ENGINE_LABEL,
    analyze_performance_and_suggestions,
    generate_marketing_content,
    recommend_customer_groups,
    recommend_promotional_offers,
)


SAMPLE_BUSINESS = {
    "name": "Bean & Leaf",
    "category": "Cafe & Bakery",
    "location": "Cedar Ave, Midtown",
    "brand_voice": "Warm & Neighborly",
    "target_area": "2 km radius",
}

SAMPLE_PRODUCTS = [
    {
        "id": 1,
        "name": "Honey Oat Cortado",
        "category": "Coffee",
        "price": 5.50,
        "cost": 1.50,
        "selling_points": "Double espresso balanced with toasted honey and oat milk",
        "ideal_occasion": "Morning commute",
    },
    {
        "id": 2,
        "name": "Almond Croissant Box",
        "category": "Bakery",
        "price": 18.00,
        "cost": 6.00,
        "selling_points": "Four crisp twice-baked croissants with house frangipane",
        "ideal_occasion": "Weekend hosting",
    },
]


def test_generate_marketing_content_uses_demo_engine_without_api_keys(monkeypatch):
    monkeypatch.delenv("MARKETMATE_AI_API_KEY", raising=False)
    monkeypatch.delenv("MARKETMATE_AI_API_URL", raising=False)

    result = generate_marketing_content(
        SAMPLE_BUSINESS,
        SAMPLE_PRODUCTS[0],
        platform="Instagram",
        goal="Increase Foot Traffic",
        tone="Warm & Inviting",
        offer_highlight="Free oat upgrade before 9 AM",
    )

    assert result["engine_mode"] == DEMO_ENGINE_LABEL
    assert "Bean & Leaf" in result["caption"]
    assert "Honey Oat Cortado" in result["caption"]
    assert "Free oat upgrade before 9 AM" in result["caption"]
    assert "#" in result["hashtags"]
    assert len(result["short_message"]) <= 220


def test_generate_marketing_content_x_short_post_stays_compact(monkeypatch):
    monkeypatch.delenv("MARKETMATE_AI_API_KEY", raising=False)
    result = generate_marketing_content(
        SAMPLE_BUSINESS,
        SAMPLE_PRODUCTS[1],
        platform="X / Short Post",
        goal="Promote New Launch",
        tone="Concise & Clear",
    )
    assert len(result["caption"]) <= 270


def test_recommend_customer_groups_returns_enriched_segments():
    groups = recommend_customer_groups(SAMPLE_BUSINESS, SAMPLE_PRODUCTS)
    assert len(groups) == 3
    assert all(g["recommended_product_id"] in (1, 2) for g in groups)
    assert any("Cedar Ave" in g["fit_reason"] for g in groups)


def test_recommend_promotional_offers_includes_margin_notes():
    offers = recommend_promotional_offers(SAMPLE_BUSINESS, SAMPLE_PRODUCTS)
    assert len(offers) == 3
    assert any("Est. gross profit" in o["margin_note"] for o in offers)


def test_analyze_performance_generates_actionable_suggestions():
    campaigns = [
        {
            "id": 10,
            "title": "Slow-Hour Cortado",
            "channel": "Instagram",
            "status": "Active",
            "product_id": 1,
            "budget": 40.0,
            "sample_impressions": 1000,
            "sample_clicks": 25,  # 2.5% CTR -> triggers CTR attention tip
            "sample_redemptions": 12,
            "sample_revenue": 66.0,
            "checklist": [{"label": "Post reel", "done": True}, {"label": "Counter sign", "done": False}],
        },
        {
            "id": 11,
            "title": "Weekend Box Pre-Order",
            "channel": "WhatsApp Broadcast",
            "status": "Completed",
            "product_id": 2,
            "budget": 20.0,
            "sample_impressions": 400,
            "sample_clicks": 80,
            "sample_redemptions": 20,  # 25% conversion -> triggers simplify redemption tip
            "sample_revenue": 360.0,
            "checklist": [{"label": "Send broadcast", "done": True}],
        },
    ]

    report = analyze_performance_and_suggestions(SAMPLE_BUSINESS, campaigns, SAMPLE_PRODUCTS)
    assert report["is_sample_data"] is True
    assert report["summary"]["total_impressions"] == 1400
    assert report["summary"]["total_clicks"] == 105
    assert report["summary"]["total_redemptions"] == 32
    assert any("CTR" in s["metric_evidence"] for s in report["suggestions"])
    assert any("remaining launch step" in s["title"] for s in report["suggestions"])


def test_external_ai_malformed_response_falls_back_to_local_engine(monkeypatch):
    import io
    import json as _json
    import urllib.request

    from marketmate import ai_engine

    def fake_config():
        return {
            "configured": True,
            "api_url": "https://example.invalid/v1/chat",
            "api_key": "test-key",
            "model": "test-model",
        }

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    # Model returns valid JSON that is not an object (a list): must not crash.
    body = _json.dumps({"choices": [{"message": {"content": "[1, 2, 3]"}}]}).encode()
    monkeypatch.setattr(ai_engine, "get_ai_config", fake_config)
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: FakeResponse(body))

    result = generate_marketing_content(
        SAMPLE_BUSINESS,
        SAMPLE_PRODUCTS[0],
        platform="Instagram",
        goal="Boost Weekday Sales",
        tone="Warm & Inviting",
    )
    assert result["engine_mode"] == DEMO_ENGINE_LABEL


def test_external_ai_rejects_non_https_endpoint(monkeypatch):
    from marketmate.ai_engine import _try_external_ai_generation

    result = _try_external_ai_generation(
        {"api_url": "http://example.com/v1/chat", "api_key": "secret", "model": "test"},
        business=SAMPLE_BUSINESS,
        product=SAMPLE_PRODUCTS[0],
        platform="Instagram",
        goal="Increase Foot Traffic",
        tone="Warm & Inviting",
        offer_highlight="",
    )
    assert result is None


def test_external_ai_rejects_credentials_embedded_in_endpoint():
    from marketmate.ai_engine import _try_external_ai_generation

    result = _try_external_ai_generation(
        {"api_url": "https://user:pass@example.com/v1/chat", "api_key": "secret", "model": "test"},
        business=SAMPLE_BUSINESS,
        product=SAMPLE_PRODUCTS[0],
        platform="Instagram",
        goal="Increase Foot Traffic",
        tone="Warm & Inviting",
        offer_highlight="",
    )
    assert result is None
