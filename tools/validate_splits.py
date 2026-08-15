# tools/validate_splits.py
"""
Validate section-splitting across EVERY downloaded PDF.
Run:  python -m tools.validate_splits
"""
from config import settings
from src.parser.pdf_text_extractor import PdfTextExtractor

extractor = PdfTextExtractor()
pdfs = sorted(settings.LOCAL_PDF_DIR.rglob("*.pdf"))
print(f"Checking {len(pdfs)} PDFs\n")

ok = fail = skipped = 0
for pdf in pdfs:
    r = extractor.extract(pdf)
    words = r["word_count"]
    split_found = len(r["qa_text"].strip()) > 0
    company = pdf.parent.name

    # pointer-letters (L&T type) aren't real transcripts — skip, don't count as fail
    if words < 2000:
        skipped += 1
        print(f"  ⊘ {company}/{pdf.name}  ({words}w — pointer-letter, skip)")
        continue

    if split_found:
        ok += 1
        cut = r["qa_text"].strip()[:70].replace("\n", " ")
        print(f"  ✅ {company}/{pdf.name}  comm={r['commentary_word_count']:,}w qa={r['qa_word_count']:,}w")
        print(f"      cut → {cut}...")
    else:
        fail += 1
        tail = r["commentary_text"].strip()[-150:].replace("\n", " ")
        print(f"  ❌ {company}/{pdf.name}  NO SPLIT ({words}w)")
        print(f"      tail → ...{tail}")

print(f"\n{'='*60}")
print(f"  ✅ split ok:      {ok}")
print(f"  ❌ split failed:  {fail}")
print(f"  ⊘ skipped:       {skipped}  (pointer-letters)")