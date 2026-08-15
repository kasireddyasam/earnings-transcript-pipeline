# src/storage

All MongoDB and S3 access goes through this folder — nothing else builds connection strings.

## Files

- **`mongo_store.py`** — `MongoStore` wraps the Mongo client and exposes the collections used by
  the app:
  - `companies` — the BSE scrip master (loaded by `scripts/load_companies.py`)
  - `transcripts` — one document per earnings-call transcript, upserted keyed on
    `source.bse_news_id` (this is what makes pipeline re-runs idempotent)
  - `analyses` — one cross-quarter narrative per company (written by `OverallAnalyzer`)
  - `company_status` — tracks which companies the pipeline has already run for

  Use the module-level `get_store()` to get a shared singleton instance rather than
  instantiating `MongoStore` directly.

- **`s3_store.py`** — `S3Store` uploads/downloads/checks-existence of transcript PDFs in S3, keyed
  as `pdfs/<SLUG>/<Q>_<FY>.pdf`. Only full PDFs live here — the structured summaries extracted
  from them live in Mongo (see root `ARCHITECTURE.md` for the reasoning).
