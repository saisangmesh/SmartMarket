"""Flask application factory for MarketMate AI."""

from __future__ import annotations

from pathlib import Path
import hmac
import os
from typing import Any

from flask import Flask, jsonify, request, Response

from marketmate.config import DEFAULT_DB_PATH
from marketmate.db import init_db
from marketmate.rate_limit import FailedAttemptLimiter
from marketmate.routes import bp as marketmate_bp


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure a MarketMate AI Flask instance."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["DATABASE_PATH"] = str(DEFAULT_DB_PATH)
    app.config["MAX_CONTENT_LENGTH"] = 256 * 1024  # 256 KB guard against oversized payloads
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = True
    app.config["PREFERRED_URL_SCHEME"] = "https"

    if test_config:
        app.config.update(test_config)

    db_path = Path(app.config["DATABASE_PATH"])
    seed_if_empty = bool(app.config.get("SEED_DEMO_DATA", True))
    init_db(db_path, seed_if_empty=seed_if_empty)

    # Optional HTTP Basic Auth is useful for a protected Vercel preview. Set a long,
    # unique MARKETMATE_ACCESS_PASSWORD in Vercel Environment Variables.
    access_password = os.environ.get("MARKETMATE_ACCESS_PASSWORD", "")
    if os.environ.get("VERCEL") and not access_password:
        raise RuntimeError("Set MARKETMATE_ACCESS_PASSWORD before deploying MarketMate AI on Vercel.")

    limiter = FailedAttemptLimiter(max_failures=10, window_seconds=900.0)
    app.extensions["failed_login_limiter"] = limiter

    @app.before_request
    def require_deployment_password():
        # Every state-changing API operation must be JSON. This blocks simple
        # cross-site HTML form submissions against the browser-authenticated demo.
        if (
            request.path.startswith("/api/")
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and not request.is_json
        ):
            return jsonify({"error": "Send this request as application/json."}), 415

        if not access_password:
            return None  # Local development remains frictionless.
        client_key = request.remote_addr or "unknown"
        if limiter.is_blocked(client_key):
            return Response(
                "Too many failed attempts. Try again later.", 429,
                {"Retry-After": "900"},
            )
        auth = request.authorization
        supplied = (auth.password or "") if auth else ""
        # Compare bytes: hmac.compare_digest raises TypeError on non-ASCII str input.
        if hmac.compare_digest(supplied.encode("utf-8"), access_password.encode("utf-8")):
            limiter.reset(client_key)
            return None
        limiter.record_failure(client_key)
        return Response(
            "Authentication required.", 401,
            {"WWW-Authenticate": 'Basic realm="MarketMate AI", charset="UTF-8"'},
        )

    app.register_blueprint(marketmate_bp)

    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        if request.endpoint == "static":
            # Static assets are safe to cache briefly at the edge; API data is never cached.
            response.headers["Cache-Control"] = "public, max-age=3600"
        else:
            response.headers["Cache-Control"] = "no-store" if response.is_json else "no-cache"
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'none';"
        )
        return response

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(413)
    def payload_too_large(_err):
        return jsonify({"error": "Request payload is too large."}), 413

    @app.errorhandler(500)
    def internal_error(_err):
        return jsonify({"error": "An unexpected server error occurred."}), 500

    return app
