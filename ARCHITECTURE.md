# Architecture

## End-to-end data flow

```
config/watchlist.yaml
        │
        ▼
CompanyResolver.resolve(name) ──────► Mongo `companies` (loaded by scripts/load_companies.py)
        │  scrip code + slug
        ▼
BseClient.fetch_all_categories() ───► BSE announcements API (curl_cffi, Chrome-impersonated)
        │  raw announcement dicts
        ▼
TranscriptFilter.filter() ──────────► only transcript filings, tagged with quarter/FY/call_date
        │
        ▼
PdfDownloader.download() ───────────► data/pdfs/<SLUG>/<Q>_<FY>.pdf  +  s3://bucket/pdfs/...
        │  local PDF path
        ▼
PdfTextExtractor.extract() ─────────► full_text / commentary_text / qa_text / moderator_lines
        │
        ├──► StructuralParser.parse()  ─► keyword_counts, management, qa_participants (no LLM)
        │
        └──► LlmParser.parse() ────────► management, analysts, summary bullets, concerns, ...
        │
        ▼
mongo_store.save_transcript() ──────► Mongo `transcripts` (structured summary; PDF stays in S3)
        │
        ▼
OverallAnalyzer.analyze_and_store() ► Mongo `analyses` (cross-quarter narrative, LLM-generated)
        │
        ▼
FastAPI (src/api/main.py) ──────────► React frontend
```

`src/pipeline/runner.py::run_for_company()` is what actually drives this per company — both
`scripts/run_pipeline.py` (looping the watchlist) and, eventually, the API's on-demand path call
into it.

## Key design decisions

### Idempotent caching — skip already-processed transcripts

Every transcript is upserted into Mongo keyed on `source.bse_news_id` (BSE's own announcement
ID), and `MongoStore.has_transcript()` is checked before doing any scrape/parse/LLM work for a
given filing. Downloaded PDFs are similarly skipped if the local file or S3 key already exists.
This means `python -m scripts.run_pipeline` is safe to re-run on a schedule (e.g. after a new
quarter's calls land) — it only does work for genuinely new filings, and `--force` is available
to intentionally re-process everything (e.g. after a parser/prompt change). This matters because
LLM calls are the expensive/rate-limited step in the pipeline; without this, every re-run would
burn quota re-extracting transcripts that haven't changed.

### Swappable LLM provider layer (Groq / Ollama)

`LlmParser` reads `settings.LLM_PROVIDER` ("groq" or "ollama") and dispatches to
`_call_groq()` or `_call_ollama()`, but the rest of the pipeline only ever calls
`LlmParser.parse()` — nothing else knows or cares which provider actually ran. This exists
because Groq's free tier has a quota that runs out during heavy development/testing, while a
local Ollama model (`llama3.2` or similar) has no quota but is slower and lower quality. Being
able to flip one setting to keep working locally, then flip back to Groq for real runs, avoids
blocking on quota resets. `GEMINI_API_KEY` is also configured and smoke-tested
(`tools/check_connections.py`), but Gemini is not currently wired into `LlmParser` as a third
provider — it's kept available for future extension.

### curl_cffi Chrome-impersonation to defeat BSE's Akamai TLS fingerprinting

BSE's announcement API and PDF endpoints are protected by Akamai, which fingerprints the TLS
handshake of the HTTP client making the request — not just headers. A request made with Python's
standard `requests` library gets silently served an HTML block page (wrong `Content-Type`) even
with browser-identical headers, because `requests`' underlying TLS stack doesn't look like a real
browser's at the handshake level. Both `BseClient` and `PdfDownloader` instead use a
`curl_cffi.requests.Session(impersonate="chrome")`, which replicates Chrome's actual TLS
fingerprint (cipher suites, extensions, ordering) — this is what gets past the block. Every
fetch also checks `Content-Type`/PDF magic bytes and raises rather than silently accepting a
block page as data, so a regression here fails loudly instead of quietly storing garbage.

### Moderator-line-based analyst extraction

Reliably getting analyst names and firms from a transcript is hard because Q&A formatting varies
quarter to quarter and company to company. The moderator's introduction of each questioner
("next question is from X of Y"), however, is a small, consistent, and complete signal —
`PdfTextExtractor.extract_moderator_lines()` pulls every "Moderator:" turn from the transcript
(falling back to a broader intro-phrase regex if there's no labeled moderator). These lines are
short enough to include in the LLM prompt *in full*, unlike the full Q&A text which has to be
truncated to fit the token budget — so analyst identification doesn't get cut off partway through
a long call. `StructuralParser._find_qa_participants()` uses the same underlying signal
(moderator introduction phrasing) for its no-LLM participant extraction.

### Summaries in MongoDB vs. full PDFs in S3

The structured, per-quarter extraction (management, analysts, summary bullets, keyword counts,
etc.) is stored as a Mongo document; the source PDF itself is stored in S3, referenced from the
Mongo document only by its S3 key (`source.pdf_s3_key`). This split exists because the two have
very different access patterns and sizes: the API and frontend need fast, queryable, structured
reads of summaries across many quarters/companies at once — exactly what Mongo is good at — while
the full PDFs are large binary blobs that are fetched individually and rarely (e.g. "show me the
original transcript"), which is what S3 is for and cheap at. Keeping PDFs out of Mongo keeps the
database small, fast, and cheap to query; keeping structured data out of S3 avoids having to
parse a PDF or a blob store's metadata just to answer "what did management say about margins last
quarter."
