# MarketMate AI — GitHub and Vercel checklist

## 1. Open and verify locally

1. Extract the ZIP.
2. Open the `MarketMate_AI` folder in VS Code (Antigravity can be used as your coding assistant).
3. Create and activate a virtual environment.
4. Install development dependencies and run checks:

   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   python -m pip install -r requirements-dev.txt
   python -m compileall -q app.py marketmate tests
   python -m pytest -q
   ```

5. Run `python app.py` and check the dashboard, product forms, content generator, campaign planner, analytics, keyboard navigation, and mobile layout.

## 2. Push to GitHub

1. Create a new empty GitHub repository.
2. From the project root, run:

   ```bash
   git init
   git add .
   git commit -m "Prepare MarketMate AI for evaluation"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
   git push -u origin main
   ```

3. Open the repository's **Actions** tab. Wait for the Tests workflow to finish and investigate failures before deploying.
4. For Snyk scanning, add `SNYK_TOKEN` under repository Settings → Secrets and variables → Actions. The scan is not active/verified until that secret is configured and the workflow completes.

## 3. Deploy a protected preview to Vercel

1. Import the GitHub repository into Vercel.
2. Set the Vercel project root to the directory containing `app.py`, `requirements.txt`, and `public/` (the `MarketMate_AI` directory if you push the parent folder).
3. Add `MARKETMATE_ACCESS_PASSWORD` in Vercel → Project Settings → Environment Variables. Use a unique, long, randomly generated value; never commit it.
4. Optionally configure `MARKETMATE_AI_API_KEY`, `MARKETMATE_AI_API_URL` (HTTPS endpoint only), and `MARKETMATE_AI_MODEL` if you have a compatible provider.
5. Deploy a **Preview** first. Verify the password gate, `/api/health`, dashboard styling and JavaScript, browser console, and core workflows. Promote to production only after this preview works as expected.

## Important data warning

This Vercel setup is a **protected preview/demo**, not a production customer deployment. Flask is auto-detected from `app.py`; assets in `public/static/` are served as static files. SQLite is stored in Vercel `/tmp`, which is ephemeral and may not be shared across function instances. Data can reset or differ between instances. Before onboarding real businesses, migrate to managed persistent PostgreSQL and implement real accounts, authorization, tenant isolation, CSRF protection, and shared rate limiting. The single deployment password is not user authentication.

## Submission evidence

Before submitting to the AI evaluator, keep the GitHub Actions test result and any available accessibility/security scan reports. Do not report tests, scans, or live integrations as passing unless their actual run results confirm it. The six target criteria are Code Quality, Security, Efficiency, Testing, Accessibility, and Problem Statement Alignment.
