"""
BseClient — fetches corporate announcement metadata from BSE's API.

Responsibility: ONLY fetching raw announcement dicts for a scrip code.
Name→scrip resolution is CompanyResolver's job; filtering is
TranscriptFilter's job; downloading is PdfDownloader's job.
"""
import time
from typing import Dict, List, Optional

import requests

from config import settings
from curl_cffi import requests


class BseClient:
    def __init__(
        self,
        api_base: str = settings.BSE_API_BASE,
        headers: Dict = settings.BSE_HEADERS,
        page_size: int = settings.BSE_PAGE_SIZE,
        request_delay_sec: float = settings.BSE_REQUEST_DELAY_SEC,
        max_retries: int = 3,
    ):
        self.api_base = api_base
        self.page_size = page_size
        self.request_delay_sec = request_delay_sec
        self.max_retries = max_retries
        self.session = requests.Session(impersonate="chrome")
        self.session.headers.update(headers)

    def fetch_announcements(
        self,
        scrip_code: str,
        from_date: str,          # YYYYMMDD
        to_date: str,            # YYYYMMDD
        category: str = "Company Update",
    ) -> List[Dict]:
        """All announcements for a scrip in the window, across pages."""
        all_items: List[Dict] = []
        page = 1
        total_pages: Optional[int] = None

        while True:
            page_data = self._fetch_page(scrip_code, from_date, to_date, category, page)
            if page_data is None:
                print(f"  ! page {page} failed permanently — stopping early")
                break

            items = page_data.get("Table", [])
            all_items.extend(items)

            if total_pages is None:
                total_records = self._total_count(page_data)
                total_pages = (total_records + self.page_size - 1) // self.page_size
                print(f"  BSE reports {total_records} records → {total_pages} page(s)")
                if total_pages == 0:
                    break

            if page >= total_pages or not items:
                break

            page += 1
            time.sleep(self.request_delay_sec)

        return all_items

    def fetch_all_categories(self, scrip_code: str, from_date: str,
                             to_date: str) -> List[Dict]:
        """Fetch across every category and merge, deduped by NEWSID.
        Transcripts can be filed under Result / Board Meeting / Others,
        not just Company Update — so we open every drawer."""
        by_id: Dict[str, Dict] = {}
        for category in settings.BSE_CATEGORIES:
            items = self.fetch_announcements(scrip_code, from_date, to_date, category)
            for it in items:
                nid = it.get("NEWSID")
                if nid and nid not in by_id:
                    by_id[nid] = it
            time.sleep(self.request_delay_sec)
        print(f"  merged {len(by_id)} unique announcements across "
              f"{len(settings.BSE_CATEGORIES)} categories")
        return list(by_id.values())

    def _fetch_page(self, scrip_code, from_date, to_date, category, page) -> Optional[Dict]:
        params = {
            "pageno": page,
            "strCat": category,
            "strPrevDate": from_date,
            "strScrip": scrip_code,
            "strSearch": "P",
            "strToDate": to_date,
            "strType": "C",
            "subcategory": "-1",
        }
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.get(self.api_base, params=params, timeout=30)
                resp.raise_for_status()
                content_type = resp.headers.get("Content-Type", "")
                if "json" not in content_type.lower():
                    raise ValueError(f"Content-Type={content_type!r} (bot-block?)")
                return resp.json()
            except (requests.RequestException, ValueError) as e:
                if attempt == self.max_retries:
                    print(f"  ✗ page {page}: giving up: {e}")
                    return None
                backoff = 2 ** attempt
                print(f"  ~ page {page} attempt {attempt} failed; retry in {backoff}s")
                time.sleep(backoff)
        return None

    @staticmethod
    def _total_count(page_data: Dict) -> int:
        table1 = page_data.get("Table1", [])
        if not table1:
            return 0
        try:
            return int(table1[0].get("ROWCNT", 0))
        except (TypeError, ValueError):
            return 0


# ---------------------------------------------------------------------------
# Smoke test — the real pipeline flow in miniature:
#   watchlist name → resolver → scrip code → announcements
#
#   python -m src.scraper.bse_client
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import yaml
    from src.scraper.company_resolver import CompanyResolver

    watchlist = yaml.safe_load(settings.WATCHLIST_PATH.read_text(encoding="utf-8"))
    names = watchlist["companies"]
    print(f"Watchlist: {names}\n")

    resolver = CompanyResolver()
    client = BseClient()

    for name in names:
        company = resolver.resolve(name)
        print(f"→ {company['canonical_name']} (scrip {company['bse_scrip_code']})")
        announcements = client.fetch_announcements(
            scrip_code=company["bse_scrip_code"],
            from_date=settings.DATE_FROM,
            to_date=settings.DATE_TO,
        )
        print(f"  fetched {len(announcements)} announcements\n")
        print("  First 3 (unfiltered):")
        for i, ann in enumerate(announcements[:3], 1):
            print(f"    {i}. [{ann.get('NEWS_DT', '')[:10]}] "
                  f"{ann.get('SUBCATNAME', '')} — {ann.get('HEADLINE', '')[:65]}")