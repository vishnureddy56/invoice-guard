# InvoiceGuard Architecture

## 1. Core Architectural Principle: Separation of Concerns

InvoiceGuard enforces a strict boundary between **probabilistic AI extraction**, **deterministic financial verification**, and **human approval**:

1. **Ingestion & Private Storage (`backend/app/services/storage.py`)**
   - Validates file extension (`.pdf`, `.jpg`, `.jpeg`, `.png`), magic-byte signature (`%PDF-`, JPEG, PNG), non-empty content, and maximum file size (`MAX_UPLOAD_SIZE_MB`).
   - Returns `413 Content Too Large` (`HTTP_413_CONTENT_TOO_LARGE`) for oversized uploads and `400 Bad Request` for invalid/empty/spoofed files.
   - Computes SHA-256 hash and stores the document under a UUID filename in `backend/storage/` (outside any public static mount).
   - Resolves paths safely in `get_private_document_path()` to prevent path traversal (`../`).
   - Serves previews inline only through `GET /api/invoices/{id}/document`.

2. **AI Extraction (`backend/app/services/extraction.py`)**
   - Uses the official Google Gen AI SDK (`google-genai`) with `GEMINI_API_KEY` loaded exclusively from `backend/.env`.
   - Model selection is configurable via `GEMINI_MODEL` (default: `gemini-2.5-flash`).
   - Uses an internal `_GeminiInvoiceSchema` with `field_confidences: List[_GeminiFieldConfidence]` (`field_name`, `confidence`) instead of `Dict[str, float]`, because the Gemini API rejects JSON Schema `additionalProperties`. Results are mapped cleanly back to `ExtractedInvoiceData.field_confidences` (`Dict[str, float]`).
   - Runs at `temperature=0.0` with a system prompt forbidding fabrication of missing values and requesting explicit `uncertain_fields`.
   - Raises `ExtractionServiceError` cleanly when the API key is missing, Gemini returns empty/malformed JSON, or the API fails — uploads still persist privately with `status = extraction_failed`.

3. **Duplicate Detection (`backend/app/services/duplicate.py`)**
   - Checks exact file hash (`file_sha256`) for identical re-uploads (catches renamed duplicates).
   - Normalizes vendor names (lowercasing, punctuation removal, iteratively stripping legal suffixes such as `pty ltd`, `proprietary limited`, `limited`, `ltd`, `inc`, `llc`, `corp`, `co`, `plc`) and invoice numbers (uppercasing, stripping non-alphanumeric separators) to catch formatted duplicates (`potential_duplicate`).

4. **Deterministic Verification (`backend/app/services/verification.py`)**
   - Independently recalculates line items (`quantity * unit_price`), line-item sum (`calculated_subtotal`), and `subtotal + tax_amount` (`calculated_total`).
   - Compares recalculated figures against extracted values within `MATH_TOLERANCE` (default `0.02`).
   - Sets `math_verified = False` and raises `MISSING_SUBTOTAL_OR_LINE_ITEMS` when neither subtotal nor line items exist to independently verify `total_amount`.
   - Emits structured `ReviewFlag` entries (`MISSING_VENDOR_NAME`, `MISSING_INVOICE_NUMBER`, `MISSING_TOTAL_AMOUNT`, `MISSING_SUBTOTAL_OR_LINE_ITEMS`, `LINE_ITEM_MATH_MISMATCH`, `SUBTOTAL_MISMATCH`, `TOTAL_MATH_MISMATCH`, `LOW_CONFIDENCE_FIELD`, `UNCERTAIN_FIELD`, `POTENTIAL_DUPLICATE`).
   - Sets `review_required = True` whenever `math_verified` is `False` or any flag is raised.

5. **Persistence & Audit Trail (`backend/app/database.py`)**
   - SQLite tables initialized automatically at startup via FastAPI `lifespan`:
     - `invoices` (metadata, normalized keys, extracted & recalculated totals, flags JSON, confidence JSON, duplicate linkage, extraction error, timestamps)
     - `invoice_line_items` (ordered line items linked via FK with `ON DELETE CASCADE`)
     - `audit_events` (`invoice_uploaded`, `invoice_updated`, `invoice_re_extracted` entries)

6. **Frontend (`frontend/src/`)**
   - React 19 + TypeScript + Vite 6 + Tailwind CSS v4 + Lucide Icons using plain `useState` + `fetch`.
   - Views: **Review Queue**, **Upload & Verify** (split-pane preview + editable header/address/dates/amounts/line items + confidence badges + duplicate **View Original** jump + audit trail), and **Invoice History**.

## 2. API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service status, `gemini_configured` boolean (never the key), and `gemini_model` |
| `GET` | `/api/invoices` | List all invoices ordered by newest first |
| `POST` | `/api/invoices/upload` | Validate, store privately, extract via Gemini, duplicate-check, verify, log audit event |
| `GET` | `/api/invoices/{id}` | Full invoice detail including line items, verification math, and confidence scores |
| `PATCH` | `/api/invoices/{id}` | Update editable fields (respects explicit `null` via `model_fields_set`), clear stale AI confidence on edited fields, re-verify, and log audit event |
| `POST` | `/api/invoices/{id}/re-extract` | Re-run Gemini extraction and deterministic verification on the privately stored file |
| `GET` | `/api/invoices/{id}/audit` | Chronological audit events for the invoice |
| `GET` | `/api/invoices/{id}/document` | Inline preview stream of the privately stored document |

## 3. Data Flow

```text
User Upload (PDF/JPG/PNG)
   │
   ▼
[POST /api/invoices/upload]
   ├─► storage.py ──────► Magic-byte & size validation ─► backend/storage/<uuid>.<ext>
   │
   ├─► extraction.py ───► Gemini API (_GeminiInvoiceSchema) ─► ExtractedInvoiceData
   │                      (graceful fallback to extraction_failed on error)
   ├─► duplicate.py ────► Exact SHA-256 + Normalized Vendor/Invoice #
   │
   └─► verification.py ─► Independent Math Recalculation + ReviewFlags
                              │
                              ▼
                       SQLite Persistence + audit_events
                              │
                              ▼
               React Review Queue & Split-Pane Editor
                              │
                              ▼
             [PATCH /api/invoices/{id}] (human edits / verify / reject)
                              └─► Re-run duplicate + verification checks + audit_events
```

## 4. Key Technical Risks & Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| AI hallucinating missing totals or vendor IDs | Incorrect AP posting | System prompt forbids fabrication; verifier flags missing required fields; AP officer must review. |
| AI arithmetic errors on scanned/complex invoices | Over/underpayment | Never trust extracted totals; `verification.py` independently recalculates all line items, subtotals, and totals. |
| Vendor name formatting variations (`Pty Ltd` vs `Limited`) | Missed duplicate invoices | `duplicate.py` normalizes punctuation, whitespace, and legal suffixes, plus checks exact SHA-256 file hashes. |
| Malicious or malformed file uploads | Parser crash or security risk | Magic-byte inspection, strict size cap (`413`), UUID filenames, and path-traversal guard (`400`). |
| Gemini API outage, malformed JSON, or missing key | Upload flow blocked | Exceptions caught cleanly; file preserved privately with `extraction_failed` status and error surfaced in UI. |
| Unauthenticated prototype endpoints | Unauthorized access | Documented prototype limitation; synthetic data only until OIDC/Azure AD authentication is added. |

## 5. Implementation Status

- **Stage 1 (Complete):** Project foundation, FastAPI + SQLite schema, private upload validation, `google-genai` extraction wrapper, deterministic verification & duplicate services, React + Vite + Tailwind enterprise shell, core docs.
- **Stage 2 (Complete):** `GET /audit`, `POST /re-extract`, editable invoice & line-item editor (including vendor address and row math hints), confidence badges, queue search & status filters, `pytest` suite (12 tests).
- **Stage 3 (Complete):** Live Gemini API testing (`_GeminiInvoiceSchema` fix + 5 live scenarios), QA edge-case fixes (`model_fields_set` `null` handling, `review_required` clearing, `MISSING_SUBTOTAL_OR_LINE_ITEMS`), UI/UX & accessibility polish, SmartDocs submission documentation.
