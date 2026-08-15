"""
Browse companies loaded in Mongo.

Usage:
    python -m tools.list_companies                 # count + first 20
    python -m tools.list_companies zen             # search by name fragment
    python -m tools.list_companies --all           # dump everything (~5000 lines)
"""
import re
import sys

from src.storage.mongo_store import get_store


def main():
    companies = get_store().companies
    total = companies.count_documents({})
    print(f"Total companies in Mongo: {total}\n")

    args = sys.argv[1:]

    if args and args[0] == "--all":
        cursor = companies.find({}).sort("canonical_name", 1)
        limit_note = ""
    elif args:
        # Search: case-insensitive substring on the normalized name
        query = " ".join(args).lower().strip()
        cursor = companies.find(
            {"name_normalized": {"$regex": re.escape(query)}}
        ).sort("canonical_name", 1)
        limit_note = f" matching {query!r}"
    else:
        cursor = companies.find({}).sort("canonical_name", 1).limit(20)
        limit_note = " (first 20 — pass a search term or --all for more)"

    rows = list(cursor)
    print(f"Showing {len(rows)} companies{limit_note}:\n")
    print(f"  {'SCRIP':8} {'SYMBOL':12} NAME")
    print(f"  {'-'*8} {'-'*12} {'-'*40}")
    for doc in rows:
        print(f"  {doc['bse_scrip_code']:8} "
              f"{(doc.get('isin') or '')[:12]:12} "
              f"{doc['canonical_name']}")


if __name__ == "__main__":
    main()