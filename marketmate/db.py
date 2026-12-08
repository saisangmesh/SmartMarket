"""SQLite persistence layer and realistic small-business demo seed data."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS business_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    location TEXT NOT NULL,
    brand_voice TEXT NOT NULL,
    target_area TEXT NOT NULL,
    monthly_budget REAL NOT NULL DEFAULT 0,
    tagline TEXT NOT NULL,
    description TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL,
    cost REAL NOT NULL DEFAULT 0,
    selling_points TEXT NOT NULL,
    ideal_occasion TEXT NOT NULL,
    in_stock INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    product_id INTEGER,
    audience_name TEXT NOT NULL,
    offer_title TEXT NOT NULL,
    channel TEXT NOT NULL,
    goal TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    budget REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Planned',
    checklist_json TEXT NOT NULL DEFAULT '[]',
    sample_impressions INTEGER NOT NULL DEFAULT 0,
    sample_clicks INTEGER NOT NULL DEFAULT 0,
    sample_redemptions INTEGER NOT NULL DEFAULT 0,
    sample_revenue REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_campaigns_product_id ON campaigns(product_id);
CREATE INDEX IF NOT EXISTS idx_campaigns_status_id ON campaigns(status, id DESC);

CREATE TABLE IF NOT EXISTS generated_contents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER,
    platform TEXT NOT NULL,
    goal TEXT NOT NULL,
    tone TEXT NOT NULL,
    offer_highlight TEXT NOT NULL,
    headline TEXT NOT NULL,
    caption TEXT NOT NULL,
    hashtags TEXT NOT NULL,
    cta TEXT NOT NULL,
    short_message TEXT NOT NULL,
    engine_mode TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_generated_contents_product_id ON generated_contents(product_id);
CREATE INDEX IF NOT EXISTS idx_generated_contents_created_id ON generated_contents(created_at DESC, id DESC);
"""


def ensure_db_dir(db_path: Path) -> None:
    """Create the parent directory for the SQLite database if needed."""
    db_path.parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with foreign keys enabled."""
    ensure_db_dir(db_path)
    # Short bounded wait reduces transient "database is locked" failures under concurrent requests.
    conn = sqlite3.connect(db_path, timeout=8.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 8000;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path, seed_if_empty: bool = True) -> None:
    """Initialize schema and optionally populate demo data on first run."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        if seed_if_empty:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM business_profile").fetchone()
            if row and row["cnt"] == 0:
                _seed_demo_records(conn)


def reset_demo_data(db_path: Path) -> None:
    """Restore the database to its initial curated demo dataset."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.execute("DELETE FROM generated_contents;")
        conn.execute("DELETE FROM campaigns;")
        conn.execute("DELETE FROM products;")
        conn.execute("DELETE FROM business_profile;")
        _seed_demo_records(conn)


def _seed_demo_records(conn: sqlite3.Connection) -> None:
    """Insert coherent demo business, products, campaigns, and sample content."""
    conn.execute(
        """
        INSERT INTO business_profile (
            id, name, category, location, brand_voice, target_area,
            monthly_budget, tagline, description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            1,
            "Roast & Crumb Bakery Cafe",
            "Cafe & Bakery",
            "Maple Street, Oakwood",
            "Warm & Neighborly",
            "Within 3 km (commuters, families, remote workers)",
            120.0,
            "Small-batch sourdough, cardamom buns & slow-roasted coffee.",
            "Neighborhood corner bakery crafting naturally leavened loaves, morning pastries, and single-origin espresso with locally milled flour.",
        ),
    )

    products = [
        (
            "Cardamom Morning Bun & Cold Brew Combo",
            "Morning Special",
            8.50,
            2.90,
            "Flaky laminated brioche, freshly ground cardamom sugar, paired with 16-hour cold brew",
            "Weekday mornings 7:30–10:30 AM",
            1,
        ),
        (
            "Country Rosemary Sourdough Loaf",
            "Artisan Bread",
            7.25,
            2.10,
            "36-hour cold fermentation, crisp blistered crust, stays fresh for 4 days",
            "Weekend family breakfasts & dinner hosting",
            1,
        ),
        (
            "Neighborhood Pastry Tasting Box (6 pcs)",
            "Sharing Box",
            21.00,
            7.80,
            "Assorted croissants, seasonal galettes, and cinnamon twists boxed for gifting",
            "Office meetings, housewarmings & weekend visits",
            1,
        ),
        (
            "Iced Matcha Oat Latte",
            "Beverage",
            5.75,
            1.75,
            "Ceremonial-grade matcha whisked to order over creamy barista oat milk",
            "Afternoon pick-me-up 2:00–5:00 PM",
            1,
        ),
    ]

    product_ids: list[int] = []
    for item in products:
        cur = conn.execute(
            """
            INSERT INTO products (
                name, category, price, cost, selling_points, ideal_occasion, in_stock
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            item,
        )
        product_ids.append(int(cur.lastrowid))

    campaigns = [
        (
            "Beat-the-Rush Weekday Morning Combo",
            product_ids[0],
            "Morning Neighborhood Commuters",
            "Morning Pair $8.50 (Save $1.75 before 10 AM)",
            "Instagram",
            "Boost Weekday Sales",
            "2026-12-01",
            "2026-12-21",
            45.0,
            "Active",
            json.dumps(
                [
                    {"label": "Snap warm counter photo of fresh buns & cold brew", "done": True},
                    {"label": "Post Instagram Reel + Story with 7:30–10 AM time window", "done": True},
                    {"label": "Place chalkboard sign outside entrance before 7:15 AM", "done": True},
                    {"label": "Send mid-week WhatsApp reminder to regulars", "done": False},
                ]
            ),
            2840,
            196,
            64,
            544.0,
        ),
        (
            "Weekend Family Loaf Pre-Order",
            product_ids[1],
            "Weekend Brunch & Home Cooks",
            "2 Loaves for $13 (Save $1.50)",
            "WhatsApp Broadcast",
            "Drive Repeat Orders",
            "2026-11-18",
            "2026-12-05",
            25.0,
            "Completed",
            json.dumps(
                [
                    {"label": "Message Friday afternoon bread batch list on WhatsApp", "done": True},
                    {"label": "Tag reserved loaves with customer first names", "done": True},
                    {"label": "Include reheating tip card inside paper bag", "done": True},
                ]
            ),
            1120,
            184,
            78,
            1014.0,
        ),
        (
            "Afternoon Remote-Worker Matcha Break",
            product_ids[3],
            "Local Remote Workers & Students",
            "Free mini cookie with any Iced Matcha 2–5 PM",
            "Google Business Profile",
            "Increase Foot Traffic",
            "2026-12-09",
            "2026-12-30",
            35.0,
            "Planned",
            json.dumps(
                [
                    {"label": "Publish Google Business Profile offer update with photo", "done": True},
                    {"label": "Add table tent card highlighting quiet Wi-Fi hours", "done": False},
                    {"label": "Review redemptions after 7 days and adjust offer window", "done": False},
                ]
            ),
            960,
            34,
            9,
            51.75,
        ),
    ]

    for camp in campaigns:
        conn.execute(
            """
            INSERT INTO campaigns (
                title, product_id, audience_name, offer_title, channel, goal,
                start_date, end_date, budget, status, checklist_json,
                sample_impressions, sample_clicks, sample_redemptions, sample_revenue
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            camp,
        )

    conn.execute(
        """
        INSERT INTO generated_contents (
            product_id, platform, goal, tone, offer_highlight,
            headline, caption, hashtags, cta, short_message, engine_mode
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            product_ids[0],
            "Instagram",
            "Boost Weekday Sales",
            "Warm & Inviting",
            "Morning Pair $8.50 before 10 AM",
            "Warm cardamom & slow cold brew waiting on Maple Street",
            (
                "Skipping the weekday rush just got sweeter. Our Cardamom Morning Bun comes "
                "straight out of the oven at 7:30 AM—flaky laminated brioche dusted in freshly "
                "ground cardamom sugar—paired with our 16-hour cold brew for $8.50 before 10 AM."
            ),
            "#OakwoodEats #MorningCoffee #NeighborhoodBakery #CardamomBun #LocalCafe",
            "Swing by Maple Street before 10 AM or reply to hold yours at the counter.",
            "Roast & Crumb: Warm Cardamom Bun + Cold Brew for $8.50 today before 10 AM on Maple St!",
            "Demo AI Mode (Deterministic Local Engine)",
        ),
    )
