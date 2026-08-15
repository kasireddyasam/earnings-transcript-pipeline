"""
StructuralParser — extractions that need NO LLM, just patterns.

Produces (per transcript):
  keyword_counts        {"margin": 15, "order book": 12, ...}   ← Jigar #1
  management            [{"name":..., "designation":...}]        ← Jigar #4 (partly)
  qa_participants       [{"name":..., "firm":...}]               ← Jigar #4 (partly)
  qa_participant_count  int
  estimated_duration_min int                                     ← Jigar #5
"""
import re
from typing import Dict, List

import yaml

from config import settings


class StructuralParser:

    def __init__(self):
        kw = yaml.safe_load(settings.KEYWORDS_PATH.read_text(encoding="utf-8"))
        self.keywords: List[str] = kw["keywords"]
        self.vocabulary_version: str = kw["vocabulary_version"]

    # ------------------------------------------------------------------ #
    def parse(self, sections: Dict) -> Dict:
        """sections = output of PdfTextExtractor.extract()"""
        full = sections["full_text"]
        return {
            "keyword_counts": self._count_keywords(full),
            "vocabulary_version": self.vocabulary_version,
            "management": self._find_management(full),
            "qa_participants": self._find_qa_participants(sections["qa_text"]),
            "estimated_duration_min": round(sections["word_count"] / 150),
        } | {
            "qa_participant_count": 0  # filled two lines below
        }

    # ------------------------------------------------------------------ #
    def _count_keywords(self, text: str) -> Dict[str, int]:
        """Case-insensitive whole-phrase counts. Only keywords with count>=1
        are kept (absence is implied)."""
        lower = text.lower()
        counts = {}
        for kw in self.keywords:
            # \b = word boundary: 'eps' must be the word 'eps',
            # not the middle of 'deeps'
            n = len(re.findall(rf"\b{re.escape(kw.lower())}\b", lower))
            if n > 0:
                counts[kw] = n
        return counts

    # ------------------------------------------------------------------ #
    def _find_management(self, text: str) -> List[Dict]:
        """
        Title page block looks like:
          Management: Mr. Ashok Atluri – Chairman & Managing Director – ...
                      Mr. Hari Haran Chalat – Chief Financial Officer – ...
        Strategy: find 'Management:' then read 'Name – Designation' pairs
        from the following ~800 characters.
        """
        m = re.search(r"Management\s*:(.{0,800})", text[:5000],
                      re.IGNORECASE | re.DOTALL)
        if not m:
            return []
        block = m.group(1)

        people = []
        # 'Mr./Ms. <Name> – <Designation> –'   (dash can be – or -)
        for pm in re.finditer(
                r"(?:Mr|Ms|Mrs|Dr)\.?\s+([A-Z][A-Za-z.\s]+?)\s*[–-]\s*([A-Za-z&,\s]+?)\s*[–-]",
                block):
            name = pm.group(1).strip()
            desig = pm.group(2).strip()
            if name and desig and len(name) < 50:
                people.append({"name": name, "designation": desig})
        return people

    # ------------------------------------------------------------------ #
    def _find_qa_participants(self, qa_text: str) -> List[Dict]:
        """
        Moderator introduces each questioner (phrasing varies by quarter):
          'first question is from Jai Chauhan from Trinetra'
          'next question from Pawan Punjabi of Viansh Ventures'
          'We have Ashith Koti of Almondz Global'
        Capture name + firm from all variants, dedupe by name.
        """
        patterns = [
            r"question (?:is |now )?(?:comes? )?from\s+([A-Z][A-Za-z\s.]+?)\s+(?:of|from)\s+([A-Z][A-Za-z&.\s]+?)[.,\n]",
            r"[Ww]e have\s+([A-Z][A-Za-z\s.]+?)\s+(?:of|from)\s+([A-Z][A-Za-z&.\s]+?)[.,\n]",
        ]
        seen = {}
        for pat in patterns:
            for m in re.finditer(pat, qa_text):
                name = m.group(1).strip()
                firm = m.group(2).strip()
                # skip obvious junk captures
                if name.lower() in ("the", "our") or len(name) > 40:
                    continue
                if name not in seen:
                    seen[name] = {"name": name, "firm": firm}
        return list(seen.values())


# ---------------------------------------------------------------------------
# Smoke test — parse all 5 Zen PDFs.
#   python -m src.parser.structural_parser
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    from src.parser.pdf_text_extractor import PdfTextExtractor

    extractor = PdfTextExtractor()
    parser = StructuralParser()
    pdf_dir = settings.LOCAL_PDF_DIR / "ZEN-TECHNOLOGIES"

    for pdf_path in sorted(pdf_dir.glob("*.pdf")):
        sections = extractor.extract(pdf_path)
        r = parser.parse(sections)
        r["qa_participant_count"] = len(r["qa_participants"])

        print(f"\n{'='*70}\n{pdf_path.name}   (~{r['estimated_duration_min']} min estimated)")
        top = sorted(r["keyword_counts"].items(), key=lambda x: -x[1])[:8]
        print(f"  top keywords: {top}")
        print(f"  management ({len(r['management'])}):")
        for p in r["management"]:
            print(f"    - {p['name']} — {p['designation']}")
        print(f"  Q&A participants ({r['qa_participant_count']}):")
        for p in r["qa_participants"]:
            print(f"    - {p['name']} ({p['firm']})")