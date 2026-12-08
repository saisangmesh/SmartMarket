"""Strict input validation and sanitization for MarketMate AI."""

from __future__ import annotations

import math
import re
from datetime import date
from typing import Any

from marketmate.config import (
    BRAND_VOICES,
    BUSINESS_CATEGORIES,
    CAMPAIGN_GOALS,
    CAMPAIGN_STATUSES,
    CONTENT_TONES,
    PLATFORMS,
)

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
WHITESPACE_RE = re.compile(r"\s+")


class ValidationError(ValueError):
    """Raised when incoming payload data fails validation."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


def sanitize_text(
    value: Any,
    field: str,
    *,
    min_len: int = 1,
    max_len: int = 200,
    required: bool = True,
) -> str:
    """Normalize whitespace, strip control characters, and enforce length bounds."""
    if value is None:
        text = ""
    elif isinstance(value, str):
        text = value
    else:
        raise ValidationError(f"{field} must be text.", field=field)

    cleaned = CONTROL_CHARS_RE.sub("", text)
    cleaned = WHITESPACE_RE.sub(" ", cleaned).strip()

    if required and len(cleaned) < min_len:
        if min_len <= 1:
            raise ValidationError(f"{field} is required.", field=field)
        raise ValidationError(f"{field} must be at least {min_len} characters.", field=field)

    if not required and len(cleaned) == 0:
        return ""

    if len(cleaned) > max_len:
        raise ValidationError(f"{field} must be at most {max_len} characters.", field=field)

    return cleaned


def validate_enum(value: Any, allowed: tuple[str, ...], field: str) -> str:
    """Validate that a string value belongs to an allowed set."""
    cleaned = sanitize_text(value, field, min_len=1, max_len=80, required=True)
    if cleaned not in allowed:
        raise ValidationError(
            f"{field} must be one of: {', '.join(allowed)}.",
            field=field,
        )
    return cleaned


def validate_number(
    value: Any,
    field: str,
    *,
    min_val: float = 0.0,
    max_val: float = 1_000_000.0,
    default: float | None = None,
    as_int: bool = False,
) -> float | int:
    """Parse and range-check numeric inputs."""
    if value is None or value == "":
        if default is not None:
            return int(default) if as_int else float(default)
        raise ValidationError(f"{field} is required.", field=field)

    if isinstance(value, bool):
        raise ValidationError(f"{field} must be a valid number.", field=field)
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValidationError(f"{field} must be a valid number.", field=field) from exc

    if not math.isfinite(parsed):
        raise ValidationError(f"{field} must be a finite number.", field=field)
    if as_int and not parsed.is_integer():
        raise ValidationError(f"{field} must be a whole number.", field=field)

    if parsed < min_val or parsed > max_val:
        raise ValidationError(
            f"{field} must be between {min_val:g} and {max_val:g}.",
            field=field,
        )

    if as_int:
        return int(round(parsed))
    return round(parsed, 2)


def validate_iso_date(value: Any, field: str) -> str:
    """Validate YYYY-MM-DD calendar date strings."""
    cleaned = sanitize_text(value, field, min_len=10, max_len=10, required=True)
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValidationError(f"{field} must be a valid date (YYYY-MM-DD).", field=field) from exc
    return cleaned


def validate_business_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and sanitize business profile fields."""
    if not isinstance(data, dict):
        raise ValidationError("Invalid request body.")

    return {
        "name": sanitize_text(data.get("name"), "Business name", min_len=2, max_len=90),
        "category": validate_enum(data.get("category"), BUSINESS_CATEGORIES, "Category"),
        "location": sanitize_text(data.get("location"), "Location", min_len=2, max_len=90),
        "brand_voice": validate_enum(data.get("brand_voice"), BRAND_VOICES, "Brand voice"),
        "target_area": sanitize_text(
            data.get("target_area"), "Target area", min_len=2, max_len=120
        ),
        "monthly_budget": validate_number(
            data.get("monthly_budget"), "Monthly budget", min_val=0.0, max_val=50_000.0, default=0.0
        ),
        "tagline": sanitize_text(data.get("tagline"), "Tagline", min_len=3, max_len=140),
        "description": sanitize_text(
            data.get("description"), "Description", min_len=0, max_len=400, required=False
        ),
    }


def validate_product_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and sanitize product or service fields."""
    if not isinstance(data, dict):
        raise ValidationError("Invalid request body.")

    price = validate_number(data.get("price"), "Price", min_val=0.01, max_val=100_000.0)
    cost = validate_number(data.get("cost"), "Unit cost", min_val=0.0, max_val=100_000.0, default=0.0)
    if cost > price:
        raise ValidationError("Unit cost cannot exceed selling price.", field="cost")

    in_stock_raw = data.get("in_stock", True)
    if isinstance(in_stock_raw, bool):
        in_stock = int(in_stock_raw)
    elif in_stock_raw in (0, 1, "0", "1"):
        in_stock = int(in_stock_raw)
    else:
        raise ValidationError("in_stock must be a boolean.", field="in_stock")

    return {
        "name": sanitize_text(data.get("name"), "Product name", min_len=2, max_len=90),
        "category": sanitize_text(data.get("category"), "Product category", min_len=2, max_len=50),
        "price": price,
        "cost": cost,
        "selling_points": sanitize_text(
            data.get("selling_points"), "Selling points", min_len=4, max_len=240
        ),
        "ideal_occasion": sanitize_text(
            data.get("ideal_occasion"), "Ideal occasion", min_len=2, max_len=120
        ),
        "in_stock": in_stock,
    }


def validate_content_request(data: dict[str, Any]) -> dict[str, Any]:
    """Validate content generation parameters."""
    if not isinstance(data, dict):
        raise ValidationError("Invalid request body.")

    product_id_raw = data.get("product_id")
    if product_id_raw in (None, ""):
        raise ValidationError("Please select a product or service.", field="product_id")

    product_id = validate_number(
        product_id_raw, "Product ID", min_val=1, max_val=1_000_000, as_int=True
    )

    return {
        "product_id": product_id,
        "platform": validate_enum(data.get("platform"), PLATFORMS, "Platform"),
        "goal": validate_enum(data.get("goal"), CAMPAIGN_GOALS, "Campaign goal"),
        "tone": validate_enum(data.get("tone"), CONTENT_TONES, "Tone"),
        "offer_highlight": sanitize_text(
            data.get("offer_highlight"), "Offer highlight", min_len=0, max_len=120, required=False
        ),
    }


def validate_campaign_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and sanitize campaign creation fields."""
    if not isinstance(data, dict):
        raise ValidationError("Invalid request body.")

    product_id = validate_number(
        data.get("product_id"), "Product", min_val=1, max_val=1_000_000, as_int=True
    )
    start_date = validate_iso_date(data.get("start_date"), "Start date")
    end_date = validate_iso_date(data.get("end_date"), "End date")
    if end_date < start_date:
        raise ValidationError("End date must be on or after the start date.", field="end_date")

    checklist_raw = data.get("checklist")
    checklist: list[dict[str, Any]] = []
    if checklist_raw is not None and not isinstance(checklist_raw, list):
        raise ValidationError("Checklist must be a list.", field="checklist")
    if isinstance(checklist_raw, list):
        if len(checklist_raw) > 10:
            raise ValidationError("Checklist cannot contain more than 10 steps.", field="checklist")
        for idx, item in enumerate(checklist_raw):
            if isinstance(item, dict):
                label = sanitize_text(
                    item.get("label"), f"Checklist step {idx + 1}", min_len=2, max_len=140
                )
                done = item.get("done", False)
                if not isinstance(done, bool):
                    raise ValidationError("Checklist done must be a boolean.", field=f"checklist[{idx}].done")
                checklist.append({"label": label, "done": done})
            elif isinstance(item, str) and item.strip():
                label = sanitize_text(item, f"Checklist step {idx + 1}", min_len=2, max_len=140)
                checklist.append({"label": label, "done": False})
            else:
                raise ValidationError("Invalid checklist item.", field=f"checklist[{idx}]")

    return {
        "title": sanitize_text(data.get("title"), "Campaign title", min_len=3, max_len=100),
        "product_id": product_id,
        "audience_name": sanitize_text(
            data.get("audience_name"), "Target audience", min_len=2, max_len=90
        ),
        "offer_title": sanitize_text(
            data.get("offer_title"), "Offer or angle", min_len=2, max_len=120
        ),
        "channel": validate_enum(data.get("channel"), PLATFORMS, "Primary channel"),
        "goal": validate_enum(data.get("goal"), CAMPAIGN_GOALS, "Campaign goal"),
        "start_date": start_date,
        "end_date": end_date,
        "budget": validate_number(data.get("budget"), "Budget", min_val=0.0, max_val=50_000.0, default=0.0),
        "status": validate_enum(data.get("status", "Planned"), CAMPAIGN_STATUSES, "Status"),
        "checklist": checklist,
    }


def validate_campaign_update_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Validate partial updates to campaign status, checklist, or sample metrics."""
    if not isinstance(data, dict):
        raise ValidationError("Invalid request body.")

    result: dict[str, Any] = {}
    if "status" in data:
        result["status"] = validate_enum(data["status"], CAMPAIGN_STATUSES, "Status")

    if "checklist" in data:
        if not isinstance(data["checklist"], list):
            raise ValidationError("Checklist must be a list.", field="checklist")
        if len(data["checklist"]) > 12:
            raise ValidationError("Checklist cannot contain more than 12 items.", field="checklist")
        cleaned_list = []
        for idx, item in enumerate(data["checklist"]):
            if not isinstance(item, dict):
                raise ValidationError("Invalid checklist item.", field=f"checklist[{idx}]")
            label = sanitize_text(
                item.get("label"), f"Checklist item {idx + 1}", min_len=2, max_len=140
            )
            done = item.get("done", False)
            if not isinstance(done, bool):
                raise ValidationError("Checklist done must be a boolean.", field=f"checklist[{idx}].done")
            cleaned_list.append({"label": label, "done": done})
        result["checklist"] = cleaned_list

    if "sample_impressions" in data:
        result["sample_impressions"] = validate_number(
            data["sample_impressions"], "Impressions", min_val=0, max_val=10_000_000, as_int=True
        )
    if "sample_clicks" in data:
        result["sample_clicks"] = validate_number(
            data["sample_clicks"], "Clicks", min_val=0, max_val=10_000_000, as_int=True
        )
    if "sample_redemptions" in data:
        result["sample_redemptions"] = validate_number(
            data["sample_redemptions"], "Redemptions", min_val=0, max_val=1_000_000, as_int=True
        )
    if "sample_revenue" in data:
        result["sample_revenue"] = validate_number(
            data["sample_revenue"], "Sample revenue", min_val=0.0, max_val=10_000_000.0
        )

    if not result:
        raise ValidationError("No valid fields provided for update.")

    return result
