"""Regression tests for the deployment password gate, error shapes and CSP hardening."""

import base64

import pytest

from marketmate import create_app


def _basic(password: str) -> dict[str, str]:
    token = base64.b64encode(f"user:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)

    def _make(password: str | None):
        if password is None:
            monkeypatch.delenv("MARKETMATE_ACCESS_PASSWORD", raising=False)
        else:
            monkeypatch.setenv("MARKETMATE_ACCESS_PASSWORD", password)
        app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": str(tmp_path / "gate.db"),
                "SEED_DEMO_DATA": False,
            }
        )
        return app.test_client()

    return _make


def test_no_password_configured_allows_local_access(make_client):
    client = make_client(None)
    assert client.get("/api/health").status_code == 200


def test_missing_credentials_are_rejected_with_challenge(make_client):
    client = make_client("correct-horse")
    resp = client.get("/api/health")
    assert resp.status_code == 401
    assert "Basic" in resp.headers.get("WWW-Authenticate", "")


def test_wrong_password_is_rejected(make_client):
    client = make_client("correct-horse")
    assert client.get("/api/health", headers=_basic("wrong")).status_code == 401


def test_non_ascii_wrong_password_returns_401_not_500(make_client):
    """Regression: hmac.compare_digest raised TypeError on non-ASCII text."""
    client = make_client("correct-horse")
    resp = client.get("/api/health", headers=_basic("pässwörd-✓"))
    assert resp.status_code == 401


def test_correct_password_grants_access(make_client):
    client = make_client("correct-horse")
    assert client.get("/api/health", headers=_basic("correct-horse")).status_code == 200


def test_non_ascii_correct_password_grants_access(make_client):
    client = make_client("pässwörd-✓")
    assert client.get("/api/health", headers=_basic("pässwörd-✓")).status_code == 200


def test_unknown_route_returns_json_404(make_client):
    client = make_client(None)
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.is_json
    assert "error" in resp.get_json()


def test_empty_campaign_update_is_a_validation_error(make_client):
    client = make_client(None)
    resp = client.patch("/api/campaigns/1", json={})
    assert resp.status_code in (400, 404)
    assert resp.is_json


def test_form_action_and_frame_policy_in_csp(make_client):
    client = make_client(None)
    csp = client.get("/api/health").headers.get("Content-Security-Policy", "")
    assert "form-action 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "object-src 'none'" in csp


def test_api_responses_are_never_cached(make_client):
    client = make_client(None)
    resp = client.get("/api/health")
    assert resp.headers.get("Cache-Control") == "no-store"


def test_state_changing_api_rejects_form_encoded_request(make_client):
    client = make_client(None)
    response = client.post("/api/demo/reset", data={"confirm": "yes"})
    assert response.status_code == 415
    assert response.is_json


def test_state_changing_api_accepts_json(make_client):
    client = make_client(None)
    response = client.post("/api/demo/reset", json={})
    assert response.status_code == 200
