# scripts

Runs the actual product. Two files, run in this order:

1. **`load_companies.py`** — downloads BSE's scrip master (all active equity listings) and
   upserts it into Mongo's `companies` collection, keyed on `bse_scrip_code`. Run once at setup,
   then re-run whenever you want to pick up newly listed companies.

   ```
   python -m scripts.load_companies
   ```

2. **`run_pipeline.py`** — the main pipeline entry point. Reads `config/watchlist.yaml`, resolves
   each company name, and runs the full scrape → parse → LLM extract → store flow for each
   (delegated per-company to `src/pipeline/runner.py::run_for_company`). Idempotent — re-running
   skips transcripts already stored in Mongo unless `--force` is passed.

   ```
   python -m scripts.run_pipeline
   python -m scripts.run_pipeline --force
   ```

For debugging/inspection utilities (connection checks, PDF text dumps, split validation, etc.),
see `tools/` instead — those aren't part of the product run.
