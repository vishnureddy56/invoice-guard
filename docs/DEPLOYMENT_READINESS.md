# InvoiceGuard Deployment Readiness & Release Report

**Date:** 2026-12-18  
**Live Local URLs:**  
- **Frontend:** `http://127.0.0.1:5174`  
- **Backend API:** `http://127.0.0.1:8010` (`GET /api/health` → `200 OK`, `gemini_configured: true`)

---

## 1. Browser Testing Results & Manual Walkthrough

- **Automated Browser Testing:** Not executed in this environment because Chrome remote debugging (`DevToolsActivePort`) is not enabled.
- **Manual Browser Walkthrough Checklist (execute at `http://127.0.0.1:5174` using synthetic demonstration invoices only):**
  1. **Open the dashboard:** Confirm `API Connected` and `Model: gemini-2.5-flash` badges in the top bar, KPI cards, and Review Queue table.
  2. **Upload a clean invoice:** Go to **Upload Invoice**, drag-and-drop or browse a synthetic PDF, confirm loading state, emerald confirmation banner, and `verified` status.
  3. **Inspect extracted information:** Verify vendor name, invoice #, dates, line items, confidence pills (`% conf`), and recalculated vs. extracted totals.
  4. **Open an invoice requiring human review:** Return to **Review Queue** and click `apex_wrong_total.pdf` or `missing_vendor_and_invnum.pdf`.
  5. **Edit an incorrect field:** Change `Total Amount` from `675` to `550` (on `apex_wrong_total.pdf`).
  6. **Save and re-verify:** Click **Save & Re-Verify**, confirm `math_verified` updates and `TOTAL_MATH_MISMATCH` clears.
  7. **Open a duplicate invoice:** Open `civic_fleet_resubmitted.pdf` (`exact_file_duplicate`).
  8. **Navigate to its original invoice:** Click **View Original** in the rose **Duplicate Alert** banner and confirm it opens `civic_fleet_original.pdf`.
  9. **Inspect audit history:** Scroll to **Audit Trail** and confirm `invoice_uploaded` and `invoice_updated` events appear in reverse chronological order.
  10. **Test search and filters:** Return to **Review Queue** / **Invoice History**, search by vendor or invoice #, and toggle status filter pills (`All`, `Needs Review`, `Duplicates`, `Failed / Rejected`).

---

## 2. Security Findings & Configuration Audit

| Area | Status | Findings & Notes |
| --- | --- | --- |
| **`.gitignore`** | Passed | Excludes `.env`, `backend/.env`, `frontend/.env`, `*.db`/`*.sqlite*`, `backend/storage/*` (except `.gitkeep`), `node_modules/`, `.venv/`, `frontend/dist/`. |
| **`.env.example` Secret Check** | Fixed | Found a real API key pasted into `backend/.env.example` during inspection; sanitized back to `GEMINI_API_KEY=your_gemini_api_key_here`. Never store real keys in `.env.example`. |
| **Frontend Key Exposure** | Passed | `GEMINI_API_KEY` is only read in `backend/app/config.py`; `GET /api/health` returns only boolean `gemini_configured` and model name. |
| **Private Document Storage** | Passed | Uploaded files are stored under UUID filenames in `backend/storage/` (not mounted as static files) and served only via `/api/invoices/{id}/document`. |
| **Authentication** | **Prototype Limitation** | **No user authentication or RBAC is implemented.** Suitable only for local/synthetic demonstration. Must add council SSO (e.g., OIDC/Azure AD) before handling real vendor documents. |
| **Synthetic Data Policy** | Required | Use synthetic demonstration invoices only until authentication and encrypted managed storage are added. |

---

## 3. Configuration Changes Needed for Production

1. **Backend (`backend/.env` / hosting env vars):**
   - Set `APP_ENV=production` and `DEBUG=false`.
   - Set `CORS_ORIGINS` to the exact production frontend URL (e.g., `https://invoiceguard.vercel.app`) instead of `http://localhost:5173`.
   - Set `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-2.5-flash` in the host's secret manager.
   - Use absolute paths or managed services for `DATABASE_PATH` and `PRIVATE_STORAGE_DIR` if using a mounted persistent disk.
2. **Frontend (build-time env var):**
   - Set `VITE_API_BASE_URL` to the production backend HTTPS URL (e.g., `https://invoiceguard-api.onrender.com`), because `vite.config.ts`'s `/api` proxy only runs in `vite dev`, not in the static `dist/` build.

---

## 4. Recommended Free Deployment Plan (Do Not Deploy Without Approval)

- **Frontend Hosting — Vercel (Hobby/Free) or Cloudflare Pages:**
  - Connect repo with root directory `frontend/`, build command `npm run build`, output directory `dist`.
  - Set `VITE_API_BASE_URL` to the backend URL.
- **Backend Hosting — Render (Free Web Service) or Fly.io:**
  - Root directory `backend/`, build command `pip install -r requirements.txt`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
  - Set `GEMINI_API_KEY`, `GEMINI_MODEL`, `APP_ENV=production`, `DEBUG=false`, and `CORS_ORIGINS`.
- **Database & Private Storage Limitations on Free Tier:**
  - Render's free tier uses an **ephemeral filesystem**: SQLite (`invoiceguard.db`) and `backend/storage/` will reset when the container sleeps or redeploys.
  - This is fine for a **live synthetic demo**, but for persistent production data, migrate SQLite to managed Postgres (e.g., Neon/Supabase free tier) and `backend/storage/` to a private object bucket (e.g., Cloudflare R2 / Supabase Storage).
  - Render free instances also sleep after 15 minutes of inactivity (~30–50s cold start on first request).

---

## 5. Remaining Risks & Exact Next Steps

### Remaining Risks
- No authentication/authorization on API endpoints or document preview route.
- Ephemeral disk on free container hosts resets SQLite and uploaded files on restart.
- Manual browser walkthrough still needs to be executed by a human operator in Chrome/Edge.

### Exact Next Steps
1. Perform the **10-step Manual Browser Walkthrough** at `http://127.0.0.1:5174` using synthetic invoices.
2. Confirm whether you want to proceed with deploying the demo to Vercel + Render (and provide approval before deployment).
3. Before any real city council pilot: add OIDC/Azure AD authentication, managed PostgreSQL, and encrypted private object storage.
