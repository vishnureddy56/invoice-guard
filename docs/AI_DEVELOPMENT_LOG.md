# AI Development Log

This log honestly records how AI tools were used to build and test **InvoiceGuard**, including key prompts/goals, architectural decisions, bugs encountered, fixes implemented, and human review of AI-generated output.

> **Note on Transcript Links:** No public external transcript URLs are linked because no public share links exist for the interactive sessions. All technical decisions and test outcomes are recorded directly in this repository's `docs/` folder.

---

## Roles of AI in This Project

1. **Google Antigravity (AI coding agent):** Scaffolded the FastAPI + SQLite + React/TypeScript/Tailwind foundation, implemented endpoints and `pytest` tests, ran live API verification, diagnosed bugs, polished accessibility, and drafted/updated documentation.
2. **ChatGPT:** Used outside the IDE to review the project progress summary and support planning/interview-readiness reflection.
3. **Google Gemini API (`gemini-2.5-flash` at runtime):** Embedded *only* in `backend/app/services/extraction.py` to extract structured JSON fields and confidence metadata from uploaded invoice PDFs/images. All arithmetic verification, duplicate checks, storage validation, and review decisions are strictly **deterministic code and human actions**.

---

## Chronological Development Log

### Stage 1 — Project Foundation
- **Goal / Prompt Focus:** Inspect empty workspace, propose clean modular architecture separating AI extraction from deterministic verification, scaffold FastAPI + SQLite + `google-genai` backend and React + Vite + Tailwind enterprise frontend, and create initial documentation.
- **Key Decisions:**
  - Selected official `google-genai` SDK (`from google import genai`) over legacy `google-generativeai`.
  - Validated uploads using magic bytes (`%PDF-`, JPEG, PNG), extension allowlist, and size limit; stored files privately under UUID names in `backend/storage/`.
  - Separated `extraction.py`, `verification.py`, and `duplicate.py` into small single-purpose modules.
  - Configured Vite `/api` proxy to `http://127.0.0.1:8000` for simple local development.
- **Bug Encountered & Fix:**
  - `npm run build` failed with `TS2339: Property 'env' does not exist on type 'ImportMeta'`. Added `frontend/src/vite-env.d.ts` (`/// <reference types="vite/client" />`), after which `tsc -b && vite build` passed.

### Stage 2 — Simplicity-First Interactive Review, Audit Trail & Tests
- **Goal / Prompt Focus:** Operate in planning mode first, keep technologies simple and beginner-friendly (avoid unnecessary libraries/abstractions), then implement Stage 2A (`GET /audit`, `POST /re-extract`, `pytest`), Stage 2B (editable UI, confidence badges, line items, audit trail), and Stage 2C (search & status filters).
- **Key Decisions:**
  - Used plain React `useState` + `fetch` rather than adding state/form/table libraries.
  - Extracted `_replace_line_items()` helper in `backend/app/routers/invoices.py` so upload, edit, and re-extract share one persistence path.
  - Added isolated `pytest` suite (`backend/tests/test_api.py`, `test_duplicate.py`, `test_verification.py`).

### Stage 3 — Pre-Deployment QA Audit & Bug Fixes
- **Goal / Prompt Focus:** Audit backend, frontend, edge cases, and security without rebuilding.
- **Bugs Discovered & Fixed:**
  1. **`PATCH` ignored explicit `null` values:** Used `payload.model_fields_set` via `pick(name)` so clearing a field in the UI actually clears it in SQLite.
  2. **Stale `review_required` & AI confidence scores:** Cleared AI confidence entries for fields edited by the AP officer, and set `review_required = False` when an officer explicitly marks an invoice `verified` or `rejected`.
  3. **Unverifiable totals marked `math_verified = True`:** When neither subtotal nor line items existed, `verification.py` now sets `math_verified = False` and raises `MISSING_SUBTOTAL_OR_LINE_ITEMS`.
  4. **Test expectation refinement:** In `test_qa_edge_cases.py`, caught that keeping a duplicate invoice in the temp DB rightly kept `inv1` flagged until the officer explicitly marked it `verified`.

### Stage 4 — Live Gemini API Integration & Comprehensive Workflow Testing
- **Goal / Prompt Focus:** Test real `gemini-2.5-flash` extraction against 5 invoice documents with no mocks.
- **Bugs & Security Issues Discovered & Fixed:**
  1. **Gemini `additionalProperties` rejection (critical live bug):** Initial live uploads failed with `additionalProperties is not supported in the Gemini API.` because `ExtractedInvoiceData.field_confidences` used `Dict[str, float]`. Fixed by introducing internal `_GeminiInvoiceSchema` using `List[_GeminiFieldConfidence]` (`field_name`, `confidence`) inside `extraction.py` and mapping back to `Dict[str, float]` so all downstream code remained unchanged.
  2. **API key accidentally placed in `backend/.env.example`:** Detected safely without printing the value, copied into gitignored `backend/.env`, and restored the placeholder `GEMINI_API_KEY=your_gemini_api_key_here` in `backend/.env.example`.
  3. **Local port conflicts:** Ports `8000` and `5173` had unrelated local processes listening, so live testing ran on `127.0.0.1:8010` and `127.0.0.1:5174`.
- **Verification Results:** All 5 live scenarios passed (clean PDF, scanned rotated/blurred PNG, exact duplicate with renamed file, wrong grand total `675.00` vs `550.00`, and incomplete invoice missing vendor/invoice #).

### Stage 5 — UI/UX Polish & SmartDocs Submission Prep
- **UI/UX Improvements:**
  - Added keyboard accessibility (`role="button"`, `tabIndex`, `Enter`/`Space`, `focus-visible`) to `UploadDropzone.tsx` and `InvoiceQueueTable.tsx`.
  - Added filter-aware empty state with **Clear Filters** button in `QueuePage.tsx` / `InvoiceQueueTable.tsx`.
  - Added **Duplicate Alert** banner with **View Original** button in `InvoiceEditorPanel.tsx` and confirmation banners in `UploadPage.tsx`.
  - Added `tabular-nums` alignment on currency columns and recalculated totals.
- **Final Submission Fixes:**
  - Added missing **Vendor Address** input + confidence indicator in `InvoiceEditorPanel.tsx` (previously stored in DB/API but hidden in UI).
  - Added per-row `qty × unit_price` discrepancy hint (`Calc: X.XX`) and confidence indicator in `LineItemsTable.tsx`.
  - Replaced deprecated `HTTP_413_REQUEST_ENTITY_TOO_LARGE` with `HTTP_413_CONTENT_TOO_LARGE` in `backend/app/services/storage.py`.
  - Rewrote `README.md` to match the SmartDocs assignment template and replaced all local `file:///` links across `docs/` with portable GitHub-relative paths.

---

## Human Review of AI-Generated Code
- Verified git history and staged files before pushing (`git grep` secret scan, checking `backend/.env.example`, confirming `.env`, `.db`, and `backend/storage/*` are excluded).
- Chose to keep architecture intentionally simple (`sqlite3`, plain `useState` + `fetch`, minimal dependencies) so every module can be explained and defended in an interview.
- Enforced honest reporting: documented that automated Chrome DevTools browser E2E testing could not run because `DevToolsActivePort` was unavailable, rather than claiming it passed.
