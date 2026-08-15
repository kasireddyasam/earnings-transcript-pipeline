"""
TranscriptFilter — from raw announcements, keep only earnings call
transcripts, and work out which quarter each belongs to.

Rules for "is this a transcript?":
  1. attachment is a PDF
  2. subcategory is "Analyst / Investor Meet"
  3. text mentions "transcript"
  4. headline is not about the recording/presentation instead

Quarter detection (most reliable first):
  1. explicit "Q1 FY2027" style text in the announcement
  2. "quarter ended June 30, 2026" style text
  3. fallback: corrected month math (call month → PREVIOUS quarter)
"""
import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple


class TranscriptFilter:

    SUBCATEGORY = "Analyst / Investor Meet"
    MONTHS = {m.lower(): i for i, m in enumerate(
        ["January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"], start=1)}

    # ------------------------------------------------------------------ #
    def filter(self, announcements: List[Dict]) -> List[Dict]:
        """Return only transcripts, each enriched with _call_date, _quarter,
        _fiscal_year. Deduped (one per call date), newest first."""
        found = []
        for ann in announcements:
            if not self._is_transcript(ann):
                continue
            call_date = self._extract_call_date(ann)
            quarter, fy = self._extract_quarter(ann, call_date)
            ann["_call_date"] = call_date
            ann["_quarter"] = quarter
            ann["_fiscal_year"] = fy
            found.append(ann)

        return self._dedupe(found)

    # ------------------------------------------------------------------ #
    def _is_transcript(self, ann: Dict) -> bool:
        # 1. Must have a PDF attachment
        if not ann.get("ATTACHMENTNAME", "").lower().endswith(".pdf"):
            return False

        text = self._text(ann).lower()
        subcat = ann.get("SUBCATNAME", "").lower()

        has_transcript = "transcript" in text or "transcript" in subcat

        is_earnings = (
            "conference call" in text
            or "earnings call" in text
            or "earnings conference" in text
            or "earnings call transcript" in subcat       # TCS style
            or "analyst / investor meet" in subcat        # Zen style
        )
        if not (has_transcript and is_earnings):
            return False

        # 3. Exclude the audio-recording / presentation filings that also
        #    mention these words but aren't the transcript itself.
        headline = (ann.get("HEADLINE", "") + " " + ann.get("NEWSSUB", "")).lower()
        for bad in ("recording", "audio", "presentation"):
            if bad in headline and "transcript" not in headline:
                return False

        return True

    # ------------------------------------------------------------------ #
    def _extract_call_date(self, ann: Dict) -> Optional[str]:
        """'held on July 27, 2026' -> '2026-07-27'. Fallback: filing date."""
        text = self._text(ann)
        m = re.search(r"held (?:on|today on)?\s*(\w+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})",
                      text, re.IGNORECASE)
        if m:
            month = self.MONTHS.get(m.group(1).lower())
            if month:
                return f"{m.group(3)}-{month:02d}-{int(m.group(2)):02d}"

        news_dt = ann.get("NEWS_DT", "")
        return news_dt[:10] if news_dt else None

    # ------------------------------------------------------------------ #
    def _extract_quarter(self, ann: Dict, call_date: Optional[str]) -> Tuple:
        text = self._text(ann)

        # 1) Explicit "Q1 FY2027" / "Q1FY27"
        m = re.search(r"Q([1-4])\s*FY\s*(?:20)?(\d{2})", text, re.IGNORECASE)
        if m:
            return f"Q{m.group(1)}", f"FY{m.group(2)}"

        # 2) "quarter ended June 30, 2026" / "quarter ended 30th June 2026"
        m = re.search(r"quarter (?:and \w+ )?ended\s+(?:(\d{1,2})(?:st|nd|rd|th)?\s+)?(\w+)"
                      r"[,\s]+(\d{4})", text, re.IGNORECASE)
        if m:
            month = self.MONTHS.get(m.group(2).lower())
            year = int(m.group(3))
            if month in (6, 9, 12, 3):
                q = {6: "Q1", 9: "Q2", 12: "Q3", 3: "Q4"}[month]
                fy = year + 1 if month != 3 else year        # FY = year quarter-cycle ENDS
                return q, f"FY{str(fy)[-2:]}"

        # 3) Fallback: corrected month math — call discusses the PREVIOUS quarter
        if call_date:
            dt = datetime.strptime(call_date, "%Y-%m-%d")
            month, year = dt.month, dt.year
            if month in (1, 2, 3):    return "Q3", f"FY{str(year)[-2:]}"
            if month in (4, 5, 6):    return "Q4", f"FY{str(year)[-2:]}"
            if month in (7, 8, 9):    return "Q1", f"FY{str(year + 1)[-2:]}"
            return "Q2", f"FY{str(year + 1)[-2:]}"           # Oct–Dec

        return None, None

    # ------------------------------------------------------------------ #
    @staticmethod
    def _text(ann: Dict) -> str:
        return " ".join([ann.get("HEADLINE", ""), ann.get("NEWSSUB", ""),
                         ann.get("MORE", "")])

    @staticmethod
    def _dedupe(transcripts: List[Dict]) -> List[Dict]:
        """One transcript per call date (keep latest filing). Newest first."""
        by_date: Dict[str, Dict] = {}
        for t in transcripts:
            key = t.get("_call_date") or t.get("NEWSID", "")
            if key not in by_date or t.get("NEWS_DT", "") > by_date[key].get("NEWS_DT", ""):
                by_date[key] = t
        return sorted(by_date.values(), key=lambda t: t.get("_call_date") or "",
                      reverse=True)


# ---------------------------------------------------------------------------
# Smoke test:  python -m src.scraper.transcript_filter
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import yaml
    from config import settings
    from src.scraper.company_resolver import CompanyResolver
    from src.scraper.bse_client import BseClient

    names = yaml.safe_load(settings.WATCHLIST_PATH.read_text(encoding="utf-8"))["companies"]
    company = CompanyResolver().resolve(names[0])
    print(f"→ {company['canonical_name']}\n")

    announcements = BseClient().fetch_announcements(
        company["bse_scrip_code"], settings.DATE_FROM, settings.DATE_TO)

    transcripts = TranscriptFilter().filter(announcements)
    print(f"\n{len(announcements)} announcements → {len(transcripts)} transcripts\n")
    for i, t in enumerate(transcripts, 1):
        print(f"  {i}. call {t['_call_date']}   {t['_quarter']} {t['_fiscal_year']}   "
              f"{t['ATTACHMENTNAME']}")
        print(f"     {t.get('HEADLINE', '')[:75]}")