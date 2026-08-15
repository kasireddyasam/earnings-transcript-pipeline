"""
PdfTextExtractor — PDF file → text, split into sections.

Sections we produce:
  full_text        everything (for keyword counts)
  commentary_text  start of call → beginning of Q&A (management's speech)
  qa_text          Q&A session → end
Plus verification data read from the PDF itself:
  pdf_quarter      e.g. ('Q1','FY27')  from the title page
  pdf_call_date    e.g. '2026-07-27'   from the cover letter

The PDF is the source of truth — metadata from BSE can be vague (we saw
call_date fall back to filing date). Here we correct it.
"""
import re
from pathlib import Path
from typing import Dict, Optional, Tuple

import fitz  # PyMuPDF

MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"], start=1)}


class PdfTextExtractor:

    # Moderator's standard announcement that Q&A is starting
    QA_MARKERS = [
        r"we will now begin (?:with )?the question[\s-]*and[\s-]*answer",
        r"will now (?:open|begin) the (?:floor|call|line)s? for question",
        r"first question (?:is )?(?:comes )?from the line of",
        r"take (?:our|the) first question from",
        r"we get into question and answers",
    ]

    def extract(self, pdf_path: Path) -> Dict:
        doc = fitz.open(pdf_path)
        pages = [page.get_text() for page in doc]
        page_count = len(pages)
        doc.close()

        full_text = "\n".join(pages)
        commentary_text, qa_text = self._split_at_qa(full_text)

        return {
            "full_text": full_text,
            "commentary_text": commentary_text,
            "qa_text": qa_text,
            "moderator_lines": self.extract_moderator_lines(full_text),
            "page_count": page_count,
            "word_count": len(full_text.split()),
            "commentary_word_count": len(commentary_text.split()),
            "qa_word_count": len(qa_text.split()),
            "pdf_quarter": self._find_quarter(full_text),
            "pdf_call_date": self._find_call_date(full_text),
        }

    # ------------------------------------------------------------------ #
    
    def _split_at_qa(self, text: str):
        """Split into (commentary, qa) at the earliest Q&A-start anchor.
        If no anchor matches, everything is commentary and qa is empty —
        the caller can flag this via qa_text being blank."""
        best_idx = None
        for pattern in self.QA_MARKERS:
            # allow newlines/extra spaces between tokens in the original text
            flexible = pattern.replace(" ", r"\s+")
            m = re.search(flexible, text, re.IGNORECASE)
            if m and (best_idx is None or m.start() < best_idx):
                best_idx = m.start()
        if best_idx is not None:
            return text[:best_idx], text[best_idx:]
        return text, ""
        
    def extract_moderator_lines(self, full_text: str) -> str:
        """All moderator turns (they introduce every analyst). Tiny + complete
        so we never truncate. Falls back to intro-line regex if no moderator."""
        import re
        lines = []
        for m in re.finditer(
                r"(?:^|\n)\s*Moderator\s*:?\s*(.+?)(?=\n\s*[A-Z][a-zA-Z. ]{1,40}:|\Z)",
                full_text, re.DOTALL):
            txt = " ".join(m.group(1).split())
            if txt:
                lines.append(txt)
        result = "\n".join(lines)
        if not result.strip():                       # no-moderator fallback
            intros = re.findall(
                r"(?:question (?:is |comes )?from|first question from|we have)[^.\n]{0,120}",
                full_text, re.IGNORECASE)
            result = "\n".join(intros)
        return result
    # ------------------------------------------------------------------ #
    @staticmethod
    def _find_quarter(text: str) -> Optional[Tuple[str, str]]:
        """Title page says e.g. 'Q1 FY2027 Earnings Conference Call'."""
        m = re.search(r"Q([1-4])\s*FY\s*(?:20)?(\d{2})", text[:3000])
        if m:
            return f"Q{m.group(1)}", f"FY{m.group(2)}"
        return None

    @staticmethod
    def _find_call_date(text: str) -> Optional[str]:
        """Cover letter says e.g. 'Conference Call held on July 27, 2026'."""
        m = re.search(
            r"held on\s+(\w+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})",
            text[:3000], re.IGNORECASE)
        if m:
            month = MONTHS.get(m.group(1).lower())
            if month:
                return f"{m.group(3)}-{month:02d}-{int(m.group(2)):02d}"
        return None


# ---------------------------------------------------------------------------
# Smoke test — extract all 5 local Zen PDFs and report.
#   python -m src.parser.pdf_text_extractor
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    from config import settings

    pdf_dir = settings.LOCAL_PDF_DIR / "ZEN-TECHNOLOGIES"
    extractor = PdfTextExtractor()

    for pdf_path in sorted(pdf_dir.glob("*.pdf")):
        r = extractor.extract(pdf_path)
        print(f"\n{pdf_path.name}")
        print(f"  pages={r['page_count']}  words={r['word_count']:,}  "
              f"commentary={r['commentary_word_count']:,}w  qa={r['qa_word_count']:,}w")
        print(f"  PDF says: quarter={r['pdf_quarter']}  call_date={r['pdf_call_date']}")
        print(f"  commentary starts: {r['commentary_text'][:80]!r}")
        print(f"  qa starts:         {r['qa_text'][:80]!r}")