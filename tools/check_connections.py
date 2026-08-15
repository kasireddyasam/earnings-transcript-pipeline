"""
Connection smoke test — verifies all external services before any real work.
Run:  python -m tools.check_connections
"""
from config import settings

results = {}

# --- 1. MongoDB ---
try:
    from src.storage.mongo_store import get_store
    store = get_store()
    results["MongoDB"] = f"✅ connected — db '{store.db.name}'"
except Exception as e:
    results["MongoDB"] = f"❌ {e}"

# --- 2. AWS S3 ---
try:
    import boto3
    s3 = boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    )
    s3.list_objects_v2(Bucket=settings.S3_BUCKET_NAME, MaxKeys=1)
    results["AWS S3"] = f"✅ connected — bucket '{settings.S3_BUCKET_NAME}'"
except Exception as e:
    results["AWS S3"] = f"❌ {e}"

# --- 3. Groq (primary LLM) ---
try:
    from groq import Groq
    groq_client = Groq(api_key=settings.GROQ_API_KEY)
    resp = groq_client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": "Reply with exactly: OK"}],
        max_tokens=5,
    )
    results["Groq"] = f"✅ responded '{resp.choices[0].message.content.strip()}'"
except Exception as e:
    results["Groq"] = f"❌ {e}"

# --- 4. Gemini (fallback LLM) ---
try:
    from google import genai
    gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
    resp = gemini_client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents="Reply with exactly: OK",
    )
    results["Gemini"] = f"✅ responded '{resp.text.strip()}'"
except Exception as e:
    results["Gemini"] = f"❌ {e}"

# --- Report ---
print("\n" + "=" * 55)
for service, status in results.items():
    print(f"  {service:10} {status}")
print("=" * 55)

failed = [s for s, r in results.items() if r.startswith("❌")]
print(f"\n{'✅ All connections working.' if not failed else f'❌ Fix: {failed}'}")