# Security guidance

## Current scope

MarketMate AI is a single-tenant prototype. It has no user accounts, authorization, tenant isolation, or full CSRF token workflow. State-changing API requests require JSON as a defense in depth. Keep local runs bound to `127.0.0.1`; use the password gate only for a protected demo preview. Do not store real customer data or treat the preview as a production service.

## Changes in this hardening pass

- Add Snyk dependency and source-code scans on pushes, pull requests, a weekly schedule, and manual runs.
- Require a repository secret named `SNYK_TOKEN` for the workflow to authenticate.
- Restrict configured external AI endpoints to HTTPS and reject URL-embedded credentials/fragments.
- Limit external AI response reads to 1 MiB; malformed or oversized responses fall back to local generation.
- Add stricter browser isolation headers, secure cookie defaults, and HSTS on HTTPS requests.
- Exclude local SQLite databases, virtual environments, and generated caches from source archives.

## Verification status

The source archive includes the Snyk CI workflow, but no authenticated Snyk scan was run while preparing this archive. A scan result requires a GitHub repository, an available Snyk plan that supports the selected scan types, and a valid `SNYK_TOKEN`. Do not treat inclusion of the workflow as evidence that the project is vulnerability-free.

Local verification is recorded in `VERIFICATION_REPORT.md`. The full test suite and syntax checks have been run for this package. Browser accessibility audits, authenticated Snyk scans, and a live Vercel deployment are separate checks and are not claimed as complete.

## Enable Snyk in GitHub

1. Add a Snyk API token to repository Settings → Secrets and variables → Actions as `SNYK_TOKEN`.
2. Push this project to GitHub and enable Actions.
3. Review the dependency and code scan results; resolve findings and rerun the workflow.

A successful workflow is not represented until GitHub Actions has actually run with a valid token.

## Additional performance and deployment improvements

- Add SQLite indexes for campaign/product lookups, campaign status ordering, and recent generated-content ordering.
- Configure a bounded SQLite busy timeout to reduce transient lock failures under concurrent local requests.
- Correct strict boolean parsing for product availability; values such as the string `"false"` are no longer interpreted as true.
- Keep test tooling out of production dependencies (`requirements.txt`); install it from `requirements-dev.txt` for CI/local checks.
- Use Vercel's Flask auto-detection from the root `app.py` and publish frontend assets from `public/static/`.
- Require `MARKETMATE_ACCESS_PASSWORD` when the app detects the Vercel runtime. This is a protective single-password gate, not full user accounts or multi-tenant authorization.
- Require `application/json` for state-changing API calls to reduce cross-site form submission risk.
- Replace unsourced competitor price comparisons with explicitly illustrative positioning and proposed pricing.
- Keep a copy of frontend assets in `public/static/` for Vercel's static asset serving while preserving Flask's local development path.

## Vercel deployment caveats — read before deploying

Vercel functions are stateless and their writable `/tmp` storage is ephemeral. MarketMate AI currently uses SQLite, so the Vercel adapter stores its demo database under `/tmp`; data can reset and separate function instances may not share the same database. This is suitable only for a protected demo/preview. For a real production launch, migrate persistence to a managed database (for example PostgreSQL via Neon/Supabase) and implement per-user authentication, authorization, tenant isolation, CSRF protection, and rate limiting. Do not treat the Vercel password gate as a replacement for those controls.

Set `MARKETMATE_ACCESS_PASSWORD` in Vercel Project Settings → Environment Variables to a unique, high-entropy secret before deployment. Do not commit it to the repository. If an external AI provider is used, also set `MARKETMATE_AI_API_KEY`, `MARKETMATE_AI_API_URL` (HTTPS only), and optionally `MARKETMATE_AI_MODEL` as server-side environment variables.

State-changing `/api/` requests must use JSON. This blocks ordinary HTML form submissions; it is a small defense-in-depth measure and does not replace full CSRF protections for a production account-based application.


## Failed-login limiting

The deployment password gate blocks a client IP for 15 minutes after 10 failed attempts (`marketmate/rate_limit.py`). Counters are kept per serverless instance, so this slows brute-force attempts but is not a global limit. For a shared limit, use Vercel Firewall rules or a shared store such as Redis.


## Validation hardening in this revision

- Reject NaN, positive/negative infinity, and boolean values in numeric fields.
- Reject fractional values for integer identifiers and counters rather than silently rounding them.
- Require actual JSON booleans for campaign checklist completion flags; strings such as `"false"` are rejected.
- Reject over-limit checklist arrays instead of silently truncating user input.
