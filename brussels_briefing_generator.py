import json
import os
import sqlite3
import ssl
import urllib.request
import feedparser
from openai import OpenAI

# Path Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "eu_playbook_news.db")


# Database Setup
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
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
    conn.commit()
    conn.close()


# EU News Sources (Official Bodies + Specialized Media)
SOURCES_EU = [
    "https://ec.europa.eu/newsroom/repository/rss/rss_2.xml",  # EU Commission
    "https://www.europarl.europa.eu/rss/doc/top-stories/en.xml",  # EU Parliament
    "https://www.consilium.europa.eu/en/press/press-releases/rss/",  # Council of the EU
    "https://www.euractiv.com/feed/",  # Euractiv
    "https://www.politico.eu/feed/",  # Politico EU
]


def fetch_raw_news(rss_urls):
    raw_articles = []

    # Bypass Mac SSL verification issue
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE

    headers = {
        'User-Agent': (
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
            'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
    }

    for url in rss_urls:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10, context=ssl_context) as response:
                xml_data = response.read()

            feed = feedparser.parse(xml_data)
            source_name = feed.feed.get("title", "EU Source")

            print(f"Fetching from '{source_name}': {len(feed.entries)} entries found.")

            for entry in feed.entries[:5]:
                summary = entry.get("summary", "")
                if not summary and "description" in entry:
                    summary = entry.description

                raw_articles.append({
                    "source": source_name,
                    "title": entry.title,
                    "summary": summary,
                    "link": entry.get("link", ""),
                })
        except Exception as e:
            print(f"Error fetching from {url}: {e}")

    return raw_articles


# LLM Synthesis in Serious Playbook Style
def generate_eu_playbook(raw_data_cluster):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    prompt = f"""
    You are a senior EU policy analyst and chief editor of a daily morning intelligence briefing in the style of Politico Playbook.
    Here are raw news items gathered from official EU channels and news media:

    {json.dumps(raw_data_cluster, ensure_ascii=False, indent=2)}

    TASK:
    Synthesize these items into a cohesive, highly professional EU morning briefing.

    TONE & STYLE:
    - Highly serious, analytical, objective, and precise.
    - STRICTLY NO humor, no puns, and no sensationalist tabloid metaphors.
    - Use accurate EU nomenclature (e.g., Trilogue, Directive, Regulation, Presidency of the Council, Coreper, TFEU).

    OUTPUT STRUCTURE (JSON Format):
    Format the response strictly according to the following JSON schema:
    {{
      "title": "A concise headline capturing the main topic of the day (max 8 words)",
      "lead_summary": "A single-sentence summary for email preheaders or executive previews.",
      "drive_time": "DRIVE TIME: The primary EU policy development of the day. Detailed (2-3 paragraphs) and highly analytical.",
      "what_to_watch": "WHAT TO WATCH: 3 concise bullet points covering key upcoming votes, debates, or summits.",
      "policy_deep_dive": "POLICY DEEP DIVE: A detailed look into a specific regulatory or legislative dossier from the news items."
    }}
    """

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )

    result = json.loads(response.choices[0].message.content)
    return result


# Save Generated Playbook to SQLite Database
def save_playbook(playbook_data, sources):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO playbooks (title, lead_summary, drive_time, what_to_watch, policy_deep_dive, sources)
        VALUES (?, ?, ?, ?, ?, ?)
    """,
        (
            playbook_data["title"],
            playbook_data["lead_summary"],
            playbook_data["drive_time"],
            playbook_data["what_to_watch"],
            playbook_data["policy_deep_dive"],
            json.dumps(sources, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()


# Execution Flow
if __name__ == "__main__":
    init_db()
    print("Fetching EU news items...")
    raw_news = fetch_raw_news(SOURCES_EU)

    if raw_news:
        print(f"{len(raw_news)} items fetched. Generating EU Playbook...")
        playbook = generate_eu_playbook(raw_news)

        sources_list = list(set([item["source"] for item in raw_news]))
        save_playbook(playbook, sources_list)

        print("\n==========================================")
        print(f"PLAYBOOK GENERATED: {playbook['title']}")
        print("==========================================\n")
        print(f"--- DRIVE TIME ---\n{playbook['drive_time']}\n")
        print(f"--- WHAT TO WATCH ---\n{playbook['what_to_watch']}\n")
        print(f"--- POLICY DEEP DIVE ---\n{playbook['policy_deep_dive']}\n")
        print(f"Successfully saved to database: '{DB_PATH}'")
    else:
        print("No news items retrieved from RSS feeds.")
