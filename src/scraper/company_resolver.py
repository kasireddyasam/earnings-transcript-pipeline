"""
CompanyResolver — company name -> full company record, from Mongo.

    resolver = CompanyResolver()
    company = resolver.resolve("Zen Technologies")
    # -> {"bse_scrip_code": "533339", "canonical_name": "ZEN Technologies Ltd",
    #     "slug": "ZEN-TECHNOLOGIES", ...}

Matching (simple, per current scope — exact names expected):
  1. exact match on name_normalized          (indexed query)
  2. prefix match, accepted only if unique   (small forgiveness for 'Zen Tech')
  3. otherwise -> CompanyNotFoundError with suggestions

Also accepts a raw scrip code ("533339") directly.
"""
import re
from typing import Dict, List

from src.storage.mongo_store import get_store


class CompanyNotFoundError(Exception):
    def __init__(self, query: str, suggestions: List[str]):
        self.query = query
        self.suggestions = suggestions
        msg = f"No company found matching {query!r}."
        if suggestions:
            msg += f" Close names in DB: {', '.join(suggestions[:5])}"
        super().__init__(msg)


def normalize_name(s: str) -> str:
    """Must be IDENTICAL to the normalizer in load_companies.py —
    both sides of the comparison must be normalized the same way."""
    s = s.lower().strip()
    s = re.sub(r"\b(ltd|limited|pvt|private)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


class CompanyResolver:
    def __init__(self):
        self.companies = get_store().companies

    def resolve(self, query: str) -> Dict:
        q = query.strip()

        # Scrip code directly? (all digits)
        if q.isdigit():
            doc = self.companies.find_one({"bse_scrip_code": q})
            if doc:
                return self._clean(doc)
            raise CompanyNotFoundError(q, [])

        q_norm = normalize_name(q)

        # 1. Exact normalized match — uses the name_normalized index
        doc = self.companies.find_one({"name_normalized": q_norm})
        if doc:
            return self._clean(doc)

        # 2. Prefix match — accept only if exactly one company matches
        prefix_matches = list(
            self.companies.find(
                {"name_normalized": {"$regex": f"^{re.escape(q_norm)}"}}
            ).limit(5)
        )
        if len(prefix_matches) == 1:
            return self._clean(prefix_matches[0])

        # Not found (or ambiguous prefix) — error with whatever is closest
        suggestions = [d["canonical_name"] for d in prefix_matches]
        if not suggestions:
            # last resort: substring, just to fill the error message helpfully
            sub = self.companies.find(
                {"name_normalized": {"$regex": re.escape(q_norm)}}
            ).limit(5)
            suggestions = [d["canonical_name"] for d in sub]
        raise CompanyNotFoundError(query, suggestions)

    @staticmethod
    def _clean(doc: Dict) -> Dict:
        """Drop Mongo's _id so the record is plain JSON-serializable data."""
        doc.pop("_id", None)
        return doc


# ---------------------------------------------------------------------------
# Smoke test:
#   python -m src.scraper.company_resolver "Zen Technologies"
#   python -m src.scraper.company_resolver "Zen Tech"
#   python -m src.scraper.company_resolver "533339"
#   python -m src.scraper.company_resolver "Nonsense Company"
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    query = " ".join(sys.argv[1:]) or "Zen Technologies"
    print(f"Resolving: {query!r}\n")
    try:
        company = CompanyResolver().resolve(query)
        for k, v in company.items():
            print(f"  {k:18} {v}")
    except CompanyNotFoundError as e:
        print(f"✗ {e}")