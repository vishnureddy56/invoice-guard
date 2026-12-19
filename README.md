# The Invoice That Almost Got Paid: N. Vishnu Reddy

**Project:** InvoiceGuard — AI-Assisted Invoice Extraction & Deterministic Verification Prototype  
**Repository:** https://github.com/vishnureddy56/invoice-guard

---

## The problem, in my words

A city council's accounts payable (AP) team processes vendor invoices arriving as digital PDFs, scanned PDFs, and phone/scanner images. Paying an invoice twice, paying the wrong total, or posting an invoice with missing vendor details wastes public funds and creates audit issues.

Manual data entry is slow and error-prone, while pure OCR or naive AI extraction creates a different danger: **confident-looking mistakes**. An AI model can misread a blurred digit, guess a missing invoice number, or fail to notice that a vendor printed a wrong grand total.

**InvoiceGuard** solves this with a strict three-part boundary:
1. **AI extracts** structured data from the PDF or image (and reports uncertainty rather than guessing).
2. **Deterministic Python code verifies** every calculation, normalizes vendor/invoice identifiers to flag duplicates, and raises explicit review flags.
3. **Humans decide** — clerks inspect the original document side-by-side with extracted fields, correct mistakes, save to re-verify, and resolve reviews. **The system never automatically authorizes or executes payments.**

---

## Questions I asked (and the answers), and questions I'd still ask

### Questions considered & answered by design
- **What invoice formats are expected?**
  Digital PDFs, scanned PDFs, JPG, and PNG images (validated server-side by extension, magic-byte file signature, and a 15 MB default size cap).
- **How should duplicate invoices be identified?**
  Two checks in `backend/app/services/duplicate.py`: (1) exact file SHA-256 hash match (catches identical files even when renamed), and (2) normalized `vendor_name` (lowercased, punctuation removed, legal suffixes like `Pty Ltd`, `Ltd`, `Inc`, `LLC` stripped) + normalized `invoice_number` (uppercased, separators stripped).
- **What happens when invoice information is missing?**
  The Gemini prompt forbids fabricating missing values and requires `null`. Deterministic verification flags `MISSING_VENDOR_NAME`, `MISSING_INVOICE_NUMBER`, `MISSING_TOTAL_AMOUNT`, and `MISSING_SUBTOTAL_OR_LINE_ITEMS`, routing the invoice to `needs_review`.
- **What confidence level requires human review?**
  Any field with AI-reported confidence below `0.80` (`CONFIDENCE_REVIEW_THRESHOLD`, configurable via `.env`) raises a `LOW_CONFIDENCE_FIELD` flag and forces `review_required = true`.
- **Can the system automatically authorize or pay invoices?**
  No. Even when all checks pass (`status = verified`), InvoiceGuard is strictly a verification and decision-support tool — it has no payment rails or auto-approval logic.

### Assumptions made where no council spec was available
- Default currency is `AUD`, rounding tolerance is `0.02` (`MATH_TOLERANCE`), and upload size limit is `15 MB`.
- Local SQLite and private local disk storage (`backend/storage/`) are acceptable for a single-user prototype with synthetic invoices.

### Questions I'd still ask the council AP team
1. **Who is authorized to verify or reject an invoice?** Should there be maker/checker approval tiers (e.g., invoices above \$5,000 requiring a manager)?
2. **Should InvoiceGuard integrate with an existing finance/ERP platform** (e.g., TechnologyOne, SAP, Xero) and validate purchase orders (3-way matching: PO vs. Goods Receipt vs. Invoice)?
3. **What is the legal retention period and data-residency requirement** for vendor invoices and audit logs (e.g., onshore Australian cloud regions)?
4. **How should credit notes, multi-currency invoices, and tax-exempt/mixed-GST line items** be handled?
5. **Do we need near-duplicate detection** (same vendor, same date, same total, different invoice number) and vendor bank-account change alerts?
6. **Is sending vendor invoices to the external Google Gemini API approved** under the council's privacy and procurement policy, or is an enterprise DPA / Vertex AI private endpoint required?

Full details are documented in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

---

## Assumptions I made

- **No auto-payment:** Human AP officers retain final approval authority; AI is advisory only.
- **Prototype persistence:** SQLite (`backend/invoiceguard.db`) and private local storage (`backend/storage/`) keep setup simple without external infrastructure. Production would migrate to PostgreSQL and encrypted private object storage.
- **No authentication in prototype:** User login/SSO (e.g., Azure AD / OIDC) is out of scope for this prototype stage. Only **synthetic demonstration invoices** should be used until authentication is added.
- **Conservative thresholds:** `CONFIDENCE_REVIEW_THRESHOLD=0.80` and `MATH_TOLERANCE=0.02` favor flagging edge cases for review rather than letting errors slip through.
- **Server-side secrets & graceful degradation:** `GEMINI_API_KEY` stays strictly in `backend/.env`. If it is missing or the API fails, uploaded files are still stored privately with `status = extraction_failed` so no document is lost.

---

## What I built and how to run it

### Main Features
- **Invoice Upload & Private Storage:** Drag-and-drop or keyboard-accessible file upload (`.pdf`, `.jpg`, `.jpeg`, `.png`) validated server-side via magic bytes and size limits, stored under UUID filenames outside public static directories.
- **Structured AI Extraction:** Official `google-genai` SDK (`gemini-2.5-flash` default, configurable via `GEMINI_MODEL`) extracts vendor name, ABN/tax ID, vendor address, invoice number, invoice/due dates, currency, line items, subtotal, tax, total, per-field confidence scores, and uncertain fields.
- **Deterministic Financial Verification:** Independently recalculates `quantity * unit_price`, sum of line items (`calculated_subtotal`), and `subtotal + tax_amount` (`calculated_total`) and compares against printed totals within `MATH_TOLERANCE`.
- **Duplicate Detection:** Exact SHA-256 hash matching + normalized vendor/invoice number matching, with a **View Original** button to jump straight to the matching record.
- **Side-by-Side Human Review Workspace:** Inline PDF/image preview alongside editable vendor info (including address), dates, amounts, editable line items (with live row mismatch hints), per-field confidence badges, review flags, **Save & Re-Verify / Mark Verified / Reject / Re-Extract with AI** actions, and a chronological **Audit Trail**.
- **Review Queue & History:** KPI summary cards, search (vendor, invoice #, filename), status filter pills, and filter-aware empty states.

### Technology Stack (Kept Simple & Modular)
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4 (`@tailwindcss/vite`), Lucide Icons (plain `useState` + `fetch`, no extra state or form libraries)
- **Backend:** Python 3.12, FastAPI, Pydantic v2 (`pydantic-settings`), SQLite (`sqlite3`)
- **AI:** Google Gemini API via the official `google-genai` SDK
- **Testing:** `pytest`

### Architecture & Data Flow

```text
Upload (PDF/JPG/PNG)
  └─► POST /api/invoices/upload
        ├─► storage.py: validate extension, magic bytes, size → backend/storage/<uuid>.<ext>
        ├─► extraction.py: google-genai (_GeminiInvoiceSchema) → ExtractedInvoiceData
        │                  (graceful fallback to extraction_failed on error)
        ├─► duplicate.py: exact SHA-256 + normalized vendor/invoice #
        └─► verification.py: deterministic line-item/subtotal/total recalculation + ReviewFlags
              └─► SQLite (invoices, invoice_line_items, audit_events)
                    └─► React Review Queue & Split-Pane Editor
                          └─► PATCH /api/invoices/{id} → re-run duplicate & math checks + audit log
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full details and API routes.

### Environment Variables

| File | Variable | Default | Purpose |
| --- | --- | --- | --- |
| `backend/.env` | `GEMINI_API_KEY` | *(required for AI)* | Server-side Google Gemini API key (never exposed to frontend) |
| `backend/.env` | `GEMINI_MODEL` | `gemini-2.5-flash` | Configurable Gemini model name |
| `backend/.env` | `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed browser origins |
| `backend/.env` | `DATABASE_PATH` | `./invoiceguard.db` | SQLite DB path (relative to `backend/`) |
| `backend/.env` | `PRIVATE_STORAGE_DIR` | `./storage` | Private upload storage dir (outside public static routes) |
| `backend/.env` | `MAX_UPLOAD_SIZE_MB` | `15` | Upload size limit |
| `backend/.env` | `CONFIDENCE_REVIEW_THRESHOLD` | `0.80` | Minimum confidence before flagging for review |
| `backend/.env` | `MATH_TOLERANCE` | `0.02` | Acceptable rounding delta |
| `frontend/.env` | `VITE_API_BASE_URL` | *(empty = Vite proxy)* | Optional explicit backend URL (required for production static builds) |

SQLite tables (`invoices`, `invoice_line_items`, `audit_events`) and `backend/storage/` are automatically created on backend startup via FastAPI's `lifespan` hook.

### How to Run Locally (Windows PowerShell)

**1. Backend setup & start (run from `backend/`):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit backend\.env and add your real GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
```

**2. Frontend setup & start (in a second terminal, from `frontend/`):**
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

*(If ports `8000` or `5173` are occupied locally, run backend with `--port 8010` and `$env:CORS_ORIGINS="http://localhost:5174,http://127.0.0.1:5174"`, and frontend with `$env:VITE_API_BASE_URL="http://127.0.0.1:8010"; npx vite --host 127.0.0.1 --port 5174`.)*

---

## How I checked it works

### Reproducing Automated Checks (Windows PowerShell)
```powershell
# Backend unit & integration tests (isolated temp SQLite DB)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check & production build
cd frontend
npm run build
```

### Verification Summary
- **Backend Automated Tests (`pytest -v`):** **12 passed, 0 failed** covering math verification, vendor/invoice normalization, duplicate detection, invalid/empty/spoofed/oversized upload rejection, path traversal protection, API key non-disclosure, malformed AI JSON fallback, explicit `null` `PATCH` updates, officer verification clearing `review_required`, and audit trail ordering.
- **Frontend Build (`npm run build`):** **Passed with 0 TypeScript or Vite errors.**
- **Live Gemini API Tests (`gemini-2.5-flash`, no mocks):** Executed 5 real upload scenarios against `POST /api/invoices/upload` (see [docs/VERIFICATION_LOG.md](docs/VERIFICATION_LOG.md) and [docs/LIVE_TEST_REPORT.md](docs/LIVE_TEST_REPORT.md)):
  1. **Clean Digital PDF (`bayside_clean.pdf`)** → `verified`, `math_verified: true`, `0.99` confidence.
  2. **Scanned PNG (`southern_cross_scan.png`, rotated `-1.5°`, blurred)** → `verified`, `math_verified: true`, `0.99` confidence.
  3. **Duplicate Invoice (`civic_fleet_original.pdf` → `civic_fleet_resubmitted.pdf`)** → second upload flagged `exact_file_duplicate`, `POTENTIAL_DUPLICATE` (critical), `needs_review`.
  4. **Incorrect Grand Total (`apex_wrong_total.pdf`, printed `675.00` vs `500 + 50 = 550.00`)** → `math_verified: false`, `TOTAL_MATH_MISMATCH` (critical), `needs_review`.
  5. **Incomplete Invoice (`missing_vendor_and_invnum.pdf`)** → AI returned `null` (did not fabricate vendor/invoice #), `MISSING_VENDOR_NAME`, `MISSING_INVOICE_NUMBER`, `needs_review`.

### Known Limitations
- **No automated browser E2E run executed:** Chrome DevTools remote debugging (`DevToolsActivePort`) was unavailable in the test environment, so interactive visual walkthroughs must be run manually using the checklist in [docs/DEPLOYMENT_READINESS.md](docs/DEPLOYMENT_READINESS.md).
- **Synthetic test documents:** Live Gemini tests used generated PDFs/PNGs; real multi-page council vendor PDFs (complex tables, stamps, handwritten edits) should be tested before any real pilot.
- **No authentication / ephemeral free hosting:** Prototype has no login/SSO and uses local SQLite + disk storage.

---

## How I used AI tools

I clearly distinguish three separate roles of AI in this project:

1. **AI-assisted development (Google Antigravity & ChatGPT):**
   - **Google Antigravity** (coding agent) was used to scaffold the FastAPI + React codebase, implement endpoints and tests, execute live API checks, catch and fix bugs (e.g., Gemini `additionalProperties` rejection, `PATCH` `null` handling, stale `review_required` state), polish keyboard accessibility, and update documentation.
   - **ChatGPT** was used to review progress summaries and refine problem framing/interview readiness (progress summary shared directly in conversation).
   - No external transcript URLs are linked because no public share links exist. Key prompts, decisions, bugs, and human reviews are documented in [docs/AI_DEVELOPMENT_LOG.md](docs/AI_DEVELOPMENT_LOG.md).
2. **Runtime AI extraction (Google Gemini API — `gemini-2.5-flash`):**
   - Used *only* inside `backend/app/services/extraction.py` to turn uploaded PDF/image invoices into structured JSON with confidence scores and uncertain-field lists.
3. **Deterministic verification & human decision-making (No AI):**
   - All arithmetic recalculations (`verification.py`), duplicate checks (`duplicate.py`), file validation (`storage.py`), and final approvals/rejections are strictly non-AI code and human actions.

---

## What I'd do next with more time

1. **Authentication & Role-Based Access Control (RBAC):** Add council SSO (OIDC / Azure AD) with separate Clerk and Finance Manager approval roles.
2. **Production Persistence & Private Storage:** Migrate SQLite to managed PostgreSQL and `backend/storage/` to an encrypted private object bucket (e.g., S3, GCS, or Cloudflare R2) with signed short-lived preview URLs.
3. **PO / 3-Way Matching & Near-Duplicate Detection:** Match invoices against purchase orders and goods receipts, and flag same-vendor / same-amount / similar-date invoices even when invoice numbers differ.
4. **Extraction Evaluation Harness:** Benchmark Gemini extraction accuracy across a larger labeled dataset of real-world messy, multi-page, and handwritten invoices.
5. **Automated Browser E2E Tests & Monitoring:** Add Playwright E2E tests in CI, structured logging, error tracking, and API rate limiting.
6. **Hardened Uploads & Config:** Stream chunked file uploads instead of reading entire files into memory before size checks, and add PDF sanitization/page-count limits.

---

## Demo

- **Demo Video (3–5 minutes):** *[Placeholder — add video link once recorded]*
- **Live Deployment:** *Not deployed yet.* The application currently runs locally only; a Render Blueprint (`render.yaml`) and step-by-step instructions are ready in [docs/RENDER_DEPLOYMENT_GUIDE.md](docs/RENDER_DEPLOYMENT_GUIDE.md) *(note: persistent disks on Render require a paid Starter Web Service, ~\$7.25/mo with a 1 GB disk; frontend Static Site is \$0/mo)*.

---

## Documentation Index

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System architecture, data flow, API endpoints, and risk mitigations
- [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) — Questions considered, assumptions made, and unresolved questions
- [docs/AI_DEVELOPMENT_LOG.md](docs/AI_DEVELOPMENT_LOG.md) — AI development process, decisions, bugs fixed, and human review
- [docs/VERIFICATION_LOG.md](docs/VERIFICATION_LOG.md) — Five live Gemini invoice verification scenarios
- [docs/LIVE_TEST_REPORT.md](docs/LIVE_TEST_REPORT.md) — Initial live Gemini integration report & schema bug discovery
- [docs/UI_UX_AUDIT.md](docs/UI_UX_AUDIT.md) — UI/UX & accessibility audit and improvements
- [docs/DEPLOYMENT_READINESS.md](docs/DEPLOYMENT_READINESS.md) — Security audit, manual browser checklist, and deployment plan
- [docs/RENDER_DEPLOYMENT_GUIDE.md](docs/RENDER_DEPLOYMENT_GUIDE.md) — Step-by-step Render Static Site + Web Service + Persistent Disk deployment guide
