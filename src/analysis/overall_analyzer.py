"""
OverallAnalyzer — reads all stored per-quarter bullets for a company and
produces one cross-quarter narrative. Computed in the pipeline, stored in Mongo.
"""
import json
from datetime import datetime, timezone
from typing import Dict, List

from groq import Groq

from config import settings
from src.storage.mongo_store import get_store


class OverallAnalyzer:
    def __init__(self):
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL
        self.store = get_store()

    def analyze_and_store(self, scrip_code: str) -> Dict:
        transcripts = self.store.get_transcripts_for_company(scrip_code)
        if not transcripts:
            return {}

        # Build a compact per-quarter bullet digest (cheap on tokens)
        digest = self._build_digest(transcripts)
        narrative = self._call_llm(transcripts[0]["company"]["canonical_name"], digest)

        doc = {
            "bse_scrip_code": scrip_code,
            "canonical_name": transcripts[0]["company"]["canonical_name"],
            "quarters_covered": [f"{t['quarter']} {t['fiscal_year']}" for t in transcripts],
            "analysis": narrative,
            "llm_model": self.model,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.store.db["analyses"].update_one(
            {"bse_scrip_code": scrip_code}, {"$set": doc}, upsert=True)
        return doc

    def _build_digest(self, transcripts: List[Dict]) -> str:
        lines = []
        for t in transcripts:            # already oldest→newest
            lines.append(f"\n{t['quarter']} {t['fiscal_year']} ({t['call_date']}):")
            for b in t["llm"].get("summary_bullets", []):
                lines.append(f"  - {b}")
        return "\n".join(lines)

    def _call_llm(self, company_name: str, digest: str) -> str:
        prompt = f"""You are an equity analyst reviewing {company_name}'s earnings calls across several quarters.

Below are the key points management made each quarter, oldest to newest.

Write a concise cross-quarter analysis (250-350 words) covering:
- How the business has evolved (revenue, margins, order book, demand trends)
- What management promised in earlier quarters vs what actually happened later (delivered / delayed / dropped)
- Recurring themes and any shift in tone or strategy
- Emerging risks or opportunities

RULES:
- Base your analysis ONLY on the points below. Do NOT invent numbers, events, or facts not present.
- If the data is insufficient for a point, say so briefly rather than guessing.
- Write in clear prose paragraphs, not bullet points.

QUARTERLY KEY POINTS:
{digest}
"""
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=1024,
        )
        return resp.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# Smoke test:  python -m src.analysis.overall_analyzer
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    result = OverallAnalyzer().analyze_and_store("533339")
    print(f"Company: {result.get('canonical_name')}")
    print(f"Quarters: {result.get('quarters_covered')}\n")
    print(result.get("analysis", "(none)"))