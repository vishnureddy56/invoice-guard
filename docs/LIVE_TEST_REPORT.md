# InvoiceGuard Live Integration Test Report

**Date:** 2026-12-18  
**Environment:** Windows 11, Python 3.12.10, Node v26.15.0  
**Backend:** FastAPI + Uvicorn (`http://127.0.0.1:8010`, used because port `8000` was occupied by an unrelated local process)  
**Frontend:** React + Vite (`http://127.0.0.1:5174`, used because port `5173` was occupied by an unrelated local process)  
**AI Model:** `gemini-2.5-flash` via official `google-genai` SDK

---

## 1. Environment Configuration Results

| Check | Result | Notes |
| --- | --- | --- |
| `backend/.env` | Present (`True`) | Key was initially placed in `backend/.env.example`; copied to gitignored `backend/.env` and placeholder restored in `.env.example`. |
| `GEMINI_API_KEY` | Configured (`True`) | Verified via `get_settings()` without printing or exposing secret value. |
| Model Availability | Available (`True`) | `genai.Client.models.get(model="gemini-2.5-flash")` returned `models/gemini-2.5-flash`. |
| Backend Health (`GET /api/health`) | `200 OK` | `{"status":"ok","app_name":"InvoiceGuard API","version":"0.1.0","gemini_configured":true,"gemini_model":"gemini-2.5-flash"}` |
| Frontend Dev Server (`GET /`) | `200 OK` | Vite served the React application cleanly on `http://127.0.0.1:5174/`. |

---

## 2. Live Gemini API Bug Discovered & Fixed

### Bug: `additionalProperties is not supported in the Gemini API`
- **Problem:** On initial live upload, all 5 invoices failed extraction with `Gemini extraction failed: additionalProperties is not supported in the Gemini API.` (and were safely preserved in `backend/storage/` with `status: extraction_failed`).
- **Root Cause:** `ExtractedInvoiceData` used `field_confidences: Dict[str, float]`, which causes Pydantic JSON Schema generation to emit `additionalProperties`, which Gemini's `response_schema` rejects.
- **Fix Implemented:** In [extraction.py](file:///c:/Users/vishn/OneDrive/SMARTDOCS/backend/app/services/extraction.py), added an internal `_GeminiInvoiceSchema` using `field_confidences: List[_GeminiFieldConfidence]` (`field_name`, `confidence`) for the Gemini API call, then mapped it back to `ExtractedInvoiceData.field_confidences` (`Dict[str, float]`) so all downstream verification, database storage, and frontend contracts remained unchanged.
- **Post-Fix Verification:** Re-ran all 5 invoices via `POST /api/invoices/{id}/re-extract` against the live Gemini API, then ran `pytest -v` (**12 passed in 2.34s**) and `npm run build` (**0 errors in 2.32s**).

---

## 3. Five Live Gemini Invoice Test Cases

| # | Test Case | Expected Values | AI-Extracted Values | Missing / Uncertain Fields | Confidence Scores | Deterministic Verification | Human Review Required |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **Clean Digital PDF** (`01_clean_digital.pdf`) | Vendor: `Metro Civil Engineering Pty Ltd`, Inv#: `MCE-2026-101`, Subtotal: `2500.00`, Tax: `250.00`, Total: `2750.00`, 1 line item | All fields & 1 line item (`qty=10, unit=250.0, total=2500.0`) matched exactly | None | `0.99` across all extracted fields & line item | `math_verified=true`, `calculated_subtotal=2500.0`, `calculated_total=2750.0`, `flags=[]` | `false` (`status: verified`) |
| 2 | **Scanned Image PNG** (`02_scanned_image.png`, rotated `-1.8°`, blurred) | Vendor: `GREENSCAPE PARKS & GARDENS PTY LTD`, Inv#: `GSP-8842`, Subtotal: `1000.00`, Tax: `100.00`, Total: `1100.00`, 2 line items | All fields & both line items (`4x150=600`, `2x200=400`) matched exactly | None | `1.0` on header fields, `0.99` on line items | `math_verified=true`, `calculated_subtotal=1000.0`, `calculated_total=1100.0`, `flags=[]` | `false` (`status: verified`) |
| 3 | **Multi Line Items PDF** (`03_multi_line_items.pdf`) | Vendor: `Urban IT Solutions Inc`, Inv#: `UIT-4409`, 4 line items, Subtotal: `1160.00`, Tax: `116.00`, Total: `1276.00` | All 4 line items (`200 + 360 + 150 + 450 = 1160`) & totals matched exactly | None | `0.99` across all fields & line items | `math_verified=true`, `calculated_subtotal=1160.0`, `calculated_total=1276.0`, `flags=[]` | `false` (`status: verified`) |
| 4 | **Missing Info PDF** (`04_missing_info.pdf`, no invoice # or due date) | Vendor: `City Courier Services`, Inv#: missing, Due: missing, Subtotal: `85.00`, Tax: `8.50`, Total: `93.50` | `invoice_number: null`, `due_date: null`, `vendor_abn_or_tax_id: null` (no fabrication!) | `invoice_number`, `due_date`, `vendor_abn_or_tax_id`, `vendor_address` marked uncertain | `0.95–0.98` on present fields | `math_verified=true`, `flags`: `MISSING_INVOICE_NUMBER` (critical) + 4 `UNCERTAIN_FIELD` (warning) | `true` (`status: needs_review`) |
| 5 | **Poorly Formatted + Math Error PNG** (`05_poorly_formatted.png`, rotated `+2.6°`, blurred, `500 + 50 != 620`) | Vendor: `quickfix plumbing co`, Inv#: `QF/77`, Subtotal: `500.00`, Tax: `50.00`, Total: `620.00` (erroneous) | Extracted `subtotal=500.0`, `tax=50.0`, `total=620.0`, 1 line item (`2x250=500`) | `total_amount` marked uncertain | `0.90` on `total_amount`, `0.95` on other fields | `math_verified=false`, `calculated_total=550.0`, `flags`: `TOTAL_MATH_MISMATCH` (critical) + `UNCERTAIN_FIELD` | `true` (`status: needs_review`) |

---

## 4. Browser UI Testing Status

- **Automated Chrome DevTools Browser Test:** **Not executed** — the browser subagent could not connect to Chrome (`Could not find DevToolsActivePort for chrome at C:\Users\vishn\AppData\Local\Google\Chrome\User Data\DevToolsActivePort (ENOENT)` because Chrome remote debugging is not enabled in this environment).
- **Verified Manually via HTTP:** Backend `/api/health` (`200 OK`), Vite frontend (`200 OK`), and all 5 live upload + re-extraction API responses.
- **Recommended Manual Browser Checklist (once you open `http://127.0.0.1:5174`):**
  1. Confirm `API Connected` and `Model: gemini-2.5-flash` badges in the top bar.
  2. In **Review Queue**, confirm `City Courier Services` and `quickfix plumbing co` appear; test search and filter pills.
  3. Click `quickfix plumbing co` to verify PNG preview, `TOTAL_MATH_MISMATCH` flag, confidence badges, and Audit Trail.
  4. Change `Total Amount` from `620` to `550`, click **Save & Re-Verify**, and confirm `status` updates to `verified` and `invoice_updated` appears in Audit Trail.
  5. Switch to **Invoice History** and confirm all 5 invoices appear.

---

## 5. Remaining Limitations
- Live browser visual verification (PDF iframe rendering, drag-and-drop, and inline UI editing) was not executed automatically due to Chrome remote debugging being unavailable.
- Ports `8000` and `5173` were occupied on this machine, so live servers were verified on `8010` and `5174`.
- The 5 test invoices were generated in-session using Pillow/PDF text; real-world council vendor PDFs (multi-page tables, handwritten notes, stamps) should be tested during UAT.
