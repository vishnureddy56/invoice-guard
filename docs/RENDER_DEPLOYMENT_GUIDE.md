# InvoiceGuard — Render Deployment Guide

This guide explains how to deploy **InvoiceGuard** (`https://github.com/vishnureddy56/invoice-guard`) to **Render** using:
- **Frontend:** React + Vite → **Render Static Site** (`$0/mo` Free tier)
- **Backend:** Python + FastAPI → **Render Web Service** (SQLite + private uploads on a **Persistent Disk**)
- **AI:** Google Gemini API (`GEMINI_API_KEY` stored only in backend environment variables)

> **Important Security Warning:** This prototype currently has **no user authentication or role-based access control (RBAC)**. Deploy it **only for demonstration using synthetic invoices**. Do **not** upload real or confidential city council vendor invoices.

---

## 1. Free vs. Paid Limitations & Estimated Cost

On Render, **Persistent Disks cannot be attached to Free Web Services**.

| Option | Backend Compute | Persistent Disk | Frontend Static Site | Estimated Cost | Behavior |
| --- | --- | --- | --- | --- | --- |
| **Persistent Disk (Configured in `render.yaml`)** | Starter (`0.5 CPU / 512 MB RAM`, always-on): **$7.00/mo** | `1 GB` (`$0.25/GB/mo`): **$0.25/mo** (`10 GB` = `$2.50/mo`) | Free Static Site: **$0.00/mo** | **$7.25 / month** (1 GB disk) | SQLite DB and uploaded PDFs/images **persist** across restarts and redeploys; no cold starts. |
| **Zero-Cost Demo Alternative** | Free Web Service: **$0.00/mo** | *Not supported* (ephemeral filesystem) | Free Static Site: **$0.00/mo** | **$0.00 / month** | Sleeps after 15 min idle (~30–50s cold start); SQLite DB and uploaded files **reset** on sleep/restart. |

Do **not** select the Starter plan or attach a disk unless you approve the paid billing on your Render account.

---

## 2. Prerequisites

1. A [Render](https://render.com) account connected to GitHub.
2. Repository `https://github.com/vishnureddy56/invoice-guard` pushed with the latest deployment config (`render.yaml`, updated `backend/app/config.py`, `backend/app/main.py`, `frontend/src/api/client.ts`).
3. A valid Google Gemini API key (never committed to GitHub).
4. Synthetic test PDF/PNG invoices (never real customer invoices).

---

## 3. Deploying via Render Blueprint (`render.yaml`) — Recommended

1. Log in to the Render Dashboard and click **New + → Blueprint**.
2. Connect your GitHub account and select **`vishnureddy56/invoice-guard`** (`main` branch).
3. Render detects [`render.yaml`](../render.yaml) and shows two services:
   - `invoiceguard-api` (Python Web Service, Starter plan + 1 GB disk at `/var/data`)
   - `invoiceguard-web` (Static Site, Free tier)
4. When prompted for `sync: false` environment variables:
   - **`invoiceguard-api` → `GEMINI_API_KEY`**: Paste your Gemini API key (keep secret).
   - **`invoiceguard-api` → `CORS_ORIGINS`**: Temporarily enter `https://invoiceguard-web.onrender.com` (you will update it to the **exact** generated frontend URL after step 6).
   - **`invoiceguard-web` → `VITE_API_BASE_URL`**: Temporarily enter `https://invoiceguard-api.onrender.com` (you will update it to the **exact** generated backend URL after step 6).
5. Review the estimated monthly cost (**\$7.25/mo** for Starter + 1 GB disk) and click **Apply** *only if you approve the paid backend plan*.
6. Wait for both deploys to finish, then confirm the **exact** URLs assigned by Render:
   - If either URL differs from what you typed in step 4:
     - Update **`invoiceguard-api` → `CORS_ORIGINS`** to the exact frontend URL (no trailing slash needed; backend strips trailing slashes automatically).
     - Update **`invoiceguard-web` → `VITE_API_BASE_URL`** to the exact backend URL, then trigger **Manual Deploy → Clear build cache & deploy** on `invoiceguard-web` (because Vite bakes `VITE_*` variables in at build time!).

---

## 4. Manual Dashboard Deployment (Without Blueprint)

### A. Backend Web Service (`invoiceguard-api`)
- **New + → Web Service** → select `vishnureddy56/invoice-guard` (`main`)
- **Name:** `invoiceguard-api`
- **Runtime:** `Python 3`
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/api/health`
- **Instance Type:** `Starter` (\$7/mo) if attaching a disk *(or `Free` \$0/mo for ephemeral demo without disk)*
- **Persistent Disk (Starter+ only):** Name `invoiceguard-data`, Mount Path `/var/data`, Size `1 GB` (\$0.25/mo)
- **Environment Variables:**

| Variable | Value | Notes |
| --- | --- | --- |
| `PYTHON_VERSION` | `3.12.10` | Matches local Python 3.12 |
| `APP_ENV` | `production` | Disables debug mode & blocks wildcard `*` CORS |
| `DEBUG` | `false` | Production safety |
| `GEMINI_API_KEY` | *(your key)* | Secret — backend only |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Configurable |
| `DATABASE_PATH` | `/var/data/invoiceguard.db` | Persistent disk *(use `./invoiceguard.db` on Free ephemeral)* |
| `PRIVATE_STORAGE_DIR` | `/var/data/storage` | Persistent disk *(use `./storage` on Free ephemeral)* |
| `CORS_ORIGINS` | `https://<your-frontend>.onrender.com` | Exact frontend origin (no `*`) |
| `MAX_UPLOAD_SIZE_MB` | `15` | Upload cap |
| `CONFIDENCE_REVIEW_THRESHOLD` | `0.80` | Confidence threshold for review flag |
| `MATH_TOLERANCE` | `0.02` | Math rounding tolerance |

### B. Frontend Static Site (`invoiceguard-web`)
- **New + → Static Site** → select `vishnureddy56/invoice-guard` (`main`)
- **Name:** `invoiceguard-web`
- **Root Directory:** `frontend`
- **Build Command:** `npm ci && npm run build`
- **Publish Directory:** `dist`
- **Environment Variable:**
  - `VITE_API_BASE_URL` = `https://<your-backend>.onrender.com`
- **Redirects / Rewrites:** Source `/*` → Destination `/index.html` (Action: `Rewrite`)
- **Headers:**
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `X-Frame-Options: SAMEORIGIN`

---

## 5. Post-Deployment Verification Checklist

1. **Backend health check:** Visit `https://<your-backend>.onrender.com/api/health` and confirm:
   ```json
   {"status":"ok","app_name":"InvoiceGuard API","version":"0.1.0","gemini_configured":true,"gemini_model":"gemini-2.5-flash"}
   ```
   Confirm **no API key value** appears in the response.
2. **Frontend loads & connects:** Open `https://<your-frontend>.onrender.com` and verify top-bar pills show **`API Connected`** and **`Model: gemini-2.5-flash`**.
3. **Upload a synthetic clean invoice PDF:** Confirm extraction succeeds, `math_verified` is green, and PDF preview renders in the left pane.
4. **Upload a synthetic duplicate & math-error invoice:** Confirm `POTENTIAL_DUPLICATE` / `TOTAL_MATH_MISMATCH` flags appear, edit the total, click **Save & Re-Verify**, and inspect **Audit Trail**.
5. **Persistence check (paid disk only):** Restart `invoiceguard-api` from the Render Dashboard (**Manual Deploy → Restart service**), reload the frontend, and confirm uploaded invoices and PDF previews are still present.
6. **Private storage check:** Confirm `https://<your-backend>.onrender.com/storage/...` returns `404 Not Found` (files are never mounted publicly).

---

## 6. Common Deployment Errors & Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Browser console shows `CORS error` | `CORS_ORIGINS` doesn't match the exact frontend URL | Set `CORS_ORIGINS` on `invoiceguard-api` to the exact `https://...onrender.com` URL and restart the backend. |
| Frontend shows `API Disconnected` | `VITE_API_BASE_URL` missing or changed after build | Set `VITE_API_BASE_URL` on `invoiceguard-web` and trigger a **rebuild** (Vite reads `VITE_*` at build time). |
| Backend crashes on startup with `Wildcard '*' CORS_ORIGINS is not allowed in production` | `CORS_ORIGINS=*` while `APP_ENV=production` | Replace `*` with the explicit frontend HTTPS URL. |
| `Gemini extraction failed: GEMINI_API_KEY is not configured` | Missing or placeholder `GEMINI_API_KEY` | Add your real key under `invoiceguard-api → Environment`. |
| Uploaded invoices disappear after restart | Running on Render **Free** tier (ephemeral filesystem) | Expected on Free tier; upgrade to Starter + Persistent Disk (or migrate to Postgres + object storage) for persistence. |
| Slow first request (30–50s) | Render Free tier cold start | Upgrade to Starter (\$7/mo) for always-on compute. |
| `ModuleNotFoundError: No module named 'app'` | `Root Directory` not set to `backend` | Set `Root Directory` to `backend` in Render Web Service settings. |
