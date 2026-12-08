"""Deterministic marketing engine with optional server-side AI hook."""

from __future__ import annotations

import json
import re
from urllib.parse import urlsplit
import urllib.error
import urllib.request
from typing import Any

from marketmate.config import get_ai_config

DEMO_ENGINE_LABEL = "Demo AI Mode (Deterministic Local Engine)"
LIVE_ENGINE_LABEL = "Configured AI Model"


def _slug_tag(text: str) -> str:
    """Turn a phrase into a clean CamelCase hashtag token."""
    words = re.findall(r"[A-Za-z0-9]+", text)
    if not words:
        return "LocalBusiness"
    return "".join(word.capitalize() for word in words[:3])


def _extract_location_tag(location: str) -> str:
    first_part = location.split(",")[0].strip()
    return _slug_tag(first_part) or "Local"


def _format_price(price: float) -> str:
    """Format a price as $X.XX, dropping the cents for whole-dollar amounts."""
    text = f"{price:.2f}"
    if text.endswith(".00"):
        text = text[:-3]
    return f"${text}"


def generate_marketing_content(
    business: dict[str, Any],
    product: dict[str, Any],
    *,
    platform: str,
    goal: str,
    tone: str,
    offer_highlight: str = "",
) -> dict[str, str]:
    """Generate tailored social captions and promo text for a business + product."""
    ai_cfg = get_ai_config()
    if ai_cfg["configured"]:
        live_result = _try_external_ai_generation(
            ai_cfg,
            business=business,
            product=product,
            platform=platform,
            goal=goal,
            tone=tone,
            offer_highlight=offer_highlight,
        )
        if live_result is not None:
            return live_result

    return _deterministic_content(
        business=business,
        product=product,
        platform=platform,
        goal=goal,
        tone=tone,
        offer_highlight=offer_highlight,
    )


def _try_external_ai_generation(
    ai_cfg: dict[str, Any],
    *,
    business: dict[str, Any],
    product: dict[str, Any],
    platform: str,
    goal: str,
    tone: str,
    offer_highlight: str,
) -> dict[str, str] | None:
    """Call an OpenAI-compatible endpoint if explicitly configured via server env vars."""
    prompt = (
        "You are a practical marketing assistant for a small local business. "
        "Return strict JSON with keys: headline, caption, hashtags, cta, short_message. "
        "Do not invent discounts or unsupported claims.\n"
        f"Business: {business['name']} ({business['category']}) in {business['location']}. "
        f"Voice: {business['brand_voice']}.\n"
        f"Product: {product['name']} (${product['price']:.2f}). "
        f"Selling points: {product['selling_points']}. Ideal occasion: {product['ideal_occasion']}.\n"
        f"Platform: {platform}. Goal: {goal}. Tone: {tone}. "
        f"Offer: {offer_highlight or 'None specified'}."
    )
    payload = json.dumps(
        {
            "model": ai_cfg["model"],
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.6,
            "response_format": {"type": "json_object"},
        }
    ).encode("utf-8")

    # The endpoint is administrator-configured, never user-controlled. Require TLS and
    # reject URL forms that can leak credentials or redirect to ambiguous destinations.
    try:
        endpoint = urlsplit(str(ai_cfg["api_url"]))
        if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username
                or endpoint.password or endpoint.fragment):
            return None
    except ValueError:
        return None

    req = urllib.request.Request(
        endpoint.geturl(),
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {ai_cfg['api_key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            # Bound upstream response memory use; the expected JSON response is small.
            raw_bytes = resp.read(1_048_577)
            if len(raw_bytes) > 1_048_576:
                return None
            raw = json.loads(raw_bytes.decode("utf-8"))
        content_str = raw["choices"][0]["message"]["content"]
        parsed = json.loads(content_str)
        if not isinstance(parsed, dict):
            return None
        required = ("headline", "caption", "hashtags", "cta", "short_message")
        if all(isinstance(parsed.get(k), str) and parsed[k].strip() for k in required):
            return {
                "headline": parsed["headline"].strip()[:160],
                "caption": parsed["caption"].strip()[:700],
                "hashtags": parsed["hashtags"].strip()[:200],
                "cta": parsed["cta"].strip()[:200],
                "short_message": parsed["short_message"].strip()[:240],
                "engine_mode": f"{LIVE_ENGINE_LABEL} ({ai_cfg['model']})",
            }
    except (
        urllib.error.URLError,
        TimeoutError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ):
        # Any malformed or unreachable upstream response falls back to the local engine.
        return None
    return None


def _deterministic_content(
    *,
    business: dict[str, Any],
    product: dict[str, Any],
    platform: str,
    goal: str,
    tone: str,
    offer_highlight: str,
) -> dict[str, str]:
    """Generate structured, platform-aware marketing copy deterministically."""
    biz_name = business["name"]
    location_short = business["location"].split(",")[0].strip()
    prod_name = product["name"]
    price_str = _format_price(float(product["price"]))
    selling_points = product["selling_points"].rstrip(".")
    occasion = product["ideal_occasion"]
    offer_clause = f" {offer_highlight.strip().rstrip('.')}." if offer_highlight.strip() else ""

    openers = {
        "Warm & Inviting": f"Made fresh for our {location_short} neighbors at {biz_name}.",
        "Energetic & Urgent": f"Don't miss this in {location_short} today at {biz_name}!",
        "Concise & Clear": f"{prod_name} ({price_str}) — ready at {biz_name}.",
        "Premium & Story-Led": f"Crafted with care at {biz_name} in {location_short}.",
    }

    goal_ctas = {
        "Increase Foot Traffic": f"Drop by {location_short} today and ask for {prod_name} at the counter.",
        "Promote New Launch": f"Be among the first in {location_short} to try {prod_name} this week.",
        "Boost Weekday Sales": f"Make your weekday routine easier—swing by during {occasion}.",
        "Drive Repeat Orders": "Reply or message us to reserve yours ahead of time—no waiting in line.",
        "Build Local Awareness": f"Tag a friend in {location_short} who would love {prod_name}.",
    }

    opener = openers.get(tone, openers["Warm & Inviting"])
    cta = goal_ctas.get(goal, goal_ctas["Increase Foot Traffic"])

    if platform == "WhatsApp Broadcast":
        headline = f"{biz_name}: {prod_name} ({price_str})"
        caption = (
            f"Hi neighbor! {opener} Our {prod_name} is ready for {occasion} — "
            f"{selling_points}.{offer_clause} {cta}"
        )
    elif platform == "Google Business Profile":
        headline = f"{prod_name} at {biz_name} — {price_str}"
        caption = (
            f"Visiting {location_short}? Stop into {biz_name} for our {prod_name} ({price_str}). "
            f"Highlights: {selling_points}. Ideal for {occasion}.{offer_clause} {cta}"
        )
    elif platform == "X / Short Post":
        headline = f"{prod_name} in {location_short}"
        caption = (
            f"{opener} {prod_name} ({price_str}): {selling_points}.{offer_clause} {cta}"
        )[:270]
    elif platform == "Facebook Local":
        headline = f"Local favorite in {location_short}: {prod_name}"
        caption = (
            f"{opener}\n\n"
            f"Meet our {prod_name} ({price_str})—{selling_points}. "
            f"Perfect for {occasion}.{offer_clause}\n\n"
            f"Supporting local in {location_short} means everything to us. {cta}"
        )
    else:  # Instagram
        headline = f"{prod_name} • Fresh in {location_short}"
        caption = (
            f"{opener} Our {prod_name} ({price_str}) brings together {selling_points}—"
            f"made for {occasion}.{offer_clause} {cta}"
        )

    loc_tag = _extract_location_tag(business["location"])
    cat_tag = _slug_tag(business["category"])
    prod_tag = _slug_tag(prod_name)
    biz_tag = _slug_tag(biz_name)
    hashtags = f"#{loc_tag}Local #{cat_tag} #{prod_tag} #{biz_tag} #ShopSmall"

    short_offer = f" ({offer_highlight.strip()})" if offer_highlight.strip() else ""
    short_message = (
        f"{biz_name} ({location_short}): {prod_name} {price_str}{short_offer}. "
        f"Great for {occasion}. Reply to reserve!"
    )[:220]

    return {
        "headline": headline,
        "caption": caption,
        "hashtags": hashtags,
        "cta": cta,
        "short_message": short_message,
        "engine_mode": DEMO_ENGINE_LABEL,
    }


def recommend_customer_groups(
    business: dict[str, Any], products: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Recommend practical local customer groups based on category and catalog."""
    category = business.get("category", "Local Retail Shop")
    location = business.get("location", "your neighborhood").split(",")[0].strip()

    def pick_product(index: int) -> dict[str, Any] | None:
        if not products:
            return None
        return products[index % len(products)]

    templates_by_category: dict[str, list[dict[str, Any]]] = {
        "Cafe & Bakery": [
            {
                "name": "Morning Neighborhood Commuters",
                "fit_reason": f"Time-pressed regulars passing through {location} between 7:30 and 10:00 AM looking for reliable grab-and-go quality.",
                "best_channels": ["Instagram", "Google Business Profile"],
                "peak_window": "Weekdays 7:30–10:00 AM",
                "messaging_angle": "Speed, freshness straight from the oven, and morning bundle value.",
            },
            {
                "name": "Weekend Brunch & Home Cooks",
                "fit_reason": f"Households in {location} planning relaxed weekend meals, hosting friends, or stocking up on artisan staples.",
                "best_channels": ["WhatsApp Broadcast", "Facebook Local"],
                "peak_window": "Friday afternoon & Saturday morning",
                "messaging_angle": "Pre-order convenience, sharing sizes, and craft ingredients.",
            },
            {
                "name": "Local Remote Workers & Students",
                "fit_reason": "Solo visitors seeking an afternoon break or quiet change of scenery during slower post-lunch hours.",
                "best_channels": ["Google Business Profile", "Instagram"],
                "peak_window": "Weekdays 2:00–5:00 PM",
                "messaging_angle": "Afternoon treat pairing and welcoming table vibe.",
            },
        ],
        "Restaurant & Food": [
            {
                "name": "Nearby Office Lunch Crowd",
                "fit_reason": f"Working teams within 10 minutes of {location} needing predictable, filling lunch options.",
                "best_channels": ["WhatsApp Broadcast", "Google Business Profile"],
                "peak_window": "Weekdays 11:45 AM–1:45 PM",
                "messaging_angle": "Fast prep, combo pricing, and group lunch ordering.",
            },
            {
                "name": "Weeknight Family Diners",
                "fit_reason": "Busy parents looking for comforting takeaway or dine-in meals without cooking.",
                "best_channels": ["Facebook Local", "WhatsApp Broadcast"],
                "peak_window": "Tue–Thu 5:30–8:00 PM",
                "messaging_angle": "Family-pack savings and kid-friendly add-ons.",
            },
            {
                "name": "Weekend Celebration Groups",
                "fit_reason": "Friends and neighbors gathering for birthdays, dates, or Friday nights out.",
                "best_channels": ["Instagram", "Google Business Profile"],
                "peak_window": "Fri–Sun evenings",
                "messaging_angle": "Signature dishes, atmosphere, and easy table booking.",
            },
        ],
        "Home-Based Business": [
            {
                "name": "Hyperlocal Apartment & Block Neighbors",
                "fit_reason": f"Nearby residents in {location} who value personal trust, homemade quality, and zero delivery wait.",
                "best_channels": ["WhatsApp Broadcast", "Facebook Local"],
                "peak_window": "Thu–Sat ordering windows",
                "messaging_angle": "Small-batch freshness, maker story, and doorstep pickup.",
            },
            {
                "name": "Occasion & Gift Planners",
                "fit_reason": "Buyers searching for thoughtful, personalized gifts for birthdays, hosts, and festive seasons.",
                "best_channels": ["Instagram", "WhatsApp Broadcast"],
                "peak_window": "2–5 days before weekends",
                "messaging_angle": "Custom packaging, limited batch slots, and personal notes.",
            },
            {
                "name": "Repeat Referral Champions",
                "fit_reason": "Happy past customers who naturally recommend trusted home makers in neighborhood chats.",
                "best_channels": ["WhatsApp Broadcast", "Instagram"],
                "peak_window": "Immediately after order pickup",
                "messaging_angle": "Friend-referral perk and early access to new drops.",
            },
        ],
    }

    default_templates = [
        {
            "name": f"{location} Walk-By & Errand Shoppers",
            "fit_reason": f"Locals already running errands near {location} who convert when they see a clear reason to step inside.",
            "best_channels": ["Google Business Profile", "Instagram"],
            "peak_window": "Midday & late afternoon",
            "messaging_angle": "Clear signature item, transparent price, and friendly local service.",
        },
        {
            "name": "First-Time Neighbor Explorers",
            "fit_reason": "Nearby residents who have noticed your business but need a low-risk first purchase.",
            "best_channels": ["Instagram", "Facebook Local"],
            "peak_window": "Weekends & seasonal events",
            "messaging_angle": "Starter bundle or welcome perk with zero pressure.",
        },
        {
            "name": "Loyal Repeat Regulars",
            "fit_reason": "Existing customers who buy reliably when reminded about seasonal arrivals or bundle savings.",
            "best_channels": ["WhatsApp Broadcast", "Instagram"],
            "peak_window": "Friday reminders",
            "messaging_angle": "VIP early preview, multi-buy savings, and appreciation perks.",
        },
    ]

    selected = templates_by_category.get(category, default_templates)
    enriched: list[dict[str, Any]] = []
    for idx, seg in enumerate(selected):
        prod = pick_product(idx)
        enriched.append(
            {
                **seg,
                "recommended_product_id": prod["id"] if prod else None,
                "recommended_product_name": prod["name"] if prod else "Your signature item",
            }
        )
    return enriched


def recommend_promotional_offers(
    business: dict[str, Any], products: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Generate margin-conscious promotional offers grounded in actual product prices."""
    if not products:
        return [
            {
                "title": "First-Visit Neighbor Welcome (10% Off)",
                "offer_type": "Acquisition Hook",
                "guardrail": "Valid Mon–Thu on orders over $12 to protect peak margins.",
                "margin_note": "Add a product with cost details to calculate exact unit profit.",
                "recommended_product_id": None,
                "recommended_product_name": "Any item",
                "best_goal": "Increase Foot Traffic",
            }
        ]

    offers: list[dict[str, Any]] = []
    sorted_by_price = sorted(products, key=lambda p: float(p["price"]))
    highest = sorted_by_price[-1]
    lowest = sorted_by_price[0]
    anchor = products[0]

    # 1. Bundle / Pair Offer on primary product
    anchor_price = float(anchor["price"])
    anchor_cost = float(anchor.get("cost") or 0.0)
    two_pack_price = round(anchor_price * 2 * 0.88, 2)
    two_pack_savings = round(anchor_price * 2 - two_pack_price, 2)
    two_pack_margin = round(two_pack_price - (anchor_cost * 2), 2) if anchor_cost > 0 else None

    offers.append(
        {
            "title": f"Buy 2 {anchor['name']} for {_format_price(two_pack_price)} (Save {_format_price(two_pack_savings)})",
            "offer_type": "Multi-Buy Bundle (12% Off Pair)",
            "guardrail": "Increases average ticket size instead of discounting a single unit.",
            "margin_note": (
                f"Est. gross profit per pair: {_format_price(two_pack_margin)} (after unit cost)"
                if two_pack_margin is not None
                else "Protects unit economics by requiring a 2-item basket."
            ),
            "recommended_product_id": anchor["id"],
            "recommended_product_name": anchor["name"],
            "best_goal": "Drive Repeat Orders",
        }
    )

    # 2. Slow-Hour / Weekday Boost on highest-margin or flagship item
    hi_price = float(highest["price"])
    hi_cost = float(highest.get("cost") or 0.0)
    weekday_price = round(hi_price * 0.85, 2)
    weekday_margin = round(weekday_price - hi_cost, 2) if hi_cost > 0 else None

    offers.append(
        {
            "title": f"Weekday Slow-Hour Special: {highest['name']} at {_format_price(weekday_price)} (15% Off)",
            "offer_type": "Off-Peak Traffic Booster",
            "guardrail": "Restrict to Tue–Thu off-peak hours so full-price weekend demand stays untouched.",
            "margin_note": (
                f"Est. net margin per item: {_format_price(weekday_margin)}"
                if weekday_margin is not None
                else "15% off keeps discount modest while filling quiet weekday capacity."
            ),
            "recommended_product_id": highest["id"],
            "recommended_product_name": highest["name"],
            "best_goal": "Boost Weekday Sales",
        }
    )

    # 3. Low-cost Add-on Perk (often higher perceived value than flat % off)
    low_price = float(lowest["price"])
    low_cost = float(lowest.get("cost") or 0.0)
    threshold = round(max(15.0, hi_price * 1.1), 0)
    offers.append(
        {
            "title": f"Complimentary {lowest['name']} on orders over {_format_price(threshold)}",
            "offer_type": "Threshold Bonus Gift",
            "guardrail": f"Customers perceive {_format_price(low_price)} value, while your real cost is only the item cost.",
            "margin_note": (
                f"Actual gift cost to business: {_format_price(low_cost)} on a {_format_price(threshold)}+ basket"
                if low_cost > 0
                else f"Drives basket size above {_format_price(threshold)} without cutting headline prices."
            ),
            "recommended_product_id": lowest["id"],
            "recommended_product_name": lowest["name"],
            "best_goal": "Increase Foot Traffic",
        }
    )

    return offers


def build_default_campaign_checklist(
    channel: str, goal: str, product_name: str
) -> list[dict[str, Any]]:
    """Build an actionable 4-step launch checklist for a small-business campaign."""
    return [
        {
            "label": f"Take 1 natural-light photo or 10-second clip of {product_name}",
            "done": False,
        },
        {
            "label": f"Publish primary {channel} post focused on '{goal}'",
            "done": False,
        },
        {
            "label": "Display the offer clearly at counter / WhatsApp bio / Google profile",
            "done": False,
        },
        {
            "label": "Check redemptions mid-campaign and send 1 friendly reminder",
            "done": False,
        },
    ]


def analyze_performance_and_suggestions(
    business: dict[str, Any],
    campaigns: list[dict[str, Any]],
    products: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute sample analytics totals and generate concrete improvement suggestions."""
    total_impressions = 0
    total_clicks = 0
    total_redemptions = 0
    total_revenue = 0.0
    total_budget = 0.0

    channel_stats: dict[str, dict[str, Any]] = {}
    campaign_rows: list[dict[str, Any]] = []

    for c in campaigns:
        imp = int(c.get("sample_impressions") or 0)
        clicks = int(c.get("sample_clicks") or 0)
        red = int(c.get("sample_redemptions") or 0)
        rev = float(c.get("sample_revenue") or 0.0)
        budget = float(c.get("budget") or 0.0)

        total_impressions += imp
        total_clicks += clicks
        total_redemptions += red
        total_revenue += rev
        total_budget += budget

        ctr = round((clicks / imp) * 100, 1) if imp > 0 else 0.0
        conv_rate = round((red / clicks) * 100, 1) if clicks > 0 else 0.0

        ch = c["channel"]
        if ch not in channel_stats:
            channel_stats[ch] = {
                "channel": ch,
                "impressions": 0,
                "clicks": 0,
                "redemptions": 0,
                "revenue": 0.0,
            }
        channel_stats[ch]["impressions"] += imp
        channel_stats[ch]["clicks"] += clicks
        channel_stats[ch]["redemptions"] += red
        channel_stats[ch]["revenue"] = round(channel_stats[ch]["revenue"] + rev, 2)

        checklist = c.get("checklist") or []
        done_count = sum(1 for item in checklist if item.get("done"))

        campaign_rows.append(
            {
                "id": c["id"],
                "title": c["title"],
                "channel": ch,
                "status": c["status"],
                "impressions": imp,
                "clicks": clicks,
                "ctr": ctr,
                "redemptions": red,
                "conversion_rate": conv_rate,
                "revenue": round(rev, 2),
                "budget": round(budget, 2),
                "checklist_done": done_count,
                "checklist_total": len(checklist),
                "product_id": c.get("product_id"),
            }
        )

    overall_ctr = round((total_clicks / total_impressions) * 100, 1) if total_impressions > 0 else 0.0
    overall_conv = round((total_redemptions / total_clicks) * 100, 1) if total_clicks > 0 else 0.0
    roas = round(total_revenue / total_budget, 1) if total_budget > 0 else 0.0

    channels_list = sorted(
        channel_stats.values(), key=lambda item: item["redemptions"], reverse=True
    )

    suggestions: list[dict[str, Any]] = []
    if not campaigns:
        suggestions.append(
            {
                "id": "start-first-campaign",
                "severity": "opportunity",
                "title": "Launch your first local campaign to start tracking results",
                "metric_evidence": "0 campaigns logged yet",
                "recommendation": "Pick one signature product and run a 2-week morning or weekend promotion on your strongest local channel.",
                "action_label": "Plan First Campaign",
                "action_target": "campaigns",
                "prefill": {},
            }
        )
    else:
        # Check for strongest channel by conversion/redemptions
        best_channel = None
        best_conv = -1.0
        for row in campaign_rows:
            if row["clicks"] >= 10 and row["conversion_rate"] > best_conv:
                best_conv = row["conversion_rate"]
                best_channel = row

        if best_channel is not None:
            suggestions.append(
                {
                    "id": "double-down-winner",
                    "severity": "win",
                    "title": f"Double down on {best_channel['channel']} — your highest-converting channel",
                    "metric_evidence": (
                        f"'{best_channel['title']}' reached {best_channel['conversion_rate']}% click-to-redemption "
                        f"({best_channel['redemptions']} redemptions from {best_channel['clicks']} clicks)."
                    ),
                    "recommendation": (
                        f"Reuse this format for a second product on {best_channel['channel']} while keeping copy short and direct."
                    ),
                    "action_label": f"Draft {best_channel['channel']} Post",
                    "action_target": "content",
                    "prefill": {
                        "product_id": best_channel["product_id"] or (products[0]["id"] if products else None),
                        "platform": best_channel["channel"],
                        "goal": "Drive Repeat Orders",
                    },
                }
            )

        # Check for low CTR campaigns
        low_ctr_campaigns = [r for r in campaign_rows if r["impressions"] >= 300 and r["ctr"] < 5.0]
        for low in low_ctr_campaigns[:1]:
            suggestions.append(
                {
                    "id": f"improve-ctr-{low['id']}",
                    "severity": "attention",
                    "title": f"Refresh the hook on '{low['title']}' to lift click-through rate",
                    "metric_evidence": (
                        f"{low['ctr']}% CTR ({low['clicks']} clicks from {low['impressions']} views on {low['channel']})."
                    ),
                    "recommendation": (
                        "Leads are seeing the post, but the opening line or offer isn't urgent enough. "
                        "Lead with a time window, price anchor, and a clearer call-to-action."
                    ),
                    "action_label": "Rewrite Hook in Content Studio",
                    "action_target": "content",
                    "prefill": {
                        "product_id": low["product_id"] or (products[0]["id"] if products else None),
                        "platform": low["channel"],
                        "tone": "Energetic & Urgent",
                        "goal": "Increase Foot Traffic",
                    },
                }
            )

        # Check for high clicks but lower redemption rate
        leaky_campaigns = [
            r for r in campaign_rows if r["clicks"] >= 40 and r["conversion_rate"] < 35.0
        ]
        for leaky in leaky_campaigns[:1]:
            suggestions.append(
                {
                    "id": f"improve-redemption-{leaky['id']}",
                    "severity": "opportunity",
                    "title": f"Simplify offer redemption for '{leaky['title']}'",
                    "metric_evidence": (
                        f"{leaky['clicks']} clicks resulted in {leaky['redemptions']} redemptions "
                        f"({leaky['conversion_rate']}% conversion)."
                    ),
                    "recommendation": (
                        "People are interested enough to click, so reduce friction: let neighbors show the post "
                        "at the counter or reply 'HOLD' on WhatsApp instead of filling out a form."
                    ),
                    "action_label": "Review Offer Guardrails",
                    "action_target": "audiences",
                    "prefill": {},
                }
            )

        # Check incomplete checklists on active/planned campaigns
        pending_tasks = [
            r
            for r in campaign_rows
            if r["status"] in ("Active", "Planned") and r["checklist_done"] < r["checklist_total"]
        ]
        if pending_tasks:
            first_pending = pending_tasks[0]
            remaining = first_pending["checklist_total"] - first_pending["checklist_done"]
            suggestions.append(
                {
                    "id": f"finish-checklist-{first_pending['id']}",
                    "severity": "opportunity",
                    "title": f"Complete {remaining} remaining launch step(s) on '{first_pending['title']}'",
                    "metric_evidence": (
                        f"{first_pending['checklist_done']}/{first_pending['checklist_total']} execution steps checked off."
                    ),
                    "recommendation": (
                        "Offline reminders (like chalkboard signs or counter cards) often lift walk-in redemptions "
                        "more than extra ad spend."
                    ),
                    "action_label": "Open Campaign Checklist",
                    "action_target": "campaigns",
                    "prefill": {},
                }
            )

    return {
        "is_sample_data": True,
        "sample_notice": (
            "Illustrative sample performance data for demo evaluation. "
            "No live social ad account is connected; you can adjust sample metrics per campaign to test recommendations."
        ),
        "summary": {
            "total_impressions": total_impressions,
            "total_clicks": total_clicks,
            "overall_ctr": overall_ctr,
            "total_redemptions": total_redemptions,
            "overall_conversion": overall_conv,
            "total_revenue": round(total_revenue, 2),
            "total_budget": round(total_budget, 2),
            "roas": roas,
            "campaign_count": len(campaigns),
        },
        "channels": channels_list,
        "campaigns": campaign_rows,
        "suggestions": suggestions,
    }
