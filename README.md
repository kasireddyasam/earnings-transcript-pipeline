# Transcripts Pipeline

An AI pipeline that scrapes earnings-call transcripts for BSE-listed companies, extracts
structured insights with an LLM, and serves them through an API and a web UI.

## Pipeline workflow

```
scrape → parse → LLM extract → store → serve
```

1. **Scrape** (`src/scraper/`) — resolve a company name to its BSE scrip code, pull corporate
   announcements from BSE's API across all categories, filter down to earnings-call transcript
   filings, and download the transcript PDFs (locally and to S3). BSE's API/PDF endpoints sit
   behind an Akamai bot guard that TLS-fingerprints standard Python HTTP clients, so requests
   are made with `curl_cffi` impersonating Chrome (see `ARCHITECTURE.md`).
2. **Parse** (`src/parser/`) — extract text from each PDF (PyMuPDF), split it into the opening
   management commentary and the Q&A section, and run pattern-based structural extraction
   (keyword counts, management list, Q&A participants, moderator lines used later for analyst
   name/firm extraction).
3. **LLM extract** (`src/parser/llm_parser.py`) — send the commentary + Q&A text to an LLM
   (Groq or a local Ollama model — swappable via `LLM_PROVIDER` in `config/settings.py`) with a
   strict anti-hallucination prompt, and get back structured JSON: management, analysts, summary
   bullets, concerns, external factors, etc.
4. **Store** (`src/storage/`) — the structured per-quarter summary document goes into MongoDB;
   the full transcript PDF goes into S3. Re-running the pipeline skips transcripts already
   stored (idempotent, keyed on BSE's announcement ID).
5. **Serve** (`src/api/`, `frontend/`) — a FastAPI backend reads from MongoDB and exposes company
   search, the per-company quarter grid, and the cross-quarter analysis. A React/Vite frontend
   (in `frontend/`) consumes that API. **Note:** the frontend is an early skeleton right now
   (`App.tsx` just does a connectivity check) — it's the intended surface to build the real UI
   on, not a finished product.

## Tech stack

- **Python 3** — pipeline, parsing, API
- **MongoDB** (`pymongo`) — company master + structured transcript summaries + analyses
- **AWS S3** (`boto3`) — full transcript PDFs
- **Groq** / **Ollama** — LLM extraction (swappable provider)
- **PyMuPDF (`fitz`)** — PDF text extraction
- **curl_cffi** — Chrome-impersonating HTTP client (defeats BSE's Akamai TLS fingerprinting)
- **FastAPI** + **uvicorn** — backend API
- **React 19 + TypeScript + Vite** — frontend

## Setup — run from zero

```bash
# 1. Clone and enter the repo
git clone <your-fork-url>
cd transcripts-pipeline

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Configure secrets
copy .env.example .env         # Windows
# cp .env.example .env         # macOS/Linux
# then fill in .env with real MongoDB/AWS/Groq/Gemini credentials

# 5. Load the BSE company master into MongoDB (run once, re-run to refresh)
python -m scripts.load_companies

# 6. Edit config/watchlist.yaml to list the companies you want, then run the pipeline
python -m scripts.run_pipeline

# 7. Start the API
uvicorn src.api.main:app --reload
# → http://localhost:8000

# 8. Start the frontend (separate terminal)
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

## Project structure

```
transcripts-pipeline/
├── config/                  # settings.py (env/config loader), watchlist.yaml, keywords.yaml
├── scripts/                 # runs the product — main pipeline + company loader
│   ├── load_companies.py
│   └── run_pipeline.py
├── tools/                   # diagnostics — not part of the product run
│   ├── check_connections.py
│   ├── inspect_pdf_text.py
│   ├── list_companies.py
│   ├── list_gemini_models.py
│   ├── probe_transcripts.py
│   ├── sample_transcripts.py
│   └── validate_splits.py
├── src/
│   ├── scraper/              # BSE API client, company resolver, transcript filter, PDF downloader
│   ├── parser/                # PDF text extraction, structural (regex/keyword) parsing, LLM extraction
│   ├── storage/               # MongoDB + S3 access
│   ├── analysis/              # cross-quarter analysis (comparator.py / qa_engine.py are stubs, not yet implemented)
│   ├── api/                   # FastAPI backend + a minimal static placeholder UI
│   └── pipeline/              # runner.py — orchestrates one company end-to-end
├── frontend/                 # React + TypeScript + Vite UI (early skeleton)
├── data/                     # local PDF cache (gitignored)
├── requirements.txt
├── .env.example
├── ARCHITECTURE.md
└── CONTRIBUTING.md
```

`scripts/` runs the actual product (company loading, the pipeline). `tools/` holds
diagnostic/inspection utilities for debugging the scraper and parser — useful during
development, not required for a normal run.
