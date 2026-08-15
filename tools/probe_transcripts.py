# tools/probe_transcripts.py
"""
Download ALL transcript filings for a company (even short pointer-letters)
to local, and report word count of each.
    python -m tools.probe_transcripts "Larsen & Toubro"
"""
import sys
import time
from config import settings
from src.scraper.company_resolver import CompanyResolver
from src.scraper.bse_client import BseClient
from src.scraper.transcript_filter import TranscriptFilter
from src.scraper.pdf_downloader import PdfDownloader
from src.parser.pdf_text_extractor import PdfTextExtractor

name = " ".join(sys.argv[1:]) or "Larsen & Toubro"
c = CompanyResolver().resolve(name)
print(f"{c['canonical_name']} ({c['bse_scrip_code']})\n")

anns = BseClient().fetch_all_categories(c["bse_scrip_code"], "20250101", settings.DATE_TO)
transcripts = TranscriptFilter().filter(anns)
print(f"{len(transcripts)} transcript filings found. Downloading all...\n")

downloader = PdfDownloader()
extractor = PdfTextExtractor()

for t in transcripts:
    result = downloader.download(t, c["slug"], to_s3=False)
    if not result:
        print(f"  {t['_quarter']} {t['_fiscal_year']}: ✗ download failed\n")
        continue

    r = extractor.extract(result["local_path"])
    kind = "pointer-letter" if r["word_count"] < 2000 else "full transcript"
    print(f"  {t['_quarter']} {t['_fiscal_year']}  |  {r['word_count']:,} words  →  {kind}")
    print(f"     saved: {result['local_path']}")
    print(f"     HEADLINE: {t.get('HEADLINE','')[:80]}\n")
    time.sleep(settings.BSE_REQUEST_DELAY_SEC)