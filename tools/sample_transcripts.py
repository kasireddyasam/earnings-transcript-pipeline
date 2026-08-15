"""
Pull the newest transcript from each of N companies into LOCAL storage,
then run the split + management-probe diagnostic across all of them.

    python -m tools.sample_transcripts

Edit COMPANIES below to test whatever mix you like.
"""
import time

from config import settings
from src.scraper.company_resolver import CompanyResolver, CompanyNotFoundError
from src.scraper.bse_client import BseClient
from src.scraper.transcript_filter import TranscriptFilter
from src.scraper.pdf_downloader import PdfDownloader
from src.parser.pdf_text_extractor import PdfTextExtractor

# A varied mix — different sectors, sizes, IR styles. Edit freely.
COMPANIES = [
    "Reliance Industries",
    "Infosys",
    "Tata Consultancy Services",
    "HDFC Bank",
    "Larsen & Toubro",
    "Asian Paints",
    "Tata Motors",
    "HEG",
    "Astra Microwave Products",
    "Zen Technologies",
]

# Short window — just need the most recent transcript per company
SAMPLE_FROM = "20260101"
SAMPLE_TO = settings.DATE_TO


def sample():
    resolver = CompanyResolver()
    client = BseClient()
    filt = TranscriptFilter()
    downloader = PdfDownloader()

    got = []
    for name in COMPANIES:
        print(f"\n{'─'*70}\n{name}")
        try:
            company = resolver.resolve(name)
        except CompanyNotFoundError as e:
            print(f"  ✗ resolve failed: {e}")
            continue
        
        anns = client.fetch_all_categories(company["bse_scrip_code"], SAMPLE_FROM, SAMPLE_TO)
        transcripts = filt.filter(anns)
        if not transcripts:
            print(f"  ⚠ no transcript found in window")
            continue

        newest = transcripts[0]                       # filter sorts newest first
        result = downloader.download(newest, company["slug"], to_s3=False)
        if result:
            got.append((company["slug"], newest["_quarter"], newest["_fiscal_year"],
                        result["local_path"]))
        time.sleep(settings.BSE_REQUEST_DELAY_SEC)

    print(f"\n\n{'='*70}\nDIAGNOSTIC — {len(got)} PDFs\n{'='*70}")
    diagnose(got)


def find_mgmt_block(text: str):
    """Locate the participant/management heading in the opening (first ~4000 chars)
    and show what follows — so we can eyeball that names are present."""
    for kw in ("Call Participants", "Corporate Participants", "Management", "Participants"):
        i = text.lower().find(kw.lower())
        if 0 <= i < 4000:
            snippet = text[i:i + 250].replace("\n", " ")
            return kw, snippet
    return None, None


def diagnose(got):
    extractor = PdfTextExtractor()
    for slug, q, fy, path in got:
        r = extractor.extract(path)
        split_ok = len(r["qa_text"].strip()) > 0
        mgmt_kw, mgmt_snip = find_mgmt_block(r["commentary_text"])

        print(f"\n{'='*70}\n{slug}  {q} {fy}")
        print(f"  words: total={r['word_count']:,}  commentary={r['commentary_word_count']:,}  qa={r['qa_word_count']:,}")
        print(f"  split: {'✅' if split_ok else '❌ NO MARKER'}", end="")
        if split_ok:
            print(f"  → cut at: ...{r['qa_text'].strip()[:90]}...".replace('\n', ' '))
        else:
            print(f"  → commentary tail: ...{r['commentary_text'].strip()[-150:]}".replace('\n', ' '))
        if mgmt_kw:
            print(f"  mgmt block ('{mgmt_kw}'): {mgmt_snip}")
        else:
            print(f"  mgmt block: ⚠ not found in opening 4000 chars")


if __name__ == "__main__":
    sample()