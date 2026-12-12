import json
import os
import urllib.error
import urllib.request

key = os.environ.get("API_KEY")
if not key:
    raise SystemExit('No API_KEY found. Run: export API_KEY="gsk_..." in this same Terminal window.')

req = urllib.request.Request(
    "https://api.groq.com/openai/v1/chat/completions",
    data=json.dumps({
        "model": "openai/gpt-oss-20b",
        "messages": [{"role": "user", "content": "Say hello in one short sentence."}],
    }).encode(),
    headers={
        "Authorization": f"Bearer {key.strip()}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Macintosh) expense-app/1.0",
        "Accept": "application/json",
    },
)
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        print(json.load(r)["choices"][0]["message"]["content"])
except urllib.error.HTTPError as e:
    print("HTTP", e.code)
    print(e.read().decode()[:500])