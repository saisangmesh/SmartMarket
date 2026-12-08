"""Integration tests for MarketMate AI Flask routes and SQLite persistence."""

import pytest

from marketmate import create_app


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_marketmate.db"
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "SEED_DEMO_DATA": True,
        }
    )
    with app.test_client() as test_client:
        yield test_client


def test_index_and_security_headers(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"MarketMate AI" in resp.data
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert "script-src 'self'" in resp.headers.get("Content-Security-Policy", "")


def test_bootstrap_returns_demo_seed_data_and_business_model_meta(client):
    resp = client.get("/api/bootstrap")
    assert resp.status_code == 200
    data = resp.get_json()

    assert data["business"]["name"] == "Roast & Crumb Bakery Cafe"
    assert len(data["products"]) >= 3
    assert len(data["campaigns"]) >= 2
    assert len(data["recommendations"]["audiences"]) == 3
    assert len(data["recommendations"]["offers"]) == 3
    assert data["analytics"]["is_sample_data"] is True
    assert len(data["meta"]["competitors"]) >= 3
    assert len(data["meta"]["revenue_tiers"]) == 3
    assert data["meta"]["ai_configured"] is False


def test_end_to_end_owner_workflow(client):
    # 1. Update business profile
    biz_resp = client.put(
        "/api/business",
        json={
            "name": "Green Spoon Kitchen",
            "category": "Restaurant & Food",
            "location": "Elmwood Park",
            "brand_voice": "Craft & Artisanal",
            "target_area": "Within 4 km",
            "monthly_budget": 150,
            "tagline": "Wholesome weekday bowls & family dinners",
            "description": "Neighborhood kitchen cooking seasonal grain bowls.",
        },
    )
    assert biz_resp.status_code == 200
    assert biz_resp.get_json()["business"]["name"] == "Green Spoon Kitchen"

    # 2. Add a product
    prod_resp = client.post(
        "/api/products",
        json={
            "name": "Herb Roasted Chicken Bowl",
            "category": "Lunch Bowl",
            "price": 13.50,
            "cost": 4.50,
            "selling_points": "Warm farro, roasted chicken, tahini lemon dressing",
            "ideal_occasion": "Weekday lunch",
            "in_stock": True,
        },
    )
    assert prod_resp.status_code == 201
    product_id = prod_resp.get_json()["product"]["id"]

    # 3. Generate social content for that product
    content_resp = client.post(
        "/api/content/generate",
        json={
            "product_id": product_id,
            "platform": "WhatsApp Broadcast",
            "goal": "Boost Weekday Sales",
            "tone": "Warm & Inviting",
            "offer_highlight": "Free sparkling tea with lunch before 1 PM",
        },
    )
    assert content_resp.status_code == 201
    generated = content_resp.get_json()["content"]
    assert "Green Spoon Kitchen" in generated["caption"]
    assert "Herb Roasted Chicken Bowl" in generated["caption"]

    # 4. Plan a campaign
    camp_resp = client.post(
        "/api/campaigns",
        json={
            "title": "Weekday Office Lunch Drop",
            "product_id": product_id,
            "audience_name": "Nearby Office Lunch Crowd",
            "offer_title": "Free sparkling tea before 1 PM",
            "channel": "WhatsApp Broadcast",
            "goal": "Boost Weekday Sales",
            "start_date": "2026-12-10",
            "end_date": "2026-12-24",
            "budget": 30,
        },
    )
    assert camp_resp.status_code == 201
    camp = camp_resp.get_json()["campaign"]
    assert len(camp["checklist"]) == 4

    # 5. Update sample metrics & verify analytics suggestions recalculate
    patch_resp = client.patch(
        f"/api/campaigns/{camp['id']}",
        json={
            "status": "Active",
            "sample_impressions": 800,
            "sample_clicks": 16,
            "sample_redemptions": 4,
            "sample_revenue": 54.0,
        },
    )
    assert patch_resp.status_code == 200
    analytics = patch_resp.get_json()["analytics"]
    assert analytics["is_sample_data"] is True
    assert len(analytics["suggestions"]) >= 1


def test_validation_errors_return_400_without_crashing(client):
    resp = client.put(
        "/api/business",
        json={
            "name": "",
            "category": "Cafe & Bakery",
            "location": "Oak St",
            "brand_voice": "Warm & Neighborly",
            "target_area": "Local",
            "tagline": "Good coffee",
        },
    )
    assert resp.status_code == 400
    assert "Business name" in resp.get_json()["error"]


def test_reset_demo_restores_initial_business(client):
    client.put(
        "/api/business",
        json={
            "name": "Temp Name",
            "category": "Local Retail Shop",
            "location": "Test",
            "brand_voice": "Direct & Value-Focused",
            "target_area": "1 km",
            "monthly_budget": 10,
            "tagline": "Temp tagline",
        },
    )
    reset_resp = client.post("/api/demo/reset", json={})
    assert reset_resp.status_code == 200
    assert reset_resp.get_json()["business"]["name"] == "Roast & Crumb Bakery Cafe"
