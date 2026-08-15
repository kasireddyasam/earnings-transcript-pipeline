"""
Load BSE's scrip master (all active equity listings) into Mongo.

Run once at setup, then re-run weekly/whenever to pick up new listings:
    python -m scripts.load_companies

Idempotent: uses upserts keyed on bse_scrip_code — re-running updates
existing docs instead of duplicating them.
"""
import re
from datetime import datetime, timezone

import requests
from pymongo import UpdateOne

from config import settings
from src.storage.mongo_store import get_store


def normalize_name(s: str) -> str:
    """
    Lowercase, strip corporate suffixes + punctuation.
    'Zen Technologies Ltd' -> 'zen technologies'
    Stored in Mongo at load time (Decision 2) so lookups are indexed.
    """
    s = s.lower().strip()
    s = re.sub(r"\b(ltd|limited|pvt|private)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def make_slug(name: str) -> str:
    """'Zen Technologies Ltd' -> 'ZEN-TECHNOLOGIES' (S3/folder-safe)."""
    s = re.sub(r"\b(ltd|limited|pvt|private)\b\.?", "", name, flags=re.IGNORECASE)
    s = re.sub(r"[^A-Za-z0-9 ]", "", s).strip()
    s = re.sub(r"\s+", "-", s)
    return s.upper()


def download_scrip_master() -> list[dict]:
    """Fetch the raw list from BSE. Returns list of raw row dicts."""
    print(f"Downloading scrip master from BSE...")
    resp = requests.get(
        settings.BSE_SCRIP_MASTER_URL,
        headers=settings.BSE_HEADERS,
        timeout=60,
    )
    resp.raise_for_status()

    content_type = resp.headers.get("Content-Type", "")
    if "json" not in content_type.lower():
        raise RuntimeError(
            f"Expected JSON, got Content-Type={content_type!r} — "
            "BSE may be bot-blocking this endpoint. Paste this error to debug."
        )

    rows = resp.json()
    print(f"  received {len(rows)} rows")

    # Show one raw row so we can verify field names against reality.
    # BSE's field names here are assumed from observation (SCRIP_CD,
    # Scrip_Name, INDUSTRY, ISIN_NUMBER) — if the sample looks different,
    # we adjust the mapping below.
    if rows:
        print(f"\n  sample raw row (verify field names):\n  {rows[0]}\n")

    return rows


def to_company_doc(row: dict, loaded_at: datetime) -> dict | None:
    """Map one raw BSE row -> our company document. None if unusable."""
    scrip_code = str(row.get("SCRIP_CD", "")).strip()
    name = (row.get("Scrip_Name") or "").strip()
    if not scrip_code or not name:
        return None
    return {
        "bse_scrip_code": scrip_code,
        "canonical_name": name,
        "name_normalized": normalize_name(name),
        "slug": make_slug(name),
        "industry": (row.get("INDUSTRY") or "").strip() or None,
        "isin": (row.get("ISIN_NUMBER") or "").strip() or None,
        "loaded_at": loaded_at,
    }


def main():
    rows = download_scrip_master()
    loaded_at = datetime.now(timezone.utc)

    docs = []
    skipped = 0
    for row in rows:
        doc = to_company_doc(row, loaded_at)
        if doc is None:
            skipped += 1
            continue
        docs.append(doc)

    print(f"Mapped {len(docs)} companies ({skipped} rows skipped — missing code/name)")

    # Bulk upsert: one round trip instead of 5000. Keyed on bse_scrip_code,
    # which has a unique index (created by MongoStore.ensure_indexes).
    ops = [
        UpdateOne(
            {"bse_scrip_code": d["bse_scrip_code"]},
            {"$set": d},
            upsert=True,
        )
        for d in docs
    ]

    store = get_store()
    result = store.companies.bulk_write(ops, ordered=False)
    print(f"\nMongo result:")
    print(f"  inserted (new):   {result.upserted_count}")
    print(f"  updated (existing): {result.modified_count}")
    print(f"  total in collection: {store.companies.count_documents({})}")

    # Sanity check: can we find our Phase 1 company?
    zen = store.companies.find_one({"name_normalized": "zen technologies"})
    if zen:
        print(f"\n✅ Sanity check — found: {zen['canonical_name']} "
              f"(scrip {zen['bse_scrip_code']}, slug {zen['slug']})")
    else:
        print("\n⚠ Sanity check: 'zen technologies' not found by exact "
              "normalized name — paste the sample raw row above and we'll "
              "check what BSE actually calls it.")


if __name__ == "__main__":
    main()