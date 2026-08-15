"""
Full pipeline for the watchlist: fetch → filter → download → parse → store.
Run once (or after a new quarter). Re-running skips already-stored transcripts.

    python -m scripts.run_pipeline
    python -m scripts.run_pipeline --force   # re-parse even if stored
"""
import sys
import time
from datetime import datetime, timezone

import yaml

from config import settings
from src.scraper.company_resolver import CompanyResolver
from src.scraper.bse_client import BseClient
from src.scraper.transcript_filter import TranscriptFilter
from src.scraper.pdf_downloader import PdfDownloader
from src.parser.pdf_text_extractor import PdfTextExtractor
from src.parser.structural_parser import StructuralParser
from src.parser.llm_parser import LlmParser
from src.storage.mongo_store import get_store
from src.analysis.overall_analyzer import OverallAnalyzer

FORCE = "--force" in sys.argv


def build_document(company, transcript, sections, structural, llm) -> dict:
    return {
        "company": {
            "bse_scrip_code": company["bse_scrip_code"],
            "canonical_name": company["canonical_name"],
            "slug": company["slug"],
        },
        "quarter": sections.get("pdf_quarter", (transcript["_quarter"], None))[0]
                   if sections.get("pdf_quarter") else transcript["_quarter"],
        "fiscal_year": sections["pdf_quarter"][1] if sections.get("pdf_quarter")
                       else transcript["_fiscal_year"],
        "call_date": sections.get("pdf_call_date") or transcript["_call_date"],
        "source": {
            "bse_news_id": transcript["NEWSID"],
            "pdf_s3_key": f"{settings.S3_PDF_PREFIX}/{company['slug']}/"
                          f"{transcript['_quarter']}_{transcript['_fiscal_year']}.pdf",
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


# def main():
#     resolver = CompanyResolver()
#     client = BseClient()
#     filt = TranscriptFilter()
#     downloader = PdfDownloader()
#     extractor = PdfTextExtractor()
#     structural_parser = StructuralParser()
#     llm_parser = LlmParser()
#     store = get_store()

#     names = yaml.safe_load(settings.WATCHLIST_PATH.read_text(encoding="utf-8"))["companies"]

#     for name in names:
#         company = resolver.resolve(name)
#         print(f"\n=== {company['canonical_name']} ===")

#         anns = client.fetch_all_categories(
#             company["bse_scrip_code"], settings.DATE_FROM, settings.DATE_TO)
#         transcripts = filt.filter(anns)
#         print(f"{len(transcripts)} transcripts")

#         for t in transcripts:
#             news_id = t["NEWSID"]
#             tag = f"{t['_quarter']} {t['_fiscal_year']}"

#             if not FORCE and store.has_transcript(news_id):
#                 print(f"  {tag}: already stored, skip")
#                 continue

#             dl = downloader.download(t, company["slug"], to_s3=True)
#             if not dl:
#                 print(f"  {tag}: download failed, skip")
#                 continue

#             sections = extractor.extract(dl["local_path"])
#             if sections["word_count"] < 2000:
#                 print(f"  {tag}: pointer-letter ({sections['word_count']}w), skip")
#                 continue

#             structural = structural_parser.parse(sections)
#             print(f"  {tag}: calling LLM...")
#             llm = llm_parser.parse(sections["commentary_text"], sections["qa_text"])

#             doc = build_document(company, t, sections, structural, llm)
#             store.save_transcript(doc)
#             print(f"  {tag}: ✅ stored "
#                   f"({len(llm.get('summary_bullets', []))} bullets, "
#                   f"{len(llm.get('analysts', []))} analysts)")
#             time.sleep(settings.BSE_REQUEST_DELAY_SEC)

#             print(f"  generating overall analysis...")
#             OverallAnalyzer().analyze_and_store(company["bse_scrip_code"])
#             print(f"  ✅ overall analysis stored")
#     print("\nDone.")

def main():
    import yaml
    from config import settings
    from src.scraper.company_resolver import CompanyResolver
    from src.pipeline.runner import run_for_company

    force = "--force" in sys.argv
    names = yaml.safe_load(settings.WATCHLIST_PATH.read_text(encoding="utf-8"))["companies"]
    resolver = CompanyResolver()
    for name in names:
        company = resolver.resolve(name)
        run_for_company(company, force=force)

if __name__ == "__main__":
    main()