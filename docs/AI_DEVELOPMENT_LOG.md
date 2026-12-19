# AI Development Log

This log records major architectural decisions, key prompts/design choices, and issues encountered during development.

## Stage 1 — Project Foundation

### Decisions Made
- **Official Google Gen AI SDK:** Selected `google-genai` (`from google import genai`) over legacy `google-generativeai` so structured JSON schema responses (`response_schema=ExtractedInvoiceData`) and multimodal PDF/image parts work cleanly with current Gemini models (`gemini-2.5-flash` default, configurable via `GEMINI_MODEL`).
- **Deterministic Verification Separation:** Placed all arithmetic checks (`services/verification.py`) and duplicate normalization (`services/duplicate.py`) in pure Python modules completely independent of `services/extraction.py`. Even if Gemini returns a total, the backend recalculates `quantity * unit_price`, line sum, and `subtotal + tax_amount`.
- **Private Storage + Magic-Byte Validation:** Uploaded files are validated by magic bytes (`%PDF-`, JPEG, PNG) and stored under UUID names in `backend/storage/`, served only via `/api/invoices/{id}/document` rather than a public static directory.
- **Tailwind CSS v4 + Vite Proxy:** Used `@tailwindcss/vite` for minimal configuration and configured Vite `/api` proxy to `http://127.0.0.1:8000` to avoid CORS friction in local development.

### Issues & Resolutions
- **`ImportMeta.env` TypeScript Error (`TS2339`):** Running `npm run build` initially failed because `vite/client` type declarations were not referenced. Resolved by adding `frontend/src/vite-env.d.ts` with `/// <reference types="vite/client" />`, after which `tsc -b && vite build` passed cleanly.

## Stage 2 — Interactive Review, Audit Trail, Search & Tests

### Decisions Made
- **Technology Simplicity:** Kept the frontend on plain React `useState` + `fetch` without adding external form, state-management, or table libraries so every component is straightforward to read and explain.
- **Re-Extract & Audit Endpoints:** Added `POST /api/invoices/{id}/re-extract` (to re-run Gemini extraction on privately stored documents without re-uploading) and `GET /api/invoices/{id}/audit` (to surface chronological audit events).
- **Shared Line-Item Helper:** Extracted `_replace_line_items()` in `backend/app/routers/invoices.py` so upload, manual edits (`PATCH`), and re-extraction share one deterministic persistence path.
- **Isolated Pytest Suite:** Added `backend/tests/` (`test_verification.py`, `test_duplicate.py`, `test_api.py`) using temporary SQLite databases and `FastAPI` `TestClient`.
