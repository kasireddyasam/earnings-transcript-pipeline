# src/api

FastAPI backend that serves stored transcript data to the frontend.

Run: `uvicorn src.api.main:app --reload` → http://localhost:8000

## Endpoints (`main.py`)

- `GET /api/companies/search?q=` — type-ahead company search (name-fragment match against Mongo).
- `GET /api/companies/{scrip}/grid` — all stored quarters for a company: keyword counts,
  management, analysts, summary bullets, raw materials, legal issues, and the S3 key of the
  source PDF for each quarter.
- `GET /api/companies/{scrip}/analysis` — the cross-quarter narrative from `OverallAnalyzer`.
- `GET /` — serves `static/index.html`.

## `static/`

A minimal placeholder page (`index.html` + `app.js` + `style.css`, a few lines each) served at
`/`. It is **not** the product UI — that's the separate React/Vite app in `frontend/` at the
repo root, which talks to this same API (CORS is already configured for its dev server on
`localhost:5173`).
