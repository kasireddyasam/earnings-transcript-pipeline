"""
Inspect raw extracted text from any downloaded PDF.
    python -m tools.inspect_pdf_text TATA-CONSULTANCY-SERVICES head
    python -m tools.inspect_pdf_text LARSEN-TOUBRO all
    python -m tools.inspect_pdf_text TATA-CONSULTANCY-SERVICES qa
"""
import sys
from config import settings
from src.parser.pdf_text_extractor import PdfTextExtractor

folder = sys.argv[1] if len(sys.argv) > 1 else "ZEN-TECHNOLOGIES"
part = sys.argv[2] if len(sys.argv) > 2 else "head"

# find the (one) pdf in that folder
folder_path = settings.LOCAL_PDF_DIR / folder
pdfs = list(folder_path.glob("*.pdf"))
if not pdfs:
    raise SystemExit(f"No PDF in {folder_path}")
pdf_path = pdfs[0]
print(f"=== {pdf_path.name} — {part} ===\n")

sections = PdfTextExtractor().extract(pdf_path)
if part == "head":
    print(sections["full_text"][:3000])
elif part == "all":
    print(sections["full_text"])
elif part == "commentary":
    print(sections["commentary_text"])
elif part == "qa":
    # search for where Q&A likely starts even if our split failed
    txt = sections["full_text"].lower()
    for kw in ("q&a", "question", "first question"):
        i = txt.find(kw)
        if i > 0:
            print(f"[found '{kw}' at char {i}]\n")
            print(sections["full_text"][i:i+1500])
            break