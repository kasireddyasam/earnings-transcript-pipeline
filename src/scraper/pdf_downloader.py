"""
PdfDownloader — downloads transcript PDFs from BSE and stores them
locally + in S3.

Flow per transcript:
    BSE URL → data/pdfs/<SLUG>/<Q>_<FY>.pdf → s3://bucket/pdfs/<SLUG>/<Q>_<FY>.pdf

Skips work already done (local file exists / S3 key exists) so re-runs
are fast and safe.
"""
import time
from pathlib import Path
from typing import Dict, Optional

from curl_cffi import requests

from config import settings
from src.storage.s3_store import S3Store


class PdfDownloader:
    def __init__(self):
        # Same Chrome-impersonating session as BseClient — the PDF files
        # sit behind the same Akamai guard as the API.
        self.session = requests.Session(impersonate="chrome")
        self.session.headers.update(settings.BSE_HEADERS)
        self.s3 = S3Store()

    def download(self, transcript: Dict, slug: str, to_s3: bool = True) -> Optional[Dict]:
        """
        transcript: one enriched dict from TranscriptFilter
        slug:       company slug, e.g. 'ZEN-TECHNOLOGIES'

        Returns {"local_path": ..., "s3_key": ...} or None on failure.
        """
        attachment = transcript["ATTACHMENTNAME"]
        quarter = transcript["_quarter"]
        fy = transcript["_fiscal_year"]

        pdf_urls = [
            f"{settings.BSE_PDF_BASE}/{attachment}",      # recent files
            f"{settings.BSE_PDF_BASE_HIS}/{attachment}",  # older files
        ]
        local_path = settings.LOCAL_PDF_DIR / slug / f"{quarter}_{fy}.pdf"

        # --- 1. Local file: download if not already there --- 
        if local_path.exists():
            print(f"  {quarter} {fy}: local file exists, skipping download")
        else:
            pdf_bytes = None
            for pdf_url in pdf_urls:
                pdf_bytes = self._fetch(pdf_url)
                if pdf_bytes is not None:
                    break
            if pdf_bytes is None:
                return None
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(pdf_bytes)
            print(f"  {quarter} {fy}: downloaded {len(pdf_bytes):,} bytes → {local_path}")

        # --- 2. S3: upload if not already there (skippable for local testing) ---
        s3_key = None
        if to_s3:
            s3_key = self.s3.transcript_key(slug, quarter, fy)
            if self.s3.exists(s3_key):
                print(f"  {quarter} {fy}: already in S3, skipping upload")
            else:
                self.s3.upload_file(local_path, s3_key)
                print(f"  {quarter} {fy}: uploaded → s3://{self.s3.bucket}/{s3_key}")

        return {"local_path": str(local_path), "s3_key": s3_key}

    def _fetch(self, url: str, max_retries: int = 3) -> Optional[bytes]:
        """Download the PDF bytes, verifying we got a real PDF (not an HTML
        block page). PDF files always start with the bytes '%PDF'."""
        for attempt in range(1, max_retries + 1):
            try:
                resp = self.session.get(url, timeout=60)
                resp.raise_for_status()
                if not resp.content.startswith(b"%PDF"):
                    raise ValueError("response is not a PDF (block page?)")
                return resp.content
            except Exception as e:
                # 404 = file is not at this location; retrying won't help.
                # Move on immediately so the caller tries the next URL.
                if "404" in str(e):
                    return None
                if attempt == max_retries:
                    print(f"  ✗ giving up on {url}: {e}")
                    return None
                time.sleep(2 ** attempt)
        return None


# ---------------------------------------------------------------------------
# Smoke test — full chain: resolve → fetch → filter → download all 5 PDFs.
#   python -m src.scraper.pdf_downloader
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import yaml
    from src.scraper.company_resolver import CompanyResolver
    from src.scraper.bse_client import BseClient
    from src.scraper.transcript_filter import TranscriptFilter

    names = yaml.safe_load(settings.WATCHLIST_PATH.read_text(encoding="utf-8"))["companies"]
    company = CompanyResolver().resolve(names[0])
    print(f"→ {company['canonical_name']}\n")

    announcements = BseClient().fetch_announcements(
        company["bse_scrip_code"], settings.DATE_FROM, settings.DATE_TO)
    transcripts = TranscriptFilter().filter(announcements)
    print(f"\n{len(transcripts)} transcripts to download:\n")

    downloader = PdfDownloader()
    results = []
    for t in transcripts:
        result = downloader.download(t, company["slug"])
        if result:
            results.append(result)
        time.sleep(settings.BSE_REQUEST_DELAY_SEC)   # politeness between PDFs

    print(f"\n✅ {len(results)}/{len(transcripts)} PDFs stored locally + S3")