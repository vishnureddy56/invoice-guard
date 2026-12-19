# InvoiceGuard Architecture

## 1. Core Architectural Principle: Separation of Concerns

InvoiceGuard enforces a strict boundary between **probabilistic AI extraction** and **deterministic financial verification**:

1. **Ingestion & Private Storage (`services/storage.py`)**
   - Validates file extension (`.pdf`, `.jpg`, `.jpeg`, `.png`), magic-byte signature, and maximum file size (`MAX_UPLOAD_SIZE_MB`).
   - Computes SHA-256 hash and stores the document under a UUID filename in `backend/storage/` (outside any public static mount).
   - Serves previews only through `GET /api/invoices/{id}/document`.

2. **AI Extraction (`services/extraction.py`)**
   - Uses the official Google Gen AI SDK (`google-genai`) with `GEMINI_API_KEY` loaded exclusively from backend environment variables.
   - Model selection is configurable via `GEMINI_MODEL` (default: `gemini-2.5-flash`).
   - Requests structured JSON matching `ExtractedInvoiceData` with `temperature=0.0` and explicit instructions never to fabricate missing fields.
   - Captures per-field confidence scores and `uncertain_fields`.

3. **Duplicate Detection (`services/duplicate.py`)**
   - Checks exact file hash (`file_sha256`) for identical re-uploads.
   - Normalizes vendor names (lowercasing, punctuation removal, stripping legal suffixes such as `Pty Ltd`, `Ltd`, `Inc`, `LLC`) and invoice numbers (uppercasing, stripping non-alphanumeric separators) to catch formatted duplicates.

4. **Deterministic Verification (`services/verification.py`)**
   - Independently recalculates each line item (`quantity * unit_price`), line-item subtotal, and `subtotal + tax_amount`.
   - Compares recalculated figures against extracted totals within `MATH_TOLERANCE` (default `0.02`).
   - Evaluates required fields, confidence thresholds (`CONFIDENCE_REVIEW_THRESHOLD`), uncertain fields, and duplicate status to produce structured `ReviewFlag` entries.
   - Sets `review_required = True` whenever any discrepancy, low-confidence field, missing field, or duplicate is detected.

5. **Persistence & Audit Trail (`database.py`)**
   - SQLite tables: `invoices`, `invoice_line_items`, and `audit_events`.
   - Every upload and AP officer edit records an audit event.

## 2. Data Flow

```text
User Upload (PDF/JPG/PNG)
   │
   ▼
[FastAPI /api/invoices/upload]
   ├─► Magic-byte & size validation ─► Private Storage (backend/storage/<uuid>.ext)
   │
   ├─► Gemini API (google-genai) ────► ExtractedInvoiceData (fields + confidences)
   │                                   (graceful fallback to extraction_failed on error)
   ├─► Duplicate Service ────────────► Exact SHA-256 + Normalized Vendor/Invoice #
   │
   └─► Verification Service ─────────► Independent Math Recalculation + Review Flags
                                           │
                                           ▼
                                    SQLite Persistence
                                           │
                                           ▼
                            React AP Review Queue & Preview UI
```

## 3. Key Technical Risks & Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| AI hallucinating missing totals or vendor IDs | Incorrect AP posting | System prompt forbids fabrication; deterministic verifier flags missing required fields; AP officer must review. |
| AI arithmetic errors on multi-page/scanned invoices | Over/underpayment | Never trust extracted totals; `verification.py` recalculates all line items, subtotals, and totals independently. |
| Vendor name formatting variations (`ABC Pty Ltd` vs `A.B.C. Limited`) | Missed duplicate invoices | `duplicate.py` normalizes punctuation, whitespace, and legal suffixes, plus checks exact SHA-256 file hashes. |
| Malicious or malformed file uploads | Parser crash or security risk | Magic-byte inspection (`%PDF-`, JPEG, PNG headers), strict size limits, and private non-public storage. |
| Gemini API outage or missing API key | Upload flow blocked | Exceptions are caught cleanly; document is still stored privately with `extraction_failed` status and error surfaced in UI. |
| Sensitive council vendor documents exposed | Data leak | No public static file serving; documents stored privately and gitignored. |

## 4. Phased Implementation Plan

- **Stage 1 (Current — Foundation):** Project structure, FastAPI + SQLite schema, private upload validation, `google-genai` extraction wrapper, deterministic math & duplicate services, React + Vite + Tailwind enterprise shell, and core documentation.
- **Stage 2 (Interactive Review & Editing):** Full editable invoice form in React (`PATCH /api/invoices/{id}`), line-item editor, confidence badges per field, and live re-verification.
- **Stage 3 (Audit & Search Polish):** Queue filtering (Needs Review, Duplicates, Verified), search by vendor/invoice number, audit trail viewer, and automated backend unit/integration tests.
