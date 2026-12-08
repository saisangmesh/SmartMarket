"""Tests for failed deployment-password attempt limiting."""

import base64

from marketmate import create_app
from marketmate.rate_limit import FailedAttemptLimiter


def _basic(password: str) -> dict[str, str]:
    token = base64.b64encode(f"user:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def test_limiter_blocks_after_max_failures():
    limiter = FailedAttemptLimiter(max_failures=3, window_seconds=60)
    for _ in range(3):
        assert not limiter.is_blocked("1.2.3.4")
        limiter.record_failure("1.2.3.4")
    assert limiter.is_blocked("1.2.3.4")
    assert not limiter.is_blocked("5.6.7.8")


def test_limiter_reset_clears_failures():
    limiter = FailedAttemptLimiter(max_failures=2, window_seconds=60)
    limiter.record_failure("a")
    limiter.record_failure("a")
    assert limiter.is_blocked("a")
    limiter.reset("a")
    assert not limiter.is_blocked("a")


def test_limiter_window_expires(monkeypatch):
    clock = {"now": 1000.0}
    monkeypatch.setattr("marketmate.rate_limit.time.monotonic", lambda: clock["now"])
    limiter = FailedAttemptLimiter(max_failures=1, window_seconds=10)
    limiter.record_failure("a")
    assert limiter.is_blocked("a")
    clock["now"] += 11
    assert not limiter.is_blocked("a")


def test_gate_returns_429_after_repeated_wrong_passwords(tmp_path, monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setenv("MARKETMATE_ACCESS_PASSWORD", "correct-horse")
    app = create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "rl.db"), "SEED_DEMO_DATA": False})
    client = app.test_client()
    limiter = app.extensions["failed_login_limiter"]
    limiter.max_failures = 3
    for _ in range(3):
        assert client.get("/api/health", headers=_basic("wrong")).status_code == 401
    resp = client.get("/api/health", headers=_basic("correct-horse"))
    assert resp.status_code == 429
    assert resp.headers.get("Retry-After") == "900"


def test_successful_login_clears_prior_failures(tmp_path, monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setenv("MARKETMATE_ACCESS_PASSWORD", "correct-horse")
    app = create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "ok.db"), "SEED_DEMO_DATA": False})
    client = app.test_client()
    limiter = app.extensions["failed_login_limiter"]
    limiter.max_failures = 3
    client.get("/api/health", headers=_basic("wrong"))
    client.get("/api/health", headers=_basic("wrong"))
    assert client.get("/api/health", headers=_basic("correct-horse")).status_code == 200
    assert not limiter.is_blocked("127.0.0.1")  # Flask test client default address
    assert client.get("/api/health", headers=_basic("wrong")).status_code == 401


def test_noindex_header_present(tmp_path, monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.delenv("MARKETMATE_ACCESS_PASSWORD", raising=False)
    app = create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "rb.db"), "SEED_DEMO_DATA": False})
    resp = app.test_client().get("/api/health")
    assert resp.headers.get("X-Robots-Tag") == "noindex, nofollow"
