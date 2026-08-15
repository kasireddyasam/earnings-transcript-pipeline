"""
MongoStore — single place for MongoDB connections and collection access.

Every module that needs Mongo imports this. Nobody else builds
connection strings or knows about certifi/TLS details.

Collections used by the app:
  companies    — BSE scrip master (loaded by scripts/load_companies.py)
  transcripts  — one doc per earnings call transcript (pipeline output)
"""
"""
MongoStore — single place for MongoDB connections and collection access.
"""
from typing import Optional

import certifi
from pymongo import MongoClient, ASCENDING
from pymongo.server_api import ServerApi

from config import settings


class MongoStore:
    def __init__(self, uri: str = settings.MONGODB_URI,
                 db_name: str = settings.MONGO_DB_NAME):
        self.client = MongoClient(
            uri,
            server_api=ServerApi("1"),
            tls=True,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=30000,
        )
        self.client.admin.command("ping")
        self.db = self.client[db_name]

    @property
    def companies(self):
        return self.db["companies"]

    @property
    def transcripts(self):
        return self.db["transcripts"]

    def ensure_indexes(self) -> None:
        self.companies.create_index([("bse_scrip_code", ASCENDING)], unique=True)
        self.companies.create_index([("name_normalized", ASCENDING)])
        self.transcripts.create_index([("source.bse_news_id", ASCENDING)], unique=True)
        self.transcripts.create_index(
            [("company.bse_scrip_code", ASCENDING), ("call_date", ASCENDING)])

    def save_transcript(self, doc: dict) -> None:
        """Insert or update one transcript, keyed on bse_news_id (upsert)."""
        self.transcripts.update_one(
            {"source.bse_news_id": doc["source"]["bse_news_id"]},
            {"$set": doc},
            upsert=True,
        )

    def get_transcripts_for_company(self, scrip_code: str) -> list:
        """All transcripts for a company, oldest to newest."""
        cursor = self.transcripts.find(
            {"company.bse_scrip_code": scrip_code}
        ).sort("call_date", 1)
        docs = list(cursor)
        for d in docs:
            d.pop("_id", None)
        return docs

    def has_transcript(self, bse_news_id: str) -> bool:
        return self.transcripts.count_documents(
            {"source.bse_news_id": bse_news_id}, limit=1
        ) > 0
    
    def is_company_processed(self, scrip_code: str) -> bool:
        return self.db["company_status"].count_documents(
            {"bse_scrip_code": scrip_code}, limit=1
        ) > 0

    def get_analysis(self, scrip_code: str) -> dict:
        doc = self.db["analyses"].find_one({"bse_scrip_code": scrip_code})
        if doc:
            doc.pop("_id", None)
        return doc or {}

    def close(self) -> None:
        self.client.close()


_store: Optional[MongoStore] = None


def get_store() -> MongoStore:
    global _store
    if _store is None:
        _store = MongoStore()
        _store.ensure_indexes()
    return _store