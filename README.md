# The Invoice That Almost Got Paid: N. Vishnu Reddy

InvoiceGuard is a prototype I built for a city council accounts payable team. It lets staff upload PDF or image invoices, pull out the key fields with Google Gemini, check the math with normal Python code, spot possible duplicates, and review anything suspicious before deciding whether to verify or reject it.

Repository: https://github.com/vishnureddy56/invoice-guard

## The problem, in my words

When an accounts payable team checks invoices by hand, two things go wrong often. People spend a lot of time typing numbers from PDFs and scans into spreadsheets, and mistakes slip through — like paying the same invoice twice under a different filename, missing a wrong total printed on a bill, or entering an invoice with missing vendor details.

Just using an AI tool to read the invoice is not safe enough either. An AI model can misread a blurry digit, miss a line item, or make up a field that is not really there. If nobody double-checks the output, bad numbers still get paid.

I built InvoiceGuard so the workflow is split into three clear steps:
- **AI reads the document:** Gemini extracts fields from the PDF or image and tells us what it is unsure about.
- **Plain Python checks the numbers:** Our backend recalculates line items, subtotals, and totals itself and checks for duplicates.
- **A human makes the call:** A staff member looks at the original file next to the extracted data, fixes any mistakes, and clicks verify or reject. The app never approves or pays an invoice on its own.

## Questions I asked (and the answers), and questions I'd still ask

**Questions answered while building the prototype:**
- **Which file formats should it accept?** Digital PDFs, scanned PDFs, JPG, and PNG images up to 15 MB. The backend checks the file extension, the real file signature bytes (not just the filename), and the file size.
- **How should duplicates be caught?** Two ways: first by comparing the SHA-256 hash of the file (this catches the exact same file even if someone renames it), and second by cleaning up the vendor name (lowercase, removing punctuation and endings like `Pty Ltd`, `Ltd`, `Inc`, `LLC`) and invoice number (uppercase, removing spaces and dashes) and matching against saved invoices.
- **What if a field is missing from the invoice?** The prompt tells Gemini to return `null` instead of guessing. The verification code then flags missing required fields (vendor name, invoice number, total amount, or missing subtotal/line items) and marks the invoice as needing review.
- **When does a low confidence score trigger review?** Any field with confidence below `0.80` (configurable with `CONFIDENCE_REVIEW_THRESHOLD`) raises a warning and forces human review.
- **What if the Gemini API fails or the API key is missing?** The uploaded file is still saved privately with status `extraction_failed` and a clear error message, so no document gets lost. Staff can enter details manually or click **Re-Extract with AI** later.
- **Should the app ever pay invoices automatically?** No. It only helps staff check and verify invoices.

**Questions I would still ask a real council finance team:**
- Who is allowed to verify or reject an invoice, and should large amounts require a second manager to approve?
- Which finance system does the council already use (for example SAP, Xero, or TechnologyOne), and do we need to match invoices against purchase orders?
- How long must invoices and audit logs be stored, and do files need to stay in a specific country/region?
- How should credit notes, mixed tax rates, partial payments, and foreign currencies be handled?
- Should we also flag near-duplicates (same vendor, date, and amount with a different invoice number) or bank account changes?
- Is using the standard Google Gemini API allowed for real vendor documents, or would the council need a private cloud setup like Vertex AI?

More detail is in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

## Assumptions I made

- **Human-in-the-loop only:** There is no auto-payment or auto-approval feature. A person always reviews flagged invoices.
- **Simple local storage for the prototype:** I used SQLite and a private local folder (`backend/storage/`) instead of setting up PostgreSQL and cloud buckets so the project is easy to run and understand. On Render's free tier, this storage is temporary (`/tmp`).
- **No login system yet:** User authentication and roles are not built in this version. Only synthetic sample invoices should be used until login is added.
- **Default currency and rounding tolerance:** Defaults are `INR` (₹, formatted like `₹1,00,000.00`), a math tolerance of `0.02`, a confidence threshold of `0.80`, and a 15 MB upload limit. If an invoice explicitly uses another currency (like `USD` or `EUR`), the app keeps that currency without converting it. All of these settings can be changed in `.env`.
- **Server-side API key:** `GEMINI_API_KEY` stays strictly in `backend/.env` and is never sent to the frontend.

## What I built and how to run it

### Tech stack
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Lucide icons (using plain `useState` and `fetch` — no extra state or form libraries).
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLite (`sqlite3`).
- **AI:** Google Gemini API (`gemini-2.5-flash` by default, configurable via `GEMINI_MODEL`) using the official `google-genai` SDK.
- **Tests:** `pytest`.

### How the app works
1. **Upload and extraction:** A user uploads a PDF, JPG, or PNG. `backend/app/services/storage.py` checks the file type, magic bytes, and size, then saves it privately under a UUID name. `backend/app/services/extraction.py` sends the bytes to Gemini with a structured schema and asks for vendor info, invoice number, dates, line items, subtotal, tax, total, confidence scores, and uncertain fields.
2. **Duplicate detection:** `backend/app/services/duplicate.py` checks the file's SHA-256 hash and the normalized vendor name + invoice number against existing rows in SQLite. If it matches, the invoice gets flagged and shows a **View Original** button.
3. **Math verification:** `backend/app/services/verification.py` does not trust the totals returned by Gemini. It recalculates `quantity * unit_price` for each line item, adds them up for the subtotal, and adds tax to check the grand total within `0.02`. If subtotal and line items are both missing, it marks math verification as false instead of assuming it is fine.
4. **Human review and audit trail:** The React app shows the original PDF or image on the left and an editable form on the right (including vendor name, ABN/tax ID, address, invoice number, dates, amounts, and line items with mismatch hints). Clerks can edit values, save to re-run verification, mark an invoice verified or rejected, or retry AI extraction. Every upload, edit, and re-extraction is recorded in the `audit_events` table.
5. **Queue and history:** The dashboard shows summary counts (total, needs review, verified, duplicates), search by vendor/invoice number/filename, and status filter pills.

### Environment variables

Copy `backend/.env.example` to `backend/.env` and set your key:

- `GEMINI_API_KEY` — your Gemini API key (keep this secret, backend only)
- `GEMINI_MODEL` — defaults to `gemini-2.5-flash`
- `CORS_ORIGINS` — defaults to `http://localhost:5173,http://127.0.0.1:5173`
- `DATABASE_PATH` — defaults to `./invoiceguard.db` (relative to `backend/`)
- `PRIVATE_STORAGE_DIR` — defaults to `./storage`
- `MAX_UPLOAD_SIZE_MB` — defaults to `15`
- `CONFIDENCE_REVIEW_THRESHOLD` — defaults to `0.80`
- `MATH_TOLERANCE` — defaults to `0.02`

Optional frontend variable in `frontend/.env`:
- `VITE_API_BASE_URL` — leave empty for local dev (Vite proxies `/api` to `http://127.0.0.1:8000`). Set this to the backend HTTPS URL when building for a hosted static site.

SQLite tables (`invoices`, `invoice_line_items`, `audit_events`) are created automatically when the backend starts.

### Running locally (Windows PowerShell)

**1. Start the backend (from `backend/`):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Open backend\.env and add your real GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
```

**2. Start the frontend (in a second terminal, from `frontend/`):**
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

If ports `8000` or `5173` are already taken on your machine, you can run them on `8010` and `5174`:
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

### Deployment status
The app is **not deployed yet** and currently runs locally only. A free-tier Render Blueprint ([render.yaml](render.yaml)) and setup steps ([docs/RENDER_DEPLOYMENT_GUIDE.md](docs/RENDER_DEPLOYMENT_GUIDE.md)) are ready in the repo (`$0/mo` with a Free Web Service and Free Static Site). Note that Render's free backend uses temporary `/tmp` storage, so uploaded files and the SQLite database reset when the service sleeps or restarts.

## How I checked it works

### Run the checks yourself
```powershell
# Backend tests (uses temporary isolated SQLite databases)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend type-check and production build
cd frontend
npm run build
```

### Actual results
- **Backend tests (`pytest -v`):** **12 passed, 0 failed** (covering math checks, vendor/invoice normalization, duplicate detection, invalid/empty/spoofed/oversized upload rejection, path traversal protection, API key not leaking from `/api/health`, malformed AI JSON fallback, clearing fields to `null` via `PATCH`, resolving `review_required` when verified, and audit trail ordering).
- **Frontend build (`npm run build`):** **Passed with 0 TypeScript or Vite errors.**
- **Live Gemini API tests (`gemini-2.5-flash`, no mocks):** Ran 5 synthetic test invoices through `POST /api/invoices/upload` (full details in [docs/VERIFICATION_LOG.md](docs/VERIFICATION_LOG.md) and [docs/LIVE_TEST_REPORT.md](docs/LIVE_TEST_REPORT.md)):
  1. **Clean PDF (`bayside_clean.pdf`)** — extracted all fields accurately, `math_verified: true`, `status: verified`, `0.99` confidence.
  2. **Scanned PNG (`southern_cross_scan.png`, rotated `-1.5°` and slightly blurred)** — extracted all fields accurately, `math_verified: true`, `status: verified`, `0.99` confidence.
  3. **Duplicate invoice (`civic_fleet_original.pdf` uploaded again as `civic_fleet_resubmitted.pdf`)** — second upload flagged `exact_file_duplicate`, `POTENTIAL_DUPLICATE`, and `needs_review`.
  4. **Wrong grand total (`apex_wrong_total.pdf`, printed `675.00` instead of `500 + 50 = 550.00`)** — extracted `675.00`, recalculated `550.00`, flagged `TOTAL_MATH_MISMATCH`, and set `needs_review`.
  5. **Incomplete invoice (`missing_vendor_and_invnum.pdf`)** — returned `null` for missing vendor name and invoice number instead of inventing them, raised `MISSING_VENDOR_NAME` and `MISSING_INVOICE_NUMBER`, and set `needs_review`.

### Current limitations
- **No automated browser E2E run:** Chrome DevTools remote debugging was unavailable in this environment, so I could not record automated browser clicks or screenshots. Manual browser testing steps are listed in [docs/DEPLOYMENT_READINESS.md](docs/DEPLOYMENT_READINESS.md).
- **Synthetic test invoices:** The live Gemini tests used generated PDF and PNG invoices rather than messy real-world multi-page council vendor bills.
- **No authentication / temporary free storage:** There is no login system yet, and the planned free Render deployment resets `/tmp` data when the backend sleeps or restarts.

## How I used AI tools

I kept a clear line between using AI to help build the app, using AI inside the app, and plain code:
- **Google Antigravity (coding assistant):** Helped scaffold the FastAPI and React code, write the `pytest` tests, run the live API checks, fix bugs (like Gemini rejecting `Dict[str, float]` / `additionalProperties` in `response_schema`, `PATCH` ignoring `null`, stale `review_required` flags, and missing keyboard accessibility), and organize the documentation.
- **ChatGPT:** Used to review my progress summary and think through how to explain the project clearly.
- **Google Gemini API (`gemini-2.5-flash` at runtime):** Used only inside `backend/app/services/extraction.py` to pull structured data out of uploaded invoices.
- **No AI for decisions or math:** File checks, math recalculations, duplicate matching, and final approvals are all regular Python code and human actions.

Key prompts, bugs, and fixes are recorded in [docs/AI_DEVELOPMENT_LOG.md](docs/AI_DEVELOPMENT_LOG.md). There are no public transcript share links for these sessions.

## What I'd do next with more time

- Add proper login and role permissions (for example council SSO with clerk and manager roles) before using real invoices.
- Move from SQLite and local disk storage to managed PostgreSQL and private cloud object storage (like S3, GCS, or Cloudflare R2) so data stays safe and persists across restarts.
- Add purchase order matching and near-duplicate checks (same vendor, date, and amount even with a different invoice number).
- Test extraction accuracy on a bigger set of real, multi-page, and handwritten invoices.
- Add automated browser tests (for example Playwright) and basic monitoring/rate limiting.
- Switch file uploads to streamed chunk reading instead of reading the whole file into memory before checking size.

## Demo: link to 3–5 min video

Pending — I will add the 3–5 minute demo video link here once it is recorded.

*(The app is not deployed live yet; instructions for a free Render deployment are in [docs/RENDER_DEPLOYMENT_GUIDE.md](docs/RENDER_DEPLOYMENT_GUIDE.md).)*

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — system design, API endpoints, and data flow
- [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) — questions answered, assumptions, and open questions
- [docs/AI_DEVELOPMENT_LOG.md](docs/AI_DEVELOPMENT_LOG.md) — AI tools used, decisions, and bugs fixed
- [docs/VERIFICATION_LOG.md](docs/VERIFICATION_LOG.md) — results of the 5 live Gemini test cases
- [docs/LIVE_TEST_REPORT.md](docs/LIVE_TEST_REPORT.md) — initial live Gemini test report and schema fix
- [docs/UI_UX_AUDIT.md](docs/UI_UX_AUDIT.md) — UI and accessibility audit notes
- [docs/DEPLOYMENT_READINESS.md](docs/DEPLOYMENT_READINESS.md) — security check and manual browser checklist
- [docs/RENDER_DEPLOYMENT_GUIDE.md](docs/RENDER_DEPLOYMENT_GUIDE.md) — step-by-step free Render deployment guide
