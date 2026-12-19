# Project Assumptions & Policy Boundaries

1. **No Auto-Payment Authorization:** InvoiceGuard is a decision-support and verification tool. It never authorizes, schedules, or executes payments. Final approval remains with an authorized city council accounts payable officer.
2. **Local Prototype Persistence:** SQLite (`invoiceguard.db`) and local private filesystem storage (`backend/storage/`) are used for the prototype stage. Production deployment would migrate to managed PostgreSQL and encrypted private object storage (e.g., S3/GCS) with role-based authentication.
3. **Authentication Scope:** Stage 1 focuses on core architecture and verification pipelines; user authentication/SSO (e.g., council Azure AD / OIDC) is deferred to a later stage, though the document endpoint is already isolated from public static serving.
4. **Currency & Tax Defaults:** Default currency is `AUD` (configurable per extracted invoice) with a default mathematical rounding tolerance of `0.02` (`MATH_TOLERANCE`).
5. **Confidence Threshold:** Fields with AI-reported confidence below `0.80` (`CONFIDENCE_REVIEW_THRESHOLD`) automatically trigger a `LOW_CONFIDENCE_FIELD` human review flag.
6. **API Key Handling:** `GEMINI_API_KEY` is never exposed to the React frontend. If unconfigured during local development, uploads still succeed and persist privately, recording `extraction_failed` with a clear configuration notice.
