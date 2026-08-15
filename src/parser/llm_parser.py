"""
LlmParser — sends commentary text to Groq, returns structured JSON.
Anti-hallucination: the prompt forbids inventing data; missing fields
come back empty, never guessed.
"""
import json
from typing import Dict

from groq import Groq

from config import settings


class LlmParser:
    # def __init__(self):
    #     self.client = Groq(api_key=settings.GROQ_API_KEY)
    #     self.model = settings.GROQ_MODEL

    # def parse(self, commentary_text: str, qa_text: str, moderator_lines: str = "") -> Dict:
    #     commentary = " ".join(commentary_text.split()[:4500])
    #     # analyst intros come from moderator lines (complete, never truncated)
    #     qa = moderator_lines[:4000] if moderator_lines.strip() \
    #          else " ".join(qa_text.split()[:2500])

    #     prompt = self._build_prompt(commentary, qa)
    #     resp = self.client.chat.completions.create(
    #         model=self.model,
    #         messages=[{"role": "user", "content": prompt}],
    #         temperature=0.1,
    #         max_tokens=2048,
    #         response_format={"type": "json_object"},
    #     )
    #     raw = resp.choices[0].message.content
    #     try:
    #         return json.loads(raw)
    #     except json.JSONDecodeError:
    #         return {"_error": "invalid json", "_raw": raw[:500]}

    """LlmParser — Groq or Ollama, selected by settings.LLM_PROVIDER."""
import json
import re
from typing import Dict

from config import settings


class LlmParser:
    def __init__(self):
        self.provider = getattr(settings, "LLM_PROVIDER", "groq")
        if self.provider == "ollama":
            self.model = settings.OLLAMA_MODEL
        else:
            from groq import Groq
            self.client = Groq(api_key=settings.GROQ_API_KEY)
            self.model = settings.GROQ_MODEL

    def parse(self, commentary_text: str, qa_text: str, moderator_lines: str = "") -> Dict:
        commentary = " ".join(commentary_text.split()[:4500])
        qa = " ".join(qa_text.split()[:4000])           # management answers + analyst Qs
        intros = moderator_lines[:3000] if moderator_lines.strip() else ""
        prompt = self._build_prompt(commentary, qa, intros)

        if self.provider == "ollama":
            raw = self._call_ollama(prompt)
        else:
            raw = self._call_groq(prompt)

        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            if not m:
                return {"_error": "invalid json", "_raw": raw[:500]}
            try:
                result = json.loads(m.group(0))
            except json.JSONDecodeError:
                return {"_error": "invalid json", "_raw": raw[:500]}
        return result      # no bullet cap now

    def _call_groq(self, prompt: str) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_tokens=2048,
            response_format={"type": "json_object"},
        )
        return resp.choices[0].message.content

    def _call_ollama(self, prompt: str) -> str:
        import requests
        resp = requests.post(
            f"{settings.OLLAMA_HOST}/api/generate",
            json={"model": self.model, "prompt": prompt,
                  "format": "json", "stream": False,
                  "options": {"temperature": 0.1}},
            timeout=300,
        )
        resp.raise_for_status()
        return resp.json()["response"]

    def _build_prompt(self, commentary: str, qa: str, intros: str) -> str:
        return f"""You are an equity analyst extracting structured insights from an Indian company's earnings call.

CRITICAL RULES:
- Extract ONLY what is explicitly stated. If something is not mentioned, return an empty array [] or "". NEVER invent, guess, or add facts not present.
- Return ONLY valid JSON, no preamble, no markdown.

Return this exact JSON structure:
{{
  "management": [{{"name": "...", "role": "..."}}],
  "analysts": [{{"name": "...", "firm": "...", "type": "individual|broker|PMS"}}],
  "key_updates_opening": ["..."],
  "key_updates_qa": ["..."],
  "whats_new": ["..."],
  "surprise_elements": ["..."],
  "analyst_concerns": ["..."],
  "external_factors": ["..."],
  "raw_materials": ["..."],
  "legal_issues": ["..."]
}}

Field rules:
- management: company speakers from the opening. [] if none.
- analysts: questioners in the Q&A with their firm. Classify type: "broker" (securities/capital/broking), "PMS" (asset management/AMC/investment/fund), "individual" (no firm). [] if none.
- key_updates_opening: the important points management made in their OPENING remarks (results, guidance, business updates). [] if none.
- key_updates_qa: important NEW information management revealed while ANSWERING analyst questions (details not in the opening). [] if none.
- whats_new: genuinely new things announced this quarter — new products, orders, partnerships, initiatives. [] if none.
- surprise_elements: anything unexpected or notable — big deal wins, margin surprises, guidance changes, unusual disclosures. [] if none.
- analyst_concerns: what analysts were most worried about, judged from the THEMES of their questions (e.g. margin pressure, order delays, competition). [] if none.
- external_factors: external forces management said affected the business — macro, geopolitical, regulatory, currency, demand environment. [] if none.
- raw_materials: physical inputs/commodities discussed and any pricing/supply impact mentioned. MANY COMPANIES HAVE NONE — [] then. Do not guess.
- legal_issues: litigation, regulatory, or compliance matters discussed. Usually []. Do not guess.

OPENING REMARKS (management):
{commentary}

Q&A SECTION (management answers + analyst questions):
{qa}

ANALYST INTRO LINES (for names/firms):
{intros}
"""


# ---------------------------------------------------------------------------
# Smoke test on one Zen PDF:  python -m src.parser.llm_parser
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    from src.parser.pdf_text_extractor import PdfTextExtractor

    pdf = settings.LOCAL_PDF_DIR / "ZEN-TECHNOLOGIES" / "Q1_FY27.pdf"
    sections = PdfTextExtractor().extract(pdf)
    result = LlmParser().parse(sections["commentary_text"], sections["qa_text"])

    import json as _j
    print(_j.dumps(result, indent=2, ensure_ascii=False))