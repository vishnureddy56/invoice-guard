# The Invoice That Almost Got Paid: Nandyala Vishnu Vardhan Reddy

**InvoiceGuard – AI-Powered Invoice Extraction and Verification System**  
Developer: Nandyala Vishnu Vardhan Reddy  
GitHub: https://github.com/vishnureddy56/invoice-guard

## Live Demo

- Frontend: https://invoiceguard-web-168f.onrender.com
- Backend Health Check: https://invoiceguard-api-168f.onrender.com/api/health

Both services are deployed on Render's free tier (`$0/month`). Because it uses a free backend instance, the first request after sitting idle for around 15 minutes can take 30 to 50 seconds to wake up, and temporary `/tmp` storage resets when the service sleeps or restarts. Please only upload synthetic sample invoices on the live site since login is not implemented yet. Note that while health checks, CORS headers, and private storage blocking (`404` on `/storage/...`) were checked on the live URLs, full end-to-end browser testing on the deployed site still needs a manual walkthrough.

## The problem, in my words

In a city council accounts payable team, invoices arrive as digital PDFs, scanned copies, and phone photos. Checking all of them by hand takes time and small mistakes are easy to miss. Someone might upload the same invoice twice under a different filename, miss a wrong total printed by a vendor, or key in a bill that is missing basic details like a vendor name or invoice number.

Throwing the whole file at an AI model and trusting whatever it spits out does not solve that safely either. If a scan is blurry, the model might misread a number, leave something out, or worse, guess a value that was never on the page. When a bill mixes currencies like USD and INR on different lines, blindly adding those numbers together produces nonsense that still looks clean at a glance.

That is why I split InvoiceGuard into three parts:
- Gemini AI reads the uploaded PDF or image and pulls out structured fields, along with confidence scores and anything it feels unsure about.
- Regular Python code checks every calculation, looks for duplicates, validates currency codes, and stops mixed-currency totals from being verified.
- A person reviews the original file next to the extracted fields, edits anything wrong, and chooses to verify or reject it. The app never approves or pays an invoice automatically.

## Questions I asked (and the answers), and questions I'd still ask

Things I worked out while building:
- What file types should be allowed? Digital PDFs, scanned PDFs, JPG, and PNG up to 15 MB. The backend checks the extension, the actual magic bytes at the start of the file, and the size before saving it.
- How should duplicates be detected? First by the SHA-256 hash of the file bytes, which catches an identical file even if it was renamed. Second by normalizing the vendor name (lowercase, removing punctuation and endings like `Pty Ltd`, `Ltd`, `Inc`, `LLC`) and invoice number (uppercase, stripping dashes and spaces) and comparing against saved records.
- What if required fields are missing? The prompt tells Gemini to return `null` instead of guessing. The verification step then flags missing vendor names, invoice numbers, totals, or missing subtotal/line items and sends the invoice to `needs_review`.
- What confidence score triggers review? Anything below `0.80` (configurable through `CONFIDENCE_REVIEW_THRESHOLD`) raises a warning and requires a human to check it.
- How should currencies work? The default is Indian Rupee (`INR`, shown like `₹1,00,000.00`), used only when no currency is printed on the document. If a bill clearly shows `USD`, `EUR`, `GBP`, or another valid ISO-4217 code, that currency is kept as-is with no conversion. A bare `$` symbol without a country clue is flagged as ambiguous instead of guessed as `INR`. If two line items show different currencies (say `USD` and `INR`), the backend refuses to add them, sets `math_verified` to `false`, raises a critical `MIXED_CURRENCY_DETECTED` flag, and blocks marking the invoice verified (`HTTP 400`).
- What if Gemini is down or the API key is missing? The document is still saved privately with status `extraction_failed` and a clear error notice, and `currency` stays `null` (`unknown`) so it never pretends `INR` was detected. Users can enter data manually or hit Re-Extract with AI later.

Questions I would still ask a real council finance team:
- Who is allowed to verify or reject an invoice, and should high-value bills require a second approval?
- What accounting or ERP software do they already use, and does this need purchase order (3-way) matching?
- How long do invoices and audit logs need to be kept, and must data stay inside a specific country or cloud region?
- How should credit notes, mixed GST rates, partial payments, and real exchange-rate workflows be handled?
- Should we also flag near-duplicates where the vendor, date, and amount match even if the invoice number changed?
- Would council privacy policy allow sending real vendor bills to the standard Gemini API, or would they require something private like Vertex AI?

I wrote down more notes on this in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

## Assumptions I made

- The tool is strictly for checking and reviewing invoices. It has no auto-approval and no payment execution logic.
- SQLite and a private local folder (`backend/storage/`) are good enough for a prototype so anyone can run it locally without setting up Postgres or cloud buckets. On Render's free tier these live in `/tmp` and are temporary.
- There is no user login or role system yet, so only synthetic invoices should be uploaded.
- Default settings are `INR` (only when nothing is printed), a rounding tolerance of `0.02`, a confidence threshold of `0.80`, and a 15 MB upload cap. These can be changed in `backend/.env`.
- `GEMINI_API_KEY` lives only on the backend and is never sent to the browser.

## What I built and how to run it

### Tech stack
- Frontend: React 19, TypeScript, Vite, Tailwind CSS v4, Lucide icons (plain `useState` and `fetch`, without extra state or form libraries)
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLite (`sqlite3`)
- AI: Google Gemini API (`gemini-2.5-flash` by default, configurable with `GEMINI_MODEL`) through the official `google-genai` SDK
- Tests: `pytest`

### How it works in practice
1. When you upload a PDF, JPG, or PNG, `backend/app/services/storage.py` checks its extension, magic bytes, and size, then saves it under a UUID filename outside any public static folder. Previews are served through `GET /api/invoices/{id}/document`.
2. `backend/app/services/extraction.py` sends the file to Gemini using a structured Pydantic schema and short retry/backoff (up to two retries on transient `503 UNAVAILABLE` errors). It extracts vendor name, ABN or tax ID, vendor address, invoice number, invoice and due dates, currency code and raw symbol, line items (with per-line currency when shown), subtotal, tax, total, confidence scores, and uncertain fields.
3. `backend/app/services/duplicate.py` checks for exact SHA-256 file matches and normalized vendor + invoice number matches. On the frontend, duplicates show a View Original button that opens the matched record.
4. `backend/app/services/verification.py` independently recalculates `quantity * unit_price` for each line item, sums them for the subtotal, and adds tax to check the grand total within `0.02`. It refuses to sum lines when mixed currencies are found, validates currency codes as ISO-4217 3-letter codes (`RS.` and `123` return `HTTP 422`), and flags missing totals, subtotals, vendors, or invoice numbers.
5. The React UI shows the document preview on the left and an editable form on the right. Clerks can fix header fields, vendor address, currency (dropdown), dates, amounts, and line items (with per-row currency and mismatch hints), save to re-run verification, mark verified or rejected, retry AI extraction, and check the audit history table.

### Environment variables

Copy `backend/.env.example` to `backend/.env` and fill in your key:
- `GEMINI_API_KEY` — backend-only Gemini API key
- `GEMINI_MODEL` — defaults to `gemini-2.5-flash`
- `CORS_ORIGINS` — defaults to `http://localhost:5173,http://127.0.0.1:5173`
- `DATABASE_PATH` — defaults to `./invoiceguard.db`
- `PRIVATE_STORAGE_DIR` — defaults to `./storage`
- `MAX_UPLOAD_SIZE_MB` — defaults to `15`
- `CONFIDENCE_REVIEW_THRESHOLD` — defaults to `0.80`
- `MATH_TOLERANCE` — defaults to `0.02`

In `frontend/.env` (optional for local dev):
- `VITE_API_BASE_URL` — leave blank locally so Vite proxies `/api` to `http://127.0.0.1:8000`. Set this to the backend HTTPS URL when building a hosted static site.

Tables (`invoices`, `invoice_line_items`, `audit_events`) are created automatically when the backend starts, including lightweight column checks for older local SQLite files.

### Local setup (Windows PowerShell)

Backend (terminal 1, from `backend/`):
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add your Gemini API key to backend\.env
uvicorn app.main:app --reload --port 8000
```

Frontend (terminal 2, from `frontend/`):
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. If ports `8000` or `5173` are busy on your machine, you can start them on `8010` and `5174` instead:
```powershell
# Backend
cd backend
$env:CORS_ORIGINS = "http://localhost:5174,http://127.0.0.1:5174"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010

# Frontend
cd frontend
$env:VITE_API_BASE_URL = "http://127.0.0.1:8010"
npx vite --host 127.0.0.1 --port 5174
```

Deployment steps for Render's free tier are in [render.yaml](render.yaml) and [docs/RENDER_DEPLOYMENT_GUIDE.md](docs/RENDER_DEPLOYMENT_GUIDE.md).

## How I checked it works

Commands to reproduce locally:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v

cd frontend
npm run build
```

What actually passed:
- Backend tests (`pytest -v`): 17 passed, 0 failed (1 Starlette `TestClient` deprecation warning). Tests cover arithmetic checks, vendor and invoice number normalization, duplicate detection, invalid/empty/spoofed/oversized upload rejections, path traversal protection, API key non-disclosure on `/api/health`, malformed Gemini JSON fallback, explicit `null` updates via `PATCH`, audit trail ordering, `INR`/`USD`/`EUR`/`GBP` preservation, HTTP `422` rejection on invalid currency codes (`RS.`, `123`, `""`, `ZZZ`), blocking verification (`HTTP 400`) on mixed `USD` + `INR` invoices, ambiguous `$` handling, extraction failures leaving currency unknown, and `503` retry logic.
- Frontend production build (`npm run build`): passed with 0 TypeScript or Vite errors.
- Live Gemini API tests on local backend (`gemini-2.5-flash`, synthetic files, no mocks):
  - Clean PDF (`bayside_clean.pdf`) — extracted cleanly, `math_verified: true`, `status: verified`.
  - Scanned PNG (`southern_cross_scan.png`, rotated `-1.5°` and blurred) — extracted cleanly, `math_verified: true`, `status: verified`.
  - Duplicate upload (`civic_fleet_original.pdf` then `civic_fleet_resubmitted.pdf`) — second upload flagged `exact_file_duplicate` and `needs_review`.
  - Wrong grand total (`apex_wrong_total.pdf`, printed `675.00` instead of `500 + 50 = 550.00`) — flagged `TOTAL_MATH_MISMATCH` and `needs_review`.
  - Incomplete invoice (`missing_vendor_and_invnum.pdf`) — returned `null` for missing vendor and invoice number instead of making them up, raised critical missing flags, and sent to `needs_review`.
  - Multi-currency checks — detected `INR` (`₹1,00,000.00 + ₹18,000.00`), `EUR` (`€`), and `GBP` (`£`) cleanly; after tightening the prompt and verification code, bare `$` returned `currency: null` with `AMBIGUOUS_CURRENCY`, unspecified currency defaulted to `INR` with `CURRENCY_DEFAULTED`, and mixed `$100.00 + ₹5,000.00` stopped summation (`calculated_total: null`, `math_verified: false`, `MIXED_CURRENCY_DETECTED`, `needs_review`).
- Live Render checks: verified `200 OK` on the frontend URL, `200 OK` with `gemini_configured: true` on `/api/health`, matching `Access-Control-Allow-Origin` headers on `GET` and `OPTIONS` for `/api/invoices`, and `404` on `/storage/test.pdf`.

What has not been verified yet:
- Automated end-to-end browser tests were not run because Chrome remote debugging was unavailable in this environment.
- Full manual browser walkthrough on the live Render deployment still needs to be done by hand.
- Live Gemini checks used generated sample PDFs and PNGs rather than messy real-world multi-page vendor invoices.

## How I used AI tools

I tried to keep the roles separate and clear:
- Google Antigravity helped me scaffold the FastAPI and React code, write `pytest` tests, run live Gemini API checks, track down bugs (like Gemini rejecting `Dict[str, float]` / `additionalProperties` in `response_schema`, `PATCH` ignoring explicit `null`, stale `review_required` counts, mixed-currency lines slipping through, and keyboard accessibility gaps), and clean up documentation.
- ChatGPT was used to review progress summaries and check how clearly I was explaining the design.
- Google Gemini API (`gemini-2.5-flash`) runs inside `backend/app/services/extraction.py` to pull structured data out of uploaded documents.
- Everything else — file checks, math recalculations, duplicate detection, ISO currency validation, and final verify/reject actions — is plain code and human review.

I kept notes on prompts, decisions, and bugs fixed in [docs/AI_DEVELOPMENT_LOG.md](docs/AI_DEVELOPMENT_LOG.md).

## What I'd do next with more time

- Add real authentication and role permissions (for example clerk vs. manager) before letting anyone touch real vendor bills.
- Move off SQLite and temporary `/tmp` storage to managed PostgreSQL and private object storage (like S3, GCS, or Cloudflare R2) so data stays put across restarts.
- Add purchase order matching and near-duplicate checks for invoices with matching vendor, date, and amount but different invoice numbers.
- Test extraction accuracy against a bigger collection of real multi-page, skewed, and handwritten invoices.
- Add Playwright browser tests in CI, basic rate limiting, and chunked streaming uploads instead of reading the whole file into memory first.

## Demo: link to 3–5 min video

- Demo Video (Google Drive): https://drive.google.com/file/d/1KNmIX4hIYIZOEvaynTbUS4Yz2D77Te86/view?usp=sharing

Live deployment links (free-tier demo, synthetic invoices only):
- Frontend: https://invoiceguard-web-168f.onrender.com
- Backend Health Check: https://invoiceguard-api-168f.onrender.com/api/health

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — system architecture, API routes, and data flow
- [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) — answered questions, assumptions, and open questions
- [docs/AI_DEVELOPMENT_LOG.md](docs/AI_DEVELOPMENT_LOG.md) — how AI tools were used, decisions, and bugs fixed
- [docs/VERIFICATION_LOG.md](docs/VERIFICATION_LOG.md) — five live Gemini invoice test scenarios
- [docs/LIVE_TEST_REPORT.md](docs/LIVE_TEST_REPORT.md) — initial live Gemini test report and schema bug fix
- [docs/UI_UX_AUDIT.md](docs/UI_UX_AUDIT.md) — UI and accessibility audit notes
- [docs/DEPLOYMENT_READINESS.md](docs/DEPLOYMENT_READINESS.md) — security check and manual browser checklist
- [docs/RENDER_DEPLOYMENT_GUIDE.md](docs/RENDER_DEPLOYMENT_GUIDE.md) — step-by-step free Render deployment guide
