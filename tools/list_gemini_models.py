# tools/list_gemini_models.py
"""List Gemini models available to this API key."""
from google import genai
from config import settings

client = genai.Client(api_key=settings.GEMINI_API_KEY)
print("Models available to your key:\n")
for m in client.models.list():
    name = m.name.replace("models/", "")
    print(f"  {name}")