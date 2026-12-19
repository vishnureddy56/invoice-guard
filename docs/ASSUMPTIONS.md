# Project Assumptions, Questions & Policy Boundaries

This document separates **(1) questions answered by the design**, **(2) working assumptions made for the prototype**, and **(3) unresolved questions** that should be clarified with a real city council accounts payable (AP) team before production use.

---

## 1. Questions Considered & Answered by Design

| Question | Answer / Design Decision |
| --- | --- |
| What invoice formats are supported? | Digital PDFs, scanned PDFs, JPG, and PNG images (validated server-side by extension, magic bytes, and size limit). |
| How should duplicate invoices be detected? | Two layers: (1) exact SHA-256 file hash match (catches identical files even with different filenames), and (2) normalized `vendor_name` (lowercased, punctuation removed, legal suffixes stripped) + normalized `invoice_number` (uppercased, non-alphanumerics stripped). |
| What happens when required fields are missing or illegible? | Gemini is explicitly instructed never to fabricate missing values and to return `null`. Deterministic verification raises `MISSING_VENDOR_NAME`, `MISSING_INVOICE_NUMBER`, `MISSING_TOTAL_AMOUNT`, or `MISSING_SUBTOTAL_OR_LINE_ITEMS` and routes the invoice to `needs_review`. |
| What confidence level triggers human review? | Any field with AI-reported confidence below `CONFIDENCE_REVIEW_THRESHOLD` (default `0.80`) triggers `LOW_CONFIDENCE_FIELD` and sets `review_required = true`. |
| What happens when the Gemini API fails or the key is missing? | The document is still saved privately in `backend/storage/` with `status = extraction_failed` and a visible notice so no invoice is lost; clerks can manually enter data or retry via **Re-Extract with AI**. |
| Can the app automatically authorize or execute payments? | **No.** InvoiceGuard is strictly a verification and decision-support tool. Final approval/rejection is always a human action. |
| Are AI-extracted totals trusted? | **No.** `backend/app/services/verification.py` always recalculates line items, subtotal, and `subtotal + tax_amount` independently. |

---

## 2. Assumptions Made (and Why They Are Reasonable)

1. **Local Prototype Persistence (`SQLite` + `backend/storage/`):** Keeps local setup zero-dependency and easy to inspect/defend in an interview while still enforcing private storage outside public static directories. Production would use managed PostgreSQL and encrypted private object storage (S3/GCS/R2).
2. **No Authentication in Prototype Scope:** Adding full SSO/RBAC before proving the extraction and verification workflow would add complexity unrelated to the core problem. Only **synthetic demonstration invoices** should be uploaded until authentication is added.
3. **Default Currency & Tolerance (`INR`, `0.02`):** Default currency is Indian Rupee (`INR` / `₹`, formatted with Indian digit grouping like `₹1,00,000.00`). If an invoice explicitly specifies another currency (e.g., `USD`, `EUR`, `GBP`, `AUD`), that currency code is preserved and displayed without automatic currency conversion. `MATH_TOLERANCE` and `CONFIDENCE_REVIEW_THRESHOLD` are configurable via `.env`.
4. **Simple Frontend State (`useState` + `fetch`):** Avoids unnecessary libraries (Redux, React Query, React Hook Form) so the code remains clean, modular, and easy to understand and maintain.
5. **15 MB Upload Limit:** Accommodates high-resolution multi-page scanned PDFs while preventing unbounded disk growth in a prototype.

---

## 3. Unresolved Questions I Would Still Ask the Council AP Team

1. **Authorization & Approval Hierarchy:** Who is authorized to verify or reject invoices? Should invoices above specific dollar thresholds require dual sign-off (maker/checker)?
2. **ERP Integration & 3-Way Matching:** Which finance system (e.g., TechnologyOne, SAP, Xero) is the source of truth, and should InvoiceGuard match invoices against purchase orders (POs) and goods receipts?
3. **Data Residency, Privacy & AI Governance:** Is sending real vendor invoices (which may contain bank details and personal names) to the public Google Gemini API permitted under council procurement/privacy policy, or is a private Vertex AI deployment with a data-processing agreement required?
4. **Retention & Audit Requirements:** How long must invoices and immutable audit logs be retained for statutory audit (e.g., 7 years)?
5. **Tax & Invoice Edge Cases:** How should credit notes, tax-exempt/mixed-GST line items, deposits/progress claims, and foreign-currency invoices be handled?
6. **Near-Duplicate & Fraud Controls:** Should we detect near-duplicates (same vendor, date, and amount with a different invoice number) and flag changes to a vendor's bank account details?
