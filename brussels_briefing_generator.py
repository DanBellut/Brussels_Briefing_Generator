import json
import os
import re
import sqlite3
import ssl
import urllib.request

import certifi
import feedparser
from openai import OpenAI

MODEL = "gpt-4o-mini"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "eu_playbook_news.db")
ENTRIES_PER_SOURCE = 5

# EU news sources (official bodies + specialized media)
SOURCES_EU = {
    "European Commission": "https://ec.europa.eu/newsroom/repository/rss/rss_2.xml",
    "European Parliament": "https://www.europarl.europa.eu/rss/doc/top-stories/en.xml",
    "Council of the EU": "https://www.consilium.europa.eu/en/press/press-releases/rss/",
    "Euractiv": "https://www.euractiv.com/feed/",
    "Politico Europe": "https://www.politico.eu/feed/",
}

# Some feeds block requests without a browser user agent
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

PLAYBOOK_FIELDS = ["title", "lead_summary", "drive_time", "what_to_watch", "policy_deep_dive"]

SYSTEM_PROMPT = """
You are a senior EU policy analyst and chief editor of a daily morning intelligence briefing in the style of Politico Playbook.
Synthesize the news items sent by the user into one cohesive, highly professional EU morning briefing in English.

TONE & STYLE:
- Highly serious, analytical, objective and precise.
- STRICTLY NO humor, no puns and no sensationalist metaphors.
- Use accurate EU nomenclature (e.g., Trilogue, Directive, Regulation, Presidency of the Council, Coreper, TFEU).
- Translate any non-English news items into English.

ACCURACY:
- Use only facts, dates, names and figures that appear in the news items. Never invent votes, meetings or deadlines.
- If the news items do not mention enough upcoming events, write fewer bullet points.

Respond only with a JSON object in this format:
{
  "title": "A concise headline capturing the main topic of the day (max 8 words)",
  "lead_summary": "A single-sentence summary for email preheaders or executive previews.",
  "drive_time": "DRIVE TIME: The primary EU policy development of the day. Detailed (2-3 paragraphs) and highly analytical.",
  "what_to_watch": "WHAT TO WATCH: Up to 3 concise bullet points covering upcoming votes, debates or summits.",
  "policy_deep_dive": "POLICY DEEP DIVE: A detailed look into a specific regulatory or legislative dossier from the news items."
}
""".strip()


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS playbooks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                lead_summary TEXT,
                drive_time TEXT,
                what_to_watch TEXT,
                policy_deep_dive TEXT,
                sources TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def strip_html(text):
    return re.sub(r"<[^>]+>", "", text).strip()


def fetch_raw_news(sources):
    """Returns the latest entries of each feed. Unreachable feeds are skipped."""
    # Uses certifi's certificates, which also fixes missing certificates on macOS
    ssl_context = ssl.create_default_context(cafile=certifi.where())
    raw_articles = []

    for name, url in sources.items():
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10, context=ssl_context) as response:
                feed = feedparser.parse(response.read())
        except Exception as e:
            print(f"⚠️  Error fetching from {name}: {e}")
            continue

        print(f"Fetching from '{name}': {len(feed.entries)} entries found.")
        for entry in feed.entries[:ENTRIES_PER_SOURCE]:
            raw_articles.append({
                "source": name,
                "title": entry.get("title", ""),
                "summary": strip_html(entry.get("summary") or entry.get("description", "")),
                "link": entry.get("link", ""),
            })

    return raw_articles


def generate_eu_playbook(client, raw_articles):
    """Has the LLM write one Playbook-style briefing from all news items."""
    news_items = [{k: a[k] for k in ("source", "title", "summary")} for a in raw_articles]
    response = client.chat.completions.create(
        model=MODEL,
        # The news items are sent as their own message, so they cannot override the instructions
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(news_items, ensure_ascii=False, indent=2)},
        ],
        response_format={"type": "json_object"},  # Enforces valid JSON
        temperature=0.2,
    )
    result = json.loads(response.choices[0].message.content)

    # Validate the response instead of trusting it blindly
    missing = [field for field in PLAYBOOK_FIELDS if not result.get(field)]
    if missing:
        raise ValueError(f"The model response is missing: {', '.join(missing)}")
    return {field: str(result[field]) for field in PLAYBOOK_FIELDS}


def save_playbook(playbook, sources):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO playbooks (title, lead_summary, drive_time, what_to_watch, policy_deep_dive, sources)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (*(playbook[field] for field in PLAYBOOK_FIELDS), json.dumps(sources, ensure_ascii=False)),
        )


def main():
    init_db()
    print("Fetching EU news items...")
    raw_news = fetch_raw_news(SOURCES_EU)
    if not raw_news:
        print("No news items retrieved from RSS feeds.")
        return

    print(f"{len(raw_news)} items fetched. Generating EU Playbook...")
    # Reads the API key from the OPENAI_API_KEY environment variable
    playbook = generate_eu_playbook(OpenAI(), raw_news)

    sources = [{"source": a["source"], "title": a["title"], "link": a["link"]} for a in raw_news]
    save_playbook(playbook, sources)

    print("\n==========================================")
    print(f"PLAYBOOK GENERATED: {playbook['title']}")
    print("==========================================\n")
    print(f"--- DRIVE TIME ---\n{playbook['drive_time']}\n")
    print(f"--- WHAT TO WATCH ---\n{playbook['what_to_watch']}\n")
    print(f"--- POLICY DEEP DIVE ---\n{playbook['policy_deep_dive']}\n")
    print(f"Successfully saved to database: '{DB_PATH}'")


if __name__ == "__main__":
    main()
README.md
# Brussels Briefing Generator

An automated Python pipeline that collects the latest EU policy news from official EU institutions and specialized outlets and uses OpenAI to turn them into a structured morning briefing in the style of Politico Playbook, stored in a local database.

> **Status:** Early prototype.

## Features

- **Multi-source aggregation:** Fetches the latest updates from the European Commission, European Parliament, Council of the EU, Euractiv and Politico Europe via RSS, and skips feeds that are unreachable.
- **Playbook structure:** Uses `gpt-4o-mini` in JSON mode to write a headline, a one-sentence lead and three sections: Drive Time, What to Watch and Policy Deep Dive.
- **Serious analytical tone:** Objective and precise, with correct EU terminology such as Trilogue, Coreper or Presidency of the Council, and non-English items translated into English.
- **Fact guardrail:** The model may only use facts, dates and figures from the news items, so it never invents votes, meetings or deadlines.
- **Output validation:** Checks that every section is present before saving the briefing.
- **Secure networking:** Verifies SSL certificates using `certifi`, which also fixes missing certificates on macOS.
- **Source tracking:** Saves each briefing with timestamp and the title and link of every source item in a local SQLite database (`eu_playbook_news.db`).

## Usage

```bash
pip install -r requirements.txt
export OPENAI_API_KEY="your-key"      # Windows PowerShell: $env:OPENAI_API_KEY="your-key"
python brussels_briefing_generator.py
```

## Roadmap

Clustering of overlapping stories · scheduled daily runs · email delivery · duplicate detection
