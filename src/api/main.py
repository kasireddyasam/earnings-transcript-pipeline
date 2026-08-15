"""
FastAPI backend — serves the transcript grid from MongoDB.
Run:  uvicorn src.api.main:app --reload
Then open http://localhost:8000
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.storage.mongo_store import get_store
from src.scraper.company_resolver import CompanyResolver, CompanyNotFoundError
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Earnings Transcript Pipeline")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite dev server
        "http://localhost:3000",   # fallback
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).parent / "static"
store = get_store()
resolver = CompanyResolver()


@app.get("/api/companies/search")
def search_companies(q: str):
    """Type-ahead: find companies by name fragment (from Mongo companies)."""
    import re
    q_norm = q.lower().strip()
    cursor = store.companies.find(
        {"name_normalized": {"$regex": re.escape(q_norm)}}
    ).limit(10)
    return [{"scrip": c["bse_scrip_code"], "name": c["canonical_name"]}
            for c in cursor]


@app.get("/api/companies/{scrip}/grid")
def get_grid(scrip: str):
    """All stored quarters for a company (the grid data)."""
    transcripts = store.get_transcripts_for_company(scrip)
    if not transcripts:
        raise HTTPException(404, f"No data stored for scrip {scrip}")
    company = transcripts[0]["company"]
    return {
        "company": company,
        "quarters": [
            {
                "quarter": t["quarter"],
                "fiscal_year": t["fiscal_year"],
                "call_date": t["call_date"],
                "duration_min": t["structural"]["duration_min"],
                "duration_is_estimated": t["structural"]["duration_is_estimated"],
                "keyword_counts": t["structural"]["keyword_counts"],
                "management": t["llm"].get("management", []),
                "analysts": t["llm"].get("analysts", []),
                "summary_bullets": t["llm"].get("summary_bullets", []),
                "raw_materials": t["llm"].get("raw_materials", []),
                "legal_issues": t["llm"].get("legal_issues", []),
                "pdf_s3_key": t["source"]["pdf_s3_key"],
            }
            for t in transcripts
        ],
    }


@app.get("/api/companies/{scrip}/analysis")
def get_analysis(scrip: str):
    """The cross-quarter overall analysis."""
    doc = store.get_analysis(scrip)
    if not doc:
        return {"analysis": "", "quarters_covered": []}
    return {"analysis": doc.get("analysis", ""),
            "quarters_covered": doc.get("quarters_covered", [])}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")