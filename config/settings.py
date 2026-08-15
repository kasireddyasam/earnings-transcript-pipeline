"""
Central configuration — the ONLY file that reads .env or defines URLs,
paths, and model names. Every other module imports from here.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Project root = folder containing config/, src/, scripts/
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load .env into environment variables
load_dotenv(PROJECT_ROOT / ".env")

# ---------------------------------------------------------------------------
# Secrets — os.environ[...] (not .get) so a missing key crashes at startup
# with a clear KeyError instead of failing mysteriously mid-pipeline.
# ---------------------------------------------------------------------------
MONGODB_URI = os.environ["MONGODB_URI"]
AWS_ACCESS_KEY_ID = os.environ["AWS_ACCESS_KEY_ID"]
AWS_SECRET_ACCESS_KEY = os.environ["AWS_SECRET_ACCESS_KEY"]
AWS_REGION = os.environ["AWS_REGION"]
S3_BUCKET_NAME = os.environ["S3_BUCKET_NAME"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

# ---------------------------------------------------------------------------
# Scrape scope — 12-month window (Jigar's directive)
# ---------------------------------------------------------------------------
DATE_FROM = "20250801"   # YYYYMMDD
DATE_TO = "20260731"

# Watchlist: the file listing which companies to scrape (names, exact)
WATCHLIST_PATH = PROJECT_ROOT / "config" / "watchlist.yaml"

# ---------------------------------------------------------------------------
# BSE endpoints + anti-bot headers (validated in Postman)
# ---------------------------------------------------------------------------
BSE_API_BASE = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
BSE_PDF_BASE = "https://www.bseindia.com/xml-data/corpfiling/AttachLive"
BSE_PDF_BASE_HIS = "https://www.bseindia.com/xml-data/corpfiling/AttachHis"
BSE_SCRIP_MASTER_URL = (
    "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w"
    "?Group=&Scripcode=&industry=&segment=Equity&status=Active"
)
BSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
    "Referer": "https://www.bseindia.com/",
    "Origin": "https://www.bseindia.com",
    "Accept": "*/*",
}
BSE_PAGE_SIZE = 50
BSE_REQUEST_DELAY_SEC = 1.5
BSE_CATEGORIES = ["Company Update", "Result", "Board Meeting", "Others", "AGM/EGM"]

# ---------------------------------------------------------------------------
# MongoDB
# ---------------------------------------------------------------------------
MONGO_DB_NAME = "transcripts_db"

# ---------------------------------------------------------------------------
# S3
# ---------------------------------------------------------------------------
S3_PDF_PREFIX = "pdfs"           # s3://bucket/pdfs/<SLUG>/<date_quarter>/transcript.pdf

# ---------------------------------------------------------------------------
# Local scratch
# ---------------------------------------------------------------------------
LOCAL_PDF_DIR = PROJECT_ROOT / "data" / "pdfs"

# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------
GROQ_MODEL = "llama-3.3-70b-versatile"
GEMINI_MODEL = "gemini-3-flash"
LLM_TEMPERATURE = 0.1            # low = deterministic extraction
LLM_MAX_TOKENS = 2048

# ---------------------------------------------------------------------------
# Keywords (Jigar-editable) — loaded from YAML so he can change without code
# ---------------------------------------------------------------------------
KEYWORDS_PATH = PROJECT_ROOT / "config" / "keywords.yaml"

# --- LLM provider: "groq" or "ollama" ---
LLM_PROVIDER = "ollama"          # switch to "groq" when your quota resets
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2:latest"        # or "qwen2.5:7b" / "llama3.1:8b" if you pull one

LLM_PROVIDER = "groq"