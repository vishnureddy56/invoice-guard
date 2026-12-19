# InvoiceGuard UI/UX Audit Report

**Date:** 2026-12-18  
**Local Application URL:** `http://127.0.0.1:5174` (proxied/connected to FastAPI backend at `http://127.0.0.1:8010`)

---

## 1. Issues Discovered

1. **Keyboard Accessibility Gap on Upload Dropzone (`UploadDropzone.tsx`):**
   - The dropzone container had `onClick` without `role="button"`, `tabIndex`, or `onKeyDown` (`Enter`/`Space`), preventing keyboard-only activation.
2. **Keyboard Accessibility & Focus Styling Gap on Queue Table (`InvoiceQueueTable.tsx`):**
   - Table rows (`<tr>`) had `onClick` without `tabIndex={0}`, `onKeyDown`, or `focus-visible` styling, and monetary totals lacked `tabular-nums` alignment.
3. **Misleading Empty State When Filtering (`InvoiceQueueTable.tsx` / `QueuePage.tsx`):**
   - When search or status filters matched zero invoices, the table displayed `"No invoices processed yet"` with `"Upload First Invoice"` even when invoices existed in the system.
4. **Missing Direct Duplicate Navigation (`InvoiceEditorPanel.tsx`):**
   - Duplicate invoices showed a `Potential Duplicate` / `Exact File Duplicate` badge and flag, but provided no quick action to jump directly to the matched original invoice (`duplicate_of_invoice_id`).
5. **Missing Action Confirmation Feedback (`UploadPage.tsx`):**
   - Saving edits, marking verified, rejecting, or re-extracting updated the UI silently without a clear confirmation banner.
6. **Hidden Vendor Address Field (`InvoiceEditorPanel.tsx`):**
   - `vendor_address` was extracted by Gemini, stored in SQLite, and supported in `PATCH`, but was missing from the editor UI.
7. **No Per-Row Math Check Hint (`LineItemsTable.tsx`):**
   - Clerks could not immediately see which line item had a `qty × unit_price != line_total` mismatch or its row confidence score without cross-referencing the flags list.

---

## 2. Components Improved

- **[UploadDropzone.tsx](../frontend/src/components/invoices/UploadDropzone.tsx):** Added `role="button"`, `tabIndex`, `aria-label`, `Enter`/`Space` keyboard activation, and `focus-visible:ring-2` styling.
- **[InvoiceQueueTable.tsx](../frontend/src/components/invoices/InvoiceQueueTable.tsx) & [QueuePage.tsx](../frontend/src/pages/QueuePage.tsx):**
  - Added keyboard row navigation (`tabIndex={0}`, `Enter`/`Space`, `focus-visible:bg-indigo-50/60`) and `tabular-nums` on monetary totals.
  - Added a dedicated `"No invoices match your current filters"` empty state with a `"Clear Filters"` action when filters/search are active.
- **[InvoiceEditorPanel.tsx](../frontend/src/components/invoices/InvoiceEditorPanel.tsx):**
  - Added **Vendor Address** input + `ConfidenceIndicator` and wired it into `PATCH` saves.
  - Added a rose **Duplicate Alert** callout displaying the matched invoice ID prefix and a **View Original** button (`onInspectDuplicate`) when `duplicate_of_invoice_id` is present.
  - Added `tabular-nums` to recalculated subtotal and total values.
- **[LineItemsTable.tsx](../frontend/src/components/invoices/LineItemsTable.tsx):**
  - Added inline `aria-label` attributes, `tabular-nums` alignment, row-level `ConfidenceIndicator` (when `< 100%`), and amber mismatch highlight with `Calc: X.XX` hint when `qty × unit_price` differs from `line_total`.
- **[UploadPage.tsx](../frontend/src/pages/UploadPage.tsx) & [App.tsx](../frontend/src/App.tsx):**
  - Added a clear emerald confirmation banner (`statusMessage`) after Upload, Save & Re-Verify, Mark Verified, Reject, and Re-Extract actions, and wired `onInspectDuplicate` to open the original invoice.

---

## 3. Functionality Verified

- **Frontend Production Build (`npm run build` — `tsc -b && vite build`):** **Passed with 0 errors** in `1.81s`.
- **Backend Test Suite (`pytest -v`):** **12 passed in 1.85s** (`0` failures).
- **Live Server Availability:** Vite dev server (`http://127.0.0.1:5174/`) and FastAPI backend (`http://127.0.0.1:8010/api/health`) are both running (`200 OK`).

---

## 4. Remaining Limitations

- **Live Browser Interactions & Screenshots Not Executed:** Automated Chrome DevTools browser testing and screenshot capture could not be executed in this environment because Chrome remote debugging was not enabled (`DevToolsActivePort` not found at `C:\Users\vishn\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`).
- **Manual Browser Walkthrough Recommended:** Open `http://127.0.0.1:5174` in your local browser to visually inspect the dashboard, drag-and-drop upload, PDF/PNG preview, inline editing, duplicate "View Original" jump, and audit trail.
