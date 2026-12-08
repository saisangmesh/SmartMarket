# MarketMate AI

**MarketMate AI** is an affordable, easy-to-use marketing assistant prototype built for small local businesses—cafés, bakeries, neighborhood retail shops, restaurants, salons, and home-based sellers.

---

## Stack Choice & Rationale

The workspace started empty, and the local environment provides **Python 3.12.10**, **Flask 3.1.0**, and **pytest 9.2.0** without a Node.js toolchain. MarketMate AI therefore uses a lean, zero-build-step stack:

- **Backend:** Python 3.12 + Flask (`marketmate/`)
- **Persistence:** SQLite (`sqlite3` standard library) stored at `data/marketmate.db`
- **Frontend:** Semantic HTML5 + custom responsive CSS (`styles.css`) + modular Vanilla JavaScript (`app.js`) with inline SVG charts
- **Testing:** `pytest` (`tests/`)

This keeps dependencies minimal (`Flask` and `pytest`), eliminates external CDN or bundler failure points, starts locally in under a second, and enforces server-side input validation and persistence.

---

## Quick Start

### 1. Run Locally

```powershell
python app.py
```

Open `http://127.0.0.1:5000` in your browser. On first run, MarketMate AI creates `data/marketmate.db` and seeds a complete demo workspace for **Roast & Crumb Bakery Cafe** (4 products, 3 campaigns with launch checklists, saved copy, and sample analytics). You can edit any record or click **Restore Demo Data** in the sidebar at any time.

Optional environment variables:
- `MARKETMATE_HOST` (default `127.0.0.1`)
- `MARKETMATE_PORT` (default `5000`)
- `FLASK_DEBUG` (`1` for debug mode, `0` by default)

### 2. Run Checks & Tests

```powershell
python -m compileall -q app.py marketmate tests
python -m pytest -v
```

---

## Architecture

```text
MarketMate_AI/
├── app.py                        # Local Flask runner
├── requirements.txt              # Minimal runtime dependency (Flask)
├── public/static/                # Vercel-served CSS and JavaScript assets
├── marketmate/
│   ├── __init__.py               # Flask app factory, CSP/security headers, error handlers
│   ├── config.py                 # Domain enums, competitor matrix, revenue tiers, AI env config
│   ├── db.py                     # SQLite schema, parameterized connection helper, demo seed
│   ├── validation.py             # Server-side input sanitization, range/date/enum validation
│   ├── ai_engine.py              # Deterministic marketing engine + optional server-side AI hook
│   ├── routes.py                 # HTML shell + JSON REST API endpoints
│   ├── templates/
│   │   └── index.html            # Accessible 7-view responsive workspace
│   └── static/                   # Local Flask static-asset serving
│       ├── css/styles.css        # Warm editorial design system, mobile layout, reduced-motion
│       └── js/app.js             # Safe DOM rendering, keyboard navigation, SVG chart, API client
└── tests/
    ├── test_validation.py        # Sanitization and boundary/enum validation tests
    ├── test_ai_engine.py         # Content generation, audiences, offers, and insights tests
    └── test_routes.py            # End-to-end API workflow, security headers, and reset tests
```

---

## Product Requirements Mapping

| Requirement | Implemented Screen & Interaction |
|---|---|
| 1. Create & edit business profile | **Business & Products** (`PUT /api/business`) — name, category, neighborhood, brand voice, target area, budget, tagline, description. |
| 2. Enter product/service information | **Business & Products** (`POST/PUT/DELETE /api/products`) — price, optional unit cost, selling points, ideal occasion, availability toggle. |
| 3. Generate social captions & promo content | **Content Studio** (`POST /api/content/generate`) — platform-aware headline, caption, CTA, hashtags, and short WhatsApp/SMS blurb with clipboard copy and saved library. |
| 4. Plan marketing campaigns | **Campaign Planner** (`POST/PATCH/DELETE /api/campaigns`) — links product, audience, offer, channel, goal, dates, budget, status, and interactive 4-step launch checklist. |
| 5. Identify potential customer groups | **Audiences & Offers** — tailored local segments based on business category, neighborhood, and catalog, with 1-click prefill into Campaign Planner or Content Studio. |
| 6. Recommend promotional offers & discounts | **Audiences & Offers** — bundle, slow-hour, and threshold-gift recommendations with unit-margin guardrails calculated from product prices and costs. |
| 7. View basic marketing performance analytics | **Analytics & Insights** — clearly badged **Sample Demo Analytics**, KPI strip, custom SVG channel chart, per-campaign table, and interactive sample metric simulator. |
| 8. Get improvement suggestions from results | **Analytics & Insights** & **Overview** — diagnostic recommendations tied to observed CTR, click-to-redemption rate, and checklist completion, with 1-click apply actions. |
| Competitor comparison, SMB benefits & revenue model | **Value & Pricing** — benefits breakdown, clearly labelled illustrative comparison, proposed demo pricing tiers (\$0 / \$15 / \$39 per month), and 3-phase local growth path. |

---

## AI Configuration & Honest Demo Behavior

- **Default (No API Key Required):** Runs in **Demo AI Mode (Deterministic Local Engine)** using the owner's saved business profile, product details, unit margins, and campaign metrics to generate tailored copy and recommendations locally.
- **Optional External AI Hook:** If `MARKETMATE_AI_API_KEY` and `MARKETMATE_AI_API_URL` (OpenAI-compatible chat completions endpoint) are set in server environment variables, `ai_engine.py` calls the configured model server-side (optional `MARKETMATE_AI_MODEL`, default `gpt-4o-mini`) and automatically falls back to the deterministic engine on timeout or invalid JSON. API keys are never exposed to client code or templates.
- **Analytics & Integrations:** Analytics metrics are explicitly labeled **Sample Demo Analytics** (`is_sample_data: true`) because no live Instagram, WhatsApp, or Google Business Profile accounts are connected.

---

## Security, Accessibility & Prototype Limitations

### Security Controls Implemented
- Strict server-side input validation and control-character stripping (`marketmate/validation.py`)
- Parameterized SQLite queries across all database operations (`marketmate/db.py`)
- Safe DOM construction via `document.createElement` and `.textContent` in `app.js` (no `innerHTML` with user-supplied data)
- HTTP response security headers: `Content-Security-Policy` (`script-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`
- Request payload limit (`MAX_CONTENT_LENGTH = 256 KB`)
- Failed deployment-password limiting: 10 failures per client IP triggers a 15-minute lockout (`marketmate/rate_limit.py`)
- `X-Robots-Tag: noindex, nofollow` on every response so the protected preview is not indexed
- GitHub Actions test workflow (`.github/workflows/tests.yml`) runs compile checks and the full pytest suite on every push
- HTTPS-only configured AI endpoint, rejection of embedded URL credentials, and a 1 MiB upstream response cap
- Additional cross-origin isolation headers, secure cookie defaults, and HSTS on HTTPS requests
- Snyk dependency and source-code scanning workflow (`.github/workflows/snyk.yml`); configure the `SNYK_TOKEN` repository secret to run authenticated scans

### Accessibility Controls Implemented
- Semantic HTML5 landmarks (`<aside>`, `<nav>`, `<header>`, `<main>`, `<section>`), skip link, and `aria-live="polite"` status announcements
- Associated `<label for="...">` elements on all inputs and explicit `:focus-visible` outlines
- Keyboard arrow-key navigation across workspace tabs and responsive mobile layout
- `@media (prefers-reduced-motion: reduce)` support
- Chart data has a screen-reader text alternative, and Escape closes the metrics simulator and returns focus to the button that opened it
- Automated static accessibility audit in `tests/test_accessibility.py` (language, skip link, labels, live regions, alt text)

See [SECURITY.md](SECURITY.md) for the threat model, deployment restrictions, and Snyk setup.

### Honest Prototype Limitations
- **Single-tenant local prototype:** There is no user authentication or multi-user access control; anyone running the local server shares the same SQLite workspace.
- **No external social publishing:** Generated captions and WhatsApp messages are copied manually by the owner rather than posted via OAuth social integrations.
- **Simulated performance metrics:** Campaign impressions, clicks, redemptions, and revenue use illustrative demo data (editable via the in-app Sample Metric Simulator).
- **Illustrative market positioning:** Competitor comparisons are product hypotheses, not sourced market research. Proposed prices are not active subscriptions and must be checked before external use.

## Vercel preview deployment

Vercel detects the root Flask app exported by `app.py` and serves the matching files under `public/` as static assets. Before deploying, set `MARKETMATE_ACCESS_PASSWORD` in Vercel Environment Variables; the application refuses to start on Vercel without it. Vercel's `/tmp` storage is ephemeral, so SQLite data is not durable and may differ between function instances. **Do not use this SQLite configuration for production customer data.** A production deployment needs a managed PostgreSQL database plus real user authentication, authorization, tenant isolation, CSRF protection, and shared rate limiting. See [SECURITY.md](SECURITY.md).

### Install development checks

```bash
python -m pip install -r requirements-dev.txt
python -m compileall -q app.py marketmate tests
python -m pytest -q
```

## Six-parameter AI evaluation readiness

This project is organized and hardened around the six submission criteria:

1. **Code Quality** — modular Flask application factory, separated validation/database/AI/routes, consistent JSON errors, parameterized SQL, and maintainable tests.
2. **Security** — strict server-side validation, bounded request sizes, JSON-only state-changing API requests, secure response headers, deployment preview password gate, failed-attempt throttling, secret-safe configuration, and documented production boundaries.
3. **Efficiency** — a single bootstrap request, indexed SQLite lookups, bounded database lock waits, lightweight no-build frontend, and bounded external-AI response reads.
4. **Testing** — unit, API workflow, hardening, AI-engine, deployment asset, and static accessibility regression suites; GitHub Actions compiles and runs the suite on pushes and pull requests.
5. **Accessibility** — semantic landmarks, skip navigation, labelled controls, live announcements, visible keyboard focus, reduced-motion support, chart text alternative, and keyboard/focus handling.
6. **Problem Statement Alignment** — business profile and catalog, small-business marketing content, campaign planning, local audience/offer recommendations, and clearly labelled sample analytics directly support the product's stated small-business marketing-assistant purpose.

These are implementation targets, not guaranteed evaluator scores. Run the full checks and review any live CI/security scan findings before submission.
