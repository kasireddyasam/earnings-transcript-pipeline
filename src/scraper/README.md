# src/scraper

Turns a company name into downloaded transcript PDFs.

## Flow

```
company name
  → CompanyResolver.resolve()      (company_resolver.py)   → scrip code + slug (from Mongo)
  → BseClient.fetch_all_categories() (bse_client.py)        → raw BSE announcements
  → TranscriptFilter.filter()      (transcript_filter.py)   → transcript filings only, with
                                                                _quarter/_fiscal_year/_call_date
  → PdfDownloader.download()       (pdf_downloader.py)      → PDF saved locally + uploaded to S3
```

## Files

- **`company_resolver.py`** — `CompanyResolver.resolve(name)` looks up a company in Mongo's
  `companies` collection (exact normalized-name match, then unique-prefix match, else raises
  `CompanyNotFoundError` with suggestions). Also accepts a raw BSE scrip code.
- **`bse_client.py`** — `BseClient` fetches raw announcement metadata from BSE's API for a scrip
  code, paging through results and merging across categories (transcripts can be filed under
  Result, Board Meeting, Others — not just Company Update). Uses a `curl_cffi` Chrome-impersonating
  session to get past BSE's Akamai bot guard (see root `ARCHITECTURE.md`).
- **`transcript_filter.py`** — `TranscriptFilter.filter(announcements)` keeps only the
  announcements that are actually earnings-call transcripts (PDF attachment + subcategory/text
  checks), and works out which quarter/fiscal year and call date each belongs to.
- **`pdf_downloader.py`** — `PdfDownloader.download(transcript, slug)` downloads the PDF (verifying
  it's a real PDF, not a block page), saves it to `data/pdfs/<SLUG>/<Q>_<FY>.pdf`, and uploads it
  to S3 via `S3Store`. Skips work already done so re-runs are cheap.
