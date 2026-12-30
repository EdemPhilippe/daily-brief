import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parent.parent
BRIEFINGS_PATH = ROOT / "data" / "briefings.json"
SYLLABUS_PATH = ROOT / "data" / "syllabus.json"

def load_json(path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default

def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def extract_json(text: str) -> dict:
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    raw = match.group(1) if match else text.strip()
    start, end = raw.find("{"), raw.rfind("}")
    return json.loads(raw[start:end + 1])

def main():
    now = datetime.now(timezone.utc)
    today_iso = now.strftime("%Y-%m-%d")
    today_label = now.strftime("%a, %b %d, %Y")

    briefings = load_json(BRIEFINGS_PATH, [])
    if any(b.get("date") == today_iso for b in briefings):
        print(f"Brief for {today_iso} already exists. Skipping.")
        return

    syllabus = load_json(SYLLABUS_PATH, {})
    econ_mod = syllabus["econ_module"]
    law_act = syllabus["law_act"]
    law_mod = syllabus["law_module"]

    prompt = f"""
You are generating the daily Ghana & Global Energy, Finance, and Legal Briefing for {today_label} ({today_iso}).
Use Google Search to fetch the latest verified market data, oil prices, gold prices, USD/GHS rate, Ghana macro/finance news, mining, VASP, tax updates, and one verified Ghanaian court decision.

Return ONLY valid JSON (no prose outside JSON) matching this exact schema:
{{
  "date": "{today_iso}",
  "label": "{today_label}",
  "kpis": [
    {{ "label": "Brent Crude", "value": "...", "note": "...", "cls": "up|down|" }},
    {{ "label": "WTI Crude", "value": "...", "note": "...", "cls": "up|down|" }},
    {{ "label": "Gold (XAU/USD)", "value": "...", "note": "...", "cls": "up|down|" }},
    {{ "label": "USD / GHS", "value": "...", "note": "...", "cls": "up|down|" }},
    {{ "label": "T-Bill / MPR", "value": "...", "note": "...", "cls": "" }},
    {{ "label": "Key Highlight", "value": "...", "note": "...", "cls": "" }}
  ],
  "sections": [
    {{ "id": "energy", "tag": "Global Energy", "title": "...", "html": "<ul><li>...</li></ul>" }},
    {{ "id": "macro", "tag": "Ghana Macro", "title": "...", "html": "<ul><li>...</li></ul>" }},
    {{ "id": "sector", "tag": "Sectors", "title": "Mining, VASP & Tax Updates", "html": "<ul><li>...</li></ul>" }},
    {{ "id": "case", "tag": "Case Law", "title": "Verified Ghanaian Case Title", "html": "<p>...</p><div class='callout'>...</div>" }},
    {{ "id": "econ", "tag": "Econ 101 • M{econ_mod}", "title": "...", "html": "<p>...</p>" }},
    {{ "id": "law", "tag": "{law_act} • M{law_mod}", "title": "...", "html": "<ul><li>...</li></ul>" }}
  ]
}}
Rules:
- Never fabricate court citations; only cite a real verified Ghanaian case.
- Keep html concise, scannable, and mobile-friendly.
- For Economics 101 Module {econ_mod}, cover central bank or governmental operations linked to today's news.
- For Law, cover {law_act} Module {law_mod}.
"""

    client = genai.Client()
    model_id = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    response = client.models.generate_content(
        model=model_id,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())]
        ),
    )

    new_brief = extract_json(response.text)
    briefings.insert(0, new_brief)
    save_json(BRIEFINGS_PATH, briefings)

    syllabus["econ_module"] = econ_mod + 1
    syllabus["law_module"] = law_mod + 1
    for t in syllabus.get("tracks", []):
        if t["name"] == "Econ 101":
            t["done"] += 1
            t["total"] += 1
    save_json(SYLLABUS_PATH, syllabus)
    print(f"Generated and saved brief for {today_iso}.")

if __name__ == "__main__":
    main()
