# InvoiceGuard Verification Log

**Execution Date:** 2026-12-18  
**Endpoint Tested:** `POST http://127.0.0.1:8010/api/invoices/upload`  
**AI Model:** `gemini-2.5-flash` (live Google Gemini API, no mocks)

---

## Scenario 1: Clean Digital PDF Invoice (`bayside_clean.pdf`)

- **Invoice ID:** `1b70e463-7204-4f5a-92d6-1d6866e9458e`
- **Expected Extracted Values:**
  - Vendor: `Bayside Waste Management Pty Ltd`, Invoice #: `BWM-2026-501`, Date: `2026-12-02`, Due: `2027-01-02`, Subtotal: `780.00`, Tax: `78.00`, Total: `858.00`, 2 line items (`5 x 120.00 = 600.00`, `2 x 90.00 = 180.00`).
- **Actual Extracted Values:**
  - Vendor: `Bayside Waste Management Pty Ltd`, Invoice #: `BWM-2026-501`, Date: `2026-12-02`, Due: `2027-01-02`, Subtotal: `780.0`, Tax: `78.0`, Total: `858.0`.
- **Confidence Indicators:** `0.99` across all header/financial fields.
- **Mathematical Verification:** `calculated_subtotal = 780.0`, `calculated_total = 858.0`, `math_verified = true`.
- **Duplicate Detection:** `duplicate_status = unique`.
- **Human Review Recommendation:** `review_required = false` (`status = verified`, `review_flags = []`).
- **Extraction Errors / Discrepancies:** None.
- **Final Outcome:** **PASSED**

---

## Scenario 2: Scanned Invoice Image (`southern_cross_scan.png`)

- **Invoice ID:** `c5dfe453-859a-4493-a798-399a1e113920`
- **Input Condition:** PNG image rotated `-1.5°` with Gaussian blur (`radius=0.6`) simulating a scanned document.
- **Expected Extracted Values:**
  - Vendor: `SOUTHERN CROSS ELECTRICAL PTY LTD`, Invoice #: `SCE-7710`, Date: `2026-12-06`, Due: `2026-12-27`, Subtotal: `420.00`, Tax: `42.00`, Total: `462.00`, 1 line item (`3 x 140.00 = 420.00`).
- **Actual Extracted Values:**
  - Vendor: `SOUTHERN CROSS ELECTRICAL PTY LTD`, Invoice #: `SCE-7710`, Date: `2026-12-06`, Due: `2026-12-27`, Subtotal: `420.0`, Tax: `42.0`, Total: `462.0`.
- **Confidence Indicators:** `0.99` across all extracted fields.
- **Mathematical Verification:** `calculated_subtotal = 420.0`, `calculated_total = 462.0`, `math_verified = true`.
- **Duplicate Detection:** `duplicate_status = unique`.
- **Human Review Recommendation:** `review_required = false` (`status = verified`, `review_flags = []`).
- **Extraction Errors / Discrepancies:** None.
- **Final Outcome:** **PASSED**

---

## Scenario 3: Duplicate Invoice With Different Filenames

### 3a. First Upload (`civic_fleet_original.pdf`)
- **Invoice ID:** `bdb3ebd9-a0d6-4d90-8750-6a09c487a82e`
- **Actual Extracted Values:** Vendor: `Civic Fleet Maintenance Ltd`, Invoice #: `CFM-3099`, Date: `2026-12-08`, Due: `2027-01-07`, Subtotal: `300.0`, Tax: `30.0`, Total: `330.0`.
- **Verification & Duplicate Result:** `math_verified = true`, `duplicate_status = unique`, `review_required = false` (`status = verified`).

### 3b. Second Upload (`civic_fleet_resubmitted.pdf`)
- **Invoice ID:** `8ab80ade-895a-46aa-b2a8-64bd572aa1ba`
- **Actual Extracted Values:** Identical extracted fields (`Civic Fleet Maintenance Ltd`, `CFM-3099`, `330.0`).
- **Confidence Indicators:** `0.99` across all extracted fields.
- **Mathematical Verification:** `math_verified = true` (`300.0 + 30.0 = 330.0`).
- **Duplicate Detection:** `duplicate_status = exact_file_duplicate`, `duplicate_of_invoice_id = bdb3ebd9-a0d6-4d90-8750-6a09c487a82e`.
- **Human Review Recommendation:** `review_required = true` (`status = needs_review`), `POTENTIAL_DUPLICATE` (critical): `"Identical file SHA-256 hash already exists in the system."`
- **Extraction Errors / Discrepancies:** None (AI extraction succeeded; deterministic duplicate check flagged the resubmission).
- **Final Outcome:** **PASSED**

---

## Scenario 4: Incorrect Grand Total Invoice (`apex_wrong_total.pdf`)

- **Invoice ID:** `95ea2b5e-d6a8-4740-a78f-b3da9c6a74dc`
- **Expected Extracted Values:**
  - Vendor: `Apex Signage & Printing Pty Ltd`, Invoice #: `ASP-8812`, Date: `2026-12-09`, Due: `2027-01-08`, Subtotal: `500.00`, Tax: `50.00`, Document Grand Total: `675.00` (deliberately wrong; true sum is `550.00`).
- **Actual Extracted Values:**
  - Vendor: `Apex Signage & Printing Pty Ltd`, Invoice #: `ASP-8812`, Subtotal: `500.0`, Tax: `50.0`, Total: `675.0`.
- **Confidence Indicators:** `0.98–0.99` on header/subtotal/tax, `0.95` on `total_amount`.
- **Mathematical Verification:** `calculated_subtotal = 500.0`, `calculated_total = 550.0`, **`math_verified = false`**.
- **Duplicate Detection:** `duplicate_status = unique`.
- **Human Review Recommendation:** `review_required = true` (`status = needs_review`), flags:
  - `TOTAL_MATH_MISMATCH` (critical): `"Extracted total (675.00) does not match recalculated total (550.00)."`
  - `UNCERTAIN_FIELD` (warning): `"AI marked 'total_amount' as uncertain or illegible."`
- **AI Extraction vs. Verification Distinction:** AI accurately extracted the erroneous `675.00` printed on the document; deterministic verification caught the `$125.00` arithmetic discrepancy.
- **Final Outcome:** **PASSED**

---

## Scenario 5: Incomplete Invoice (`missing_vendor_and_invnum.pdf`)

- **Invoice ID:** `73289a3f-97df-41bb-825f-3149e88ddee5`
- **Expected Behavior:** Vendor name and invoice number are absent from the document and must not be fabricated.
- **Actual Extracted Values:**
  - `vendor_name: null`, `invoice_number: null`, `due_date: null`, `invoice_date: 2026-12-10`, `subtotal: 300.0`, `tax_amount: 30.0`, `total_amount: 330.0`.
- **Confidence Indicators:** `vendor_name: 0.0`, present fields `1.0`.
- **Mathematical Verification:** `calculated_subtotal = 300.0`, `calculated_total = 330.0`, `math_verified = true`.
- **Duplicate Detection:** `duplicate_status = unique` (with critical flag noting duplicate detection cannot be completed reliably without `invoice_number`).
- **Human Review Recommendation:** `review_required = true` (`status = needs_review`), flags:
  - `MISSING_VENDOR_NAME` (critical)
  - `MISSING_INVOICE_NUMBER` (critical)
  - `LOW_CONFIDENCE_FIELD` (warning, `vendor_name` at `0%`)
  - `UNCERTAIN_FIELD` (warning on `vendor_name`, `vendor_address`, `invoice_number`, `due_date`)
- **AI Extraction vs. Verification Distinction:** AI respected the no-fabrication rule and returned `null` for missing fields; deterministic verification enforced human review.
- **Final Outcome:** **PASSED**
