import os
from dotenv import load_dotenv

load_dotenv()

for name in ["SUPABASE_URL", "SUPABASE_KEY", "GEMINI_API_KEY"]:
    print(name, "OK" if os.getenv(name) else "MISSING")

print("credentials.json", "OK" if os.path.exists("credentials.json") else "MISSING")