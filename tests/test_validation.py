"""Unit tests for MarketMate AI input validation and sanitization."""

import pytest

from marketmate.validation import (
    ValidationError,
    sanitize_text,
    validate_business_payload,
    validate_campaign_payload,
    validate_content_request,
    validate_product_payload,
)


def test_sanitize_text_strips_control_chars_and_collapses_spaces():
    cleaned = sanitize_text("  Sunny\x00   Cafe \n Bakery  ", "Name", min_len=2, max_len=50)
    assert cleaned == "Sunny Cafe Bakery"


def test_sanitize_text_enforces_required_and_max_length():
    with pytest.raises(ValidationError) as exc:
        sanitize_text("   ", "Business name", min_len=2)
    assert exc.value.field == "Business name"

    with pytest.raises(ValidationError):
        sanitize_text("A" * 25, "Tag", max_len=10)


def test_validate_business_payload_rejects_unknown_category():
    with pytest.raises(ValidationError) as exc:
        validate_business_payload(
            {
                "name": "Corner Bookshop",
                "category": "Invalid Category",
                "location": "Maple St",
                "brand_voice": "Warm & Neighborly",
                "target_area": "2 km",
                "monthly_budget": 50,
                "tagline": "Books & tea",
            }
        )
    assert exc.value.field == "Category"


def test_validate_product_payload_rejects_cost_exceeding_price():
    with pytest.raises(ValidationError) as exc:
        validate_product_payload(
            {
                "name": "Matcha Tart",
                "category": "Dessert",
                "price": 4.00,
                "cost": 5.50,
                "selling_points": "Crisp shell with ceremonial matcha",
                "ideal_occasion": "Afternoon tea",
            }
        )
    assert exc.value.field == "cost"


def test_validate_campaign_payload_rejects_end_date_before_start_date():
    with pytest.raises(ValidationError) as exc:
        validate_campaign_payload(
            {
                "title": "Spring Sale",
                "product_id": 1,
                "audience_name": "Locals",
                "offer_title": "10% Off",
                "channel": "Instagram",
                "goal": "Increase Foot Traffic",
                "start_date": "2026-12-15",
                "end_date": "2026-12-10",
                "budget": 20,
            }
        )
    assert exc.value.field == "end_date"


def test_validate_content_request_accepts_valid_payload():
    cleaned = validate_content_request(
        {
            "product_id": "2",
            "platform": "WhatsApp Broadcast",
            "goal": "Drive Repeat Orders",
            "tone": "Warm & Inviting",
            "offer_highlight": "  2 for $13  ",
        }
    )
    assert cleaned["product_id"] == 2
    assert cleaned["offer_highlight"] == "2 for $13"


def test_product_in_stock_parses_boolean_strings_strictly():
    payload = {
        "name": "Matcha Tart",
        "category": "Dessert",
        "price": 4.00,
        "cost": 1.50,
        "selling_points": "Crisp shell with ceremonial matcha",
        "ideal_occasion": "Afternoon tea",
        "in_stock": "false",
    }
    with pytest.raises(ValidationError) as exc:
        validate_product_payload(payload)
    assert exc.value.field == "in_stock"

    payload["in_stock"] = False
    assert validate_product_payload(payload)["in_stock"] == 0


def test_integer_fields_reject_fractional_values_instead_of_rounding():
    from marketmate.validation import validate_number

    with pytest.raises(ValidationError, match="whole number"):
        validate_number(1.8, "Product ID", min_val=1, as_int=True)


def test_numeric_validation_rejects_infinity_nan_and_booleans():
    from marketmate.validation import validate_number

    for value in (float("inf"), float("-inf"), float("nan"), True):
        with pytest.raises(ValidationError):
            validate_number(value, "Budget")


def test_campaign_checklist_requires_real_boolean_values():
    payload = {
        "title": "Weekend Launch", "product_id": 1, "audience_name": "Local families",
        "offer_title": "Launch bundle", "channel": "Instagram", "goal": "Build Local Awareness",
        "start_date": "2026-12-10", "end_date": "2026-12-12", "budget": 20,
        "checklist": [{"label": "Prepare launch post", "done": "false"}],
    }
    with pytest.raises(ValidationError, match="must be a boolean"):
        validate_campaign_payload(payload)


def test_campaign_update_checklist_requires_real_boolean_values():
    from marketmate.validation import validate_campaign_update_payload

    with pytest.raises(ValidationError, match="must be a boolean"):
        validate_campaign_update_payload({"checklist": [{"label": "Publish post", "done": "false"}]})


def test_campaign_checklist_limit_is_rejected_not_silently_truncated():
    payload = {
        "title": "Weekend Launch", "product_id": 1, "audience_name": "Local families",
        "offer_title": "Launch bundle", "channel": "Instagram", "goal": "Build Local Awareness",
        "start_date": "2026-12-10", "end_date": "2026-12-12", "budget": 20,
        "checklist": [f"Step {i}" for i in range(11)],
    }
    with pytest.raises(ValidationError, match="more than 10"):
        validate_campaign_payload(payload)
