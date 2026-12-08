"""Checks that frontend assets exist for local Flask and Vercel preview serving."""

from pathlib import Path

from marketmate import create_app

ROOT = Path(__file__).resolve().parent.parent


def test_vercel_public_assets_match_local_assets():
    asset_pairs = (
        (ROOT / "marketmate/static/css/styles.css", ROOT / "public/static/css/styles.css"),
        (ROOT / "marketmate/static/js/app.js", ROOT / "public/static/js/app.js"),
    )
    for local_asset, public_asset in asset_pairs:
        assert local_asset.is_file()
        assert public_asset.is_file()
        assert local_asset.read_bytes() == public_asset.read_bytes()


def test_local_static_routes_serve_the_same_assets(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "assets.db"),
            "SEED_DEMO_DATA": False,
        }
    )
    client = app.test_client()
    response = client.get("/static/css/styles.css")
    assert response.status_code == 200
    assert b"--bg:" in response.data

