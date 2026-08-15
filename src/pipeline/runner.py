"""
Pipeline runner — runs the full pipeline for ONE company.
Used by both the CLI script (loops watchlist) and the API (on cache miss).
"""
import time
from datetime import datetime, timezone

from config import settings
from src.scraper.bse_client import BseClient
from src.scraper.transcript_filter import TranscriptFilter
from src.scraper.pdf_downloader import PdfDownloader
from src.parser.pdf_text_extractor import PdfTextExtractor
from src.parser.structural_parser import StructuralParser
from src.parser.llm_parser import LlmParser
from src.analysis.overall_analyzer import OverallAnalyzer
from src.storage.mongo_store import get_store

_bse = BseClient()
_filter = TranscriptFilter()
_downloader = PdfDownloader()
_extractor = PdfTextExtractor()
_structural = StructuralParser()
_llm = LlmParser()


def _build_document(company, transcript, sections, structural, llm) -> dict:
    q = (sections["pdf_quarter"][0] if sections.get("pdf_quarter")
         else transcript["_quarter"])
    fy = (sections["pdf_quarter"][1] if sections.get("pdf_quarter")
          else transcript["_fiscal_year"])
    return {
        "company": {
            "bse_scrip_code": company["bse_scrip_code"],
            "canonical_name": company["canonical_name"],
            "slug": company["slug"],
        },
        "quarter": q,
        "fiscal_year": fy,
        "call_date": sections.get("pdf_call_date") or transcript["_call_date"],
        "source": {
            "bse_news_id": transcript["NEWSID"],
            "pdf_s3_key": f"{settings.S3_PDF_PREFIX}/{company['slug']}/{q}_{fy}.pdf",
        },
        "structural": {
            "duration_min": structural["estimated_duration_min"],
            "duration_is_estimated": True,
            "keyword_counts": structural["keyword_counts"],
        },
        "llm": llm,
        "meta": {
            "extraction_version": "v1.0",
            "vocabulary_version": structural["vocabulary_version"],
            "llm_model": settings.GROQ_MODEL,
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        },
    }


def run_for_company(company: dict, force: bool = False) -> dict:
    """
    Run the full pipeline for one resolved company dict.
    Returns {"stored": N, "skipped": M, "status": "..."}.
    Idempotent: skips transcripts already in Mongo unless force=True.
    """
    store = get_store()
    scrip = company["bse_scrip_code"]
    print(f"[pipeline] {company['canonical_name']} ({scrip})")

    anns = _bse.fetch_all_categories(scrip, settings.DATE_FROM, settings.DATE_TO)
    transcripts = _filter.filter(anns)
    print(f"[pipeline] {len(transcripts)} transcripts found")

    stored = skipped = 0
    for t in transcripts:
        if not force and store.has_transcript(t["NEWSID"]):
            skipped += 1
            continue
        dl = _downloader.download(t, company["slug"], to_s3=True)
        if not dl:
            continue
        sections = _extractor.extract(dl["local_path"])
        if sections["word_count"] < 2000:      # pointer-letter, skip
            continue
        structural = _structural.parse(sections)
        llm = _llm.parse(sections["commentary_text"], sections["qa_text"],
                         sections.get("moderator_lines", ""))
        store.save_transcript(_build_document(company, t, sections, structural, llm))
        stored += 1
        time.sleep(settings.BSE_REQUEST_DELAY_SEC)

    # Refresh overall analysis if anything is stored for this company
    if store.get_transcripts_for_company(scrip):
        OverallAnalyzer().analyze_and_store(scrip)

    # Mark "processed" so we don't re-run for companies with zero transcripts
    store.db["company_status"].update_one(
        {"bse_scrip_code": scrip},
        {"$set": {"bse_scrip_code": scrip, "last_run": datetime.now(timezone.utc).isoformat(),
                  "transcript_count": stored + skipped}},
        upsert=True,
    )
    print(f"[pipeline] stored={stored} skipped={skipped}")
    return {"stored": stored, "skipped": skipped, "status": "ok"}