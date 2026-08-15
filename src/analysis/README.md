# src/analysis

Cross-quarter analysis built from the per-quarter summaries already stored in Mongo.

## Files

- **`overall_analyzer.py`** — `OverallAnalyzer.analyze_and_store(scrip_code)` reads every stored
  transcript for a company (oldest → newest), builds a compact digest of each quarter's summary
  bullets, and asks the LLM for a single narrative covering how the business evolved, what
  management promised vs. delivered, recurring themes, and emerging risks. Stored in the
  `analyses` Mongo collection. Called automatically by `src/pipeline/runner.py` after new
  transcripts are stored for a company.
- **`comparator.py`**, **`qa_engine.py`** — currently empty files. They're placeholders reserved
  for future work (e.g. structured quarter-over-quarter comparison, a Q&A/chat interface over
  stored transcripts) — not wired into the pipeline or API yet.
