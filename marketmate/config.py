"""Configuration and static domain metadata for MarketMate AI."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
# Vercel's function filesystem is read-only except /tmp and is ephemeral between invocations.
# Use /tmp there only for preview/demo operation; durable production data needs managed storage.
if os.environ.get("VERCEL"):
    DEFAULT_DB_PATH = Path("/tmp/marketmate.db")
else:
    DEFAULT_DB_PATH = BASE_DIR / "data" / "marketmate.db"

BUSINESS_CATEGORIES = (
    "Cafe & Bakery",
    "Local Retail Shop",
    "Restaurant & Food",
    "Home-Based Business",
    "Salon & Wellness",
    "Neighborhood Service",
)

BRAND_VOICES = (
    "Warm & Neighborly",
    "Energetic & Playful",
    "Craft & Artisanal",
    "Direct & Value-Focused",
)

PLATFORMS = (
    "Instagram",
    "WhatsApp Broadcast",
    "Facebook Local",
    "Google Business Profile",
    "X / Short Post",
)

CAMPAIGN_GOALS = (
    "Increase Foot Traffic",
    "Promote New Launch",
    "Boost Weekday Sales",
    "Drive Repeat Orders",
    "Build Local Awareness",
)

CONTENT_TONES = (
    "Warm & Inviting",
    "Energetic & Urgent",
    "Concise & Clear",
    "Premium & Story-Led",
)

CAMPAIGN_STATUSES = ("Planned", "Active", "Completed", "Paused")

COMPETITOR_COMPARISON = [
    {
        "criterion": "Cost model (illustrative)",
        "marketmate": "$0 / $15 / $39 proposed demo tiers",
        "generic_chatbots": "Free and paid plans vary by provider",
        "enterprise_suites": "Plan and seat pricing varies by provider",
        "agencies": "Scope-based quotes vary by market",
    },
    {
        "criterion": "Setup approach",
        "marketmate": "Guided small-business workflow in this prototype",
        "generic_chatbots": "Owner supplies business context and prompts",
        "enterprise_suites": "Configuration depends on selected tools",
        "agencies": "Onboarding depends on scope and availability",
    },
    {
        "criterion": "Local Customer & Offer Advice",
        "marketmate": "Category, neighborhood, catalog, and margin-based suggestions",
        "generic_chatbots": "Can use context supplied by the owner",
        "enterprise_suites": "Depends on selected features and integrations",
        "agencies": "Depends on the agreed engagement scope",
    },
    {
        "criterion": "Analytics + Next-Step Coaching",
        "marketmate": "Demo metrics with plain-language suggestions",
        "generic_chatbots": "Requires campaign results to be supplied as context",
        "enterprise_suites": "Available features vary by product and plan",
        "agencies": "Reporting cadence varies by engagement",
    },
]

REVENUE_TIERS = [
    {
        "name": "Neighborhood Free",
        "price": "$0 / month",
        "target": "Home-based sellers & solo shops testing digital marketing",
        "limits": "1 business profile, up to 5 products, 15 AI content drafts/month, basic sample analytics",
        "highlight": False,
    },
    {
        "name": "Growth Shop",
        "price": "$15 / month",
        "target": "Cafes, restaurants, boutiques & salons running weekly promos",
        "limits": "Unlimited products, 150 AI drafts/month, full campaign checklists, offer margin advisor, seasonal templates",
        "highlight": True,
    },
    {
        "name": "Local Pro",
        "price": "$39 / month",
        "target": "Multi-outlet local brands & neighborhood franchises",
        "limits": "Up to 5 storefronts, team seats, brand-voice presets, exportable weekly performance digests",
        "highlight": False,
    },
]

GROWTH_PATH = [
    {
        "phase": "Phase 1: Local Wedge (Months 1–6)",
        "detail": "Acquire cafes, bakeries, and home-based sellers via free QR menu/promo toolkit and neighborhood merchant associations.",
    },
    {
        "phase": "Phase 2: POS & WhatsApp Workflows (Months 6–12)",
        "detail": "Partner with small-business billing/POS providers and local business directories to pre-fill product catalogs automatically.",
    },
    {
        "phase": "Phase 3: Hyperlocal Network Effects (Year 2+)",
        "detail": "Offer opt-in cross-promotions between complementary neighbors (e.g., bakery + yoga studio) to lower acquisition cost per business.",
    },
]


def get_ai_config() -> dict[str, object]:
    """Read optional external AI settings from environment without exposing secrets."""
    api_key = os.environ.get("MARKETMATE_AI_API_KEY", "").strip()
    api_url = os.environ.get("MARKETMATE_AI_API_URL", "").strip()
    model = os.environ.get("MARKETMATE_AI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    return {
        "configured": bool(api_key and api_url),
        "api_url": api_url,
        "api_key": api_key,
        "model": model,
    }
