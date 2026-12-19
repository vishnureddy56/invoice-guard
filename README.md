# InvoiceGuard

AI-powered invoice processing and deterministic verification prototype for a city council's accounts payable team.

InvoiceGuard separates **AI-assisted structured extraction** (Google Gemini via the official `google-genai` SDK) from **deterministic financial verification** (independent line-item and total recalculation, normalized duplicate detection, and policy-driven human review flags). It never auto-authorizes or executes payments.

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Lucide Icons
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLite
- **AI:** Google Gemini API (`google-genai` SDK, configurable model)

## Project Structure

```text
SMARTDOCS/
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ASSUMPTIONS.md
│   └── AI_DEVELOPMENT_LOG.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── storage/              # Private document storage (not publicly served)
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── database.py
│       ├── models/invoice.py
│       ├── routers/
│       │   ├── health.py
│       │   └── invoices.py
│       └── services/
│           ├── storage.py
│           ├── extraction.py
│           ├── verification.py
│           └── duplicate.py
└── frontend/
    ├── .env.example
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── api/client.ts
        ├── types/invoice.ts
        ├── pages/
        └── components/
```

## Quick Start

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Running Tests

**Backend (`pytest`):**
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

**Frontend type-check & production build:**
```powershell
cd frontend
npm run build
```

## Documentation

- [Architecture & Data Flow](docs/ARCHITECTURE.md)
- [Assumptions & Policy Boundaries](docs/ASSUMPTIONS.md)
- [AI Development Log](docs/AI_DEVELOPMENT_LOG.md)
