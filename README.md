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
