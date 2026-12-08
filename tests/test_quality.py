"""Regression tests for formatting helpers and extra security headers."""

from marketmate import create_app
from marketmate.ai_engine import _format_price


def test_format_price_drops_cents_only_for_whole_dollars():
    assert _format_price(21.0) == "$21"
    assert _format_price(8.5) == "$8.50"
    assert _format_price(7.25) == "$7.25"


def test_permissions_policy_and_coop_headers_present(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "test.db"),
            "SEED_DEMO_DATA": False,
        }
    )
    resp = app.test_client().get("/api/health")
    assert "camera=()" in resp.headers.get("Permissions-Policy", "")
    assert resp.headers.get("Cross-Origin-Opener-Policy") == "same-origin"
