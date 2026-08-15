# tools

Diagnostic and inspection utilities used while developing/debugging the scraper and parser.
None of these are required for a normal pipeline run — see `scripts/` for that.

- **`check_connections.py`** — smoke-tests MongoDB, S3, Groq, and Gemini connectivity. Run this
  first after setting up `.env` to confirm everything is reachable.
  `python -m tools.check_connections`
- **`inspect_pdf_text.py`** — dumps the raw or section-split text of a downloaded PDF, to eyeball
  what the extractor is seeing. `python -m tools.inspect_pdf_text <SLUG> [head|all|qa]`
- **`list_companies.py`** — browse/search the companies loaded into Mongo.
  `python -m tools.list_companies [search term|--all]`
- **`list_gemini_models.py`** — lists Gemini models available to the configured API key.
  `python -m tools.list_gemini_models`
- **`probe_transcripts.py`** — downloads every transcript filing (including short pointer-letters)
  for one company and reports word counts, to debug the transcript filter.
  `python -m tools.probe_transcripts "<Company Name>"`
- **`sample_transcripts.py`** — pulls the latest transcript across a fixed sample of companies and
  runs the section-split/management-block diagnostic — a quick regression check when tuning the
  parser. `python -m tools.sample_transcripts`
- **`validate_splits.py`** — validates commentary/Q&A section splitting across every PDF already
  downloaded locally. `python -m tools.validate_splits`
