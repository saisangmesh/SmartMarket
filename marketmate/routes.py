"""HTTP routes and JSON API endpoints for MarketMate AI."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from flask import Blueprint, current_app, jsonify, render_template, request

from marketmate.ai_engine import (
    DEMO_ENGINE_LABEL,
    LIVE_ENGINE_LABEL,
    analyze_performance_and_suggestions,
    build_default_campaign_checklist,
    generate_marketing_content,
    recommend_customer_groups,
    recommend_promotional_offers,
)
from marketmate.config import (
    BRAND_VOICES,
    BUSINESS_CATEGORIES,
    CAMPAIGN_GOALS,
    CAMPAIGN_STATUSES,
    COMPETITOR_COMPARISON,
    CONTENT_TONES,
    GROWTH_PATH,
    PLATFORMS,
    REVENUE_TIERS,
    get_ai_config,
)
from marketmate.db import get_connection, reset_demo_data
from marketmate.validation import (
    ValidationError,
    validate_business_payload,
    validate_campaign_payload,
    validate_campaign_update_payload,
    validate_content_request,
    validate_product_payload,
)

bp = Blueprint("marketmate", __name__)


def _db_path() -> Path:
    return Path(current_app.config["DATABASE_PATH"])


def _row_to_business(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def _row_to_product(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    item["in_stock"] = bool(item["in_stock"])
    return item


def _row_to_campaign(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    try:
        item["checklist"] = json.loads(item.pop("checklist_json", "[]"))
    except json.JSONDecodeError:
        item["checklist"] = []
    return item


def _fetch_state(conn: sqlite3.Connection) -> dict[str, Any]:
    biz_row = conn.execute("SELECT * FROM business_profile WHERE id = 1").fetchone()
    business = _row_to_business(biz_row) or {
        "id": 1,
        "name": "My Local Business",
        "category": BUSINESS_CATEGORIES[0],
        "location": "Main Street",
        "brand_voice": BRAND_VOICES[0],
        "target_area": "Local neighborhood",
        "monthly_budget": 0.0,
        "tagline": "Quality products for our neighborhood.",
        "description": "",
    }

    prod_rows = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    products = [_row_to_product(r) for r in prod_rows]

    camp_rows = conn.execute(
        """
        SELECT c.*, COALESCE(p.name, 'General Storefront') AS product_name
        FROM campaigns c
        LEFT JOIN products p ON c.product_id = p.id
        ORDER BY c.id DESC
        """
    ).fetchall()
    campaigns = [_row_to_campaign(r) for r in camp_rows]

    content_rows = conn.execute(
        """
        SELECT gc.*, COALESCE(p.name, 'Selected Product') AS product_name
        FROM generated_contents gc
        LEFT JOIN products p ON gc.product_id = p.id
        ORDER BY gc.id DESC
        LIMIT 25
        """
    ).fetchall()
    contents = [dict(r) for r in content_rows]

    audiences = recommend_customer_groups(business, products)
    offers = recommend_promotional_offers(business, products)
    analytics = analyze_performance_and_suggestions(business, campaigns, products)

    ai_cfg = get_ai_config()
    engine_label = (
        f"{LIVE_ENGINE_LABEL} ({ai_cfg['model']})" if ai_cfg["configured"] else DEMO_ENGINE_LABEL
    )

    return {
        "business": business,
        "products": products,
        "campaigns": campaigns,
        "contents": contents,
        "recommendations": {
            "audiences": audiences,
            "offers": offers,
        },
        "analytics": analytics,
        "meta": {
            "categories": list(BUSINESS_CATEGORIES),
            "brand_voices": list(BRAND_VOICES),
            "platforms": list(PLATFORMS),
            "goals": list(CAMPAIGN_GOALS),
            "tones": list(CONTENT_TONES),
            "statuses": list(CAMPAIGN_STATUSES),
            "ai_configured": bool(ai_cfg["configured"]),
            "engine_label": engine_label,
            "competitors": COMPETITOR_COMPARISON,
            "revenue_tiers": REVENUE_TIERS,
            "growth_path": GROWTH_PATH,
        },
    }


def _json_body() -> dict[str, Any]:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    return data


@bp.errorhandler(ValidationError)
def handle_validation_error(err: ValidationError):
    return jsonify({"error": err.message, "field": err.field}), 400


@bp.route("/", methods=["GET"])
def index():
    """Serve the MarketMate AI application shell."""
    return render_template("index.html")


@bp.route("/api/health", methods=["GET"])
def health():
    """Lightweight health check endpoint."""
    return jsonify({"status": "ok", "app": "MarketMate AI"})


@bp.route("/api/bootstrap", methods=["GET"])
def bootstrap():
    """Return full initial workspace state in a single request."""
    with get_connection(_db_path()) as conn:
        state = _fetch_state(conn)
    return jsonify(state)


@bp.route("/api/business", methods=["PUT"])
def update_business():
    """Create or update the business profile and refresh recommendations."""
    cleaned = validate_business_payload(_json_body())
    with get_connection(_db_path()) as conn:
        existing = conn.execute("SELECT id FROM business_profile WHERE id = 1").fetchone()
        if existing:
            conn.execute(
                """
                UPDATE business_profile
                SET name = ?, category = ?, location = ?, brand_voice = ?,
                    target_area = ?, monthly_budget = ?, tagline = ?, description = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = 1
                """,
                (
                    cleaned["name"],
                    cleaned["category"],
                    cleaned["location"],
                    cleaned["brand_voice"],
                    cleaned["target_area"],
                    cleaned["monthly_budget"],
                    cleaned["tagline"],
                    cleaned["description"],
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO business_profile (
                    id, name, category, location, brand_voice, target_area,
                    monthly_budget, tagline, description
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cleaned["name"],
                    cleaned["category"],
                    cleaned["location"],
                    cleaned["brand_voice"],
                    cleaned["target_area"],
                    cleaned["monthly_budget"],
                    cleaned["tagline"],
                    cleaned["description"],
                ),
            )
        state = _fetch_state(conn)

    return jsonify(
        {
            "business": state["business"],
            "recommendations": state["recommendations"],
            "analytics": state["analytics"],
        }
    )


@bp.route("/api/products", methods=["POST"])
def create_product():
    """Create a new product or service."""
    cleaned = validate_product_payload(_json_body())
    with get_connection(_db_path()) as conn:
        cur = conn.execute(
            """
            INSERT INTO products (
                name, category, price, cost, selling_points, ideal_occasion, in_stock
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cleaned["name"],
                cleaned["category"],
                cleaned["price"],
                cleaned["cost"],
                cleaned["selling_points"],
                cleaned["ideal_occasion"],
                cleaned["in_stock"],
            ),
        )
        new_id = int(cur.lastrowid)
        state = _fetch_state(conn)

    created = next((p for p in state["products"] if p["id"] == new_id), None)
    return (
        jsonify(
            {
                "product": created,
                "products": state["products"],
                "recommendations": state["recommendations"],
                "analytics": state["analytics"],
            }
        ),
        201,
    )


@bp.route("/api/products/<int:product_id>", methods=["PUT"])
def update_product(product_id: int):
    """Update an existing product or service."""
    cleaned = validate_product_payload(_json_body())
    with get_connection(_db_path()) as conn:
        cur = conn.execute(
            """
            UPDATE products
            SET name = ?, category = ?, price = ?, cost = ?,
                selling_points = ?, ideal_occasion = ?, in_stock = ?
            WHERE id = ?
            """,
            (
                cleaned["name"],
                cleaned["category"],
                cleaned["price"],
                cleaned["cost"],
                cleaned["selling_points"],
                cleaned["ideal_occasion"],
                cleaned["in_stock"],
                product_id,
            ),
        )
        if cur.rowcount == 0:
            return jsonify({"error": "Product not found."}), 404
        state = _fetch_state(conn)

    updated = next((p for p in state["products"] if p["id"] == product_id), None)
    return jsonify(
        {
            "product": updated,
            "products": state["products"],
            "recommendations": state["recommendations"],
            "analytics": state["analytics"],
        }
    )


@bp.route("/api/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id: int):
    """Delete a product or service."""
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        if cur.rowcount == 0:
            return jsonify({"error": "Product not found."}), 404
        state = _fetch_state(conn)

    return jsonify(
        {
            "products": state["products"],
            "campaigns": state["campaigns"],
            "recommendations": state["recommendations"],
            "analytics": state["analytics"],
        }
    )


@bp.route("/api/content/generate", methods=["POST"])
def generate_content():
    """Generate promotional captions and short messages for a product."""
    cleaned = validate_content_request(_json_body())
    with get_connection(_db_path()) as conn:
        biz_row = conn.execute("SELECT * FROM business_profile WHERE id = 1").fetchone()
        prod_row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (cleaned["product_id"],)
        ).fetchone()
        if not prod_row:
            return jsonify({"error": "Selected product does not exist."}), 404

        business = _row_to_business(biz_row) or {
            "name": "Local Shop",
            "category": BUSINESS_CATEGORIES[0],
            "location": "Neighborhood",
            "brand_voice": BRAND_VOICES[0],
        }
        product = _row_to_product(prod_row)

        generated = generate_marketing_content(
            business,
            product,
            platform=cleaned["platform"],
            goal=cleaned["goal"],
            tone=cleaned["tone"],
            offer_highlight=cleaned["offer_highlight"],
        )

        cur = conn.execute(
            """
            INSERT INTO generated_contents (
                product_id, platform, goal, tone, offer_highlight,
                headline, caption, hashtags, cta, short_message, engine_mode
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product["id"],
                cleaned["platform"],
                cleaned["goal"],
                cleaned["tone"],
                cleaned["offer_highlight"],
                generated["headline"],
                generated["caption"],
                generated["hashtags"],
                generated["cta"],
                generated["short_message"],
                generated["engine_mode"],
            ),
        )
        new_id = int(cur.lastrowid)
        state = _fetch_state(conn)

    created = next((c for c in state["contents"] if c["id"] == new_id), None)
    return jsonify({"content": created, "contents": state["contents"]}), 201


@bp.route("/api/content/<int:content_id>", methods=["DELETE"])
def delete_content(content_id: int):
    """Delete a saved generated content draft."""
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM generated_contents WHERE id = ?", (content_id,))
        if cur.rowcount == 0:
            return jsonify({"error": "Content draft not found."}), 404
        state = _fetch_state(conn)

    return jsonify({"contents": state["contents"]})


@bp.route("/api/campaigns", methods=["POST"])
def create_campaign():
    """Create a marketing campaign for a product and target audience."""
    cleaned = validate_campaign_payload(_json_body())
    with get_connection(_db_path()) as conn:
        prod_row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (cleaned["product_id"],)
        ).fetchone()
        if not prod_row:
            return jsonify({"error": "Selected product does not exist."}), 404

        checklist = cleaned["checklist"] or build_default_campaign_checklist(
            cleaned["channel"], cleaned["goal"], prod_row["name"]
        )

        cur = conn.execute(
            """
            INSERT INTO campaigns (
                title, product_id, audience_name, offer_title, channel, goal,
                start_date, end_date, budget, status, checklist_json,
                sample_impressions, sample_clicks, sample_redemptions, sample_revenue
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0.0)
            """,
            (
                cleaned["title"],
                cleaned["product_id"],
                cleaned["audience_name"],
                cleaned["offer_title"],
                cleaned["channel"],
                cleaned["goal"],
                cleaned["start_date"],
                cleaned["end_date"],
                cleaned["budget"],
                cleaned["status"],
                json.dumps(checklist),
            ),
        )
        new_id = int(cur.lastrowid)
        state = _fetch_state(conn)

    created = next((c for c in state["campaigns"] if c["id"] == new_id), None)
    return (
        jsonify(
            {
                "campaign": created,
                "campaigns": state["campaigns"],
                "analytics": state["analytics"],
            }
        ),
        201,
    )


@bp.route("/api/campaigns/<int:campaign_id>", methods=["PATCH"])
def update_campaign(campaign_id: int):
    """Update campaign checklist, status, or sample analytics values."""
    cleaned = validate_campaign_update_payload(_json_body())
    with get_connection(_db_path()) as conn:
        existing = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Campaign not found."}), 404

        updates: list[str] = []
        params: list[Any] = []
        for field in (
            "status",
            "sample_impressions",
            "sample_clicks",
            "sample_redemptions",
            "sample_revenue",
        ):
            if field in cleaned:
                updates.append(f"{field} = ?")
                params.append(cleaned[field])

        if "checklist" in cleaned:
            updates.append("checklist_json = ?")
            params.append(json.dumps(cleaned["checklist"]))

        params.append(campaign_id)
        conn.execute(f"UPDATE campaigns SET {', '.join(updates)} WHERE id = ?", params)
        state = _fetch_state(conn)

    updated = next((c for c in state["campaigns"] if c["id"] == campaign_id), None)
    return jsonify(
        {
            "campaign": updated,
            "campaigns": state["campaigns"],
            "analytics": state["analytics"],
        }
    )


@bp.route("/api/campaigns/<int:campaign_id>", methods=["DELETE"])
def delete_campaign(campaign_id: int):
    """Delete a campaign."""
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))
        if cur.rowcount == 0:
            return jsonify({"error": "Campaign not found."}), 404
        state = _fetch_state(conn)

    return jsonify({"campaigns": state["campaigns"], "analytics": state["analytics"]})


@bp.route("/api/demo/reset", methods=["POST"])
def reset_demo():
    """Restore the curated demo dataset for Roast & Crumb Bakery Cafe."""
    reset_demo_data(_db_path())
    with get_connection(_db_path()) as conn:
        state = _fetch_state(conn)
    return jsonify(state)
