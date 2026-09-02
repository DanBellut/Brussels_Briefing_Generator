An automated Python project that collects real-time news about European Union policy from official EU bodies and leading specialized outlets and rewrites them into structured, highly analytical morning briefings in the classic Politico Playbook style using OpenAI.
Instead of reading through dozens of different EU portals and newsletters, this tool automatically pulls raw articles, merges overlapping coverage, translates foreign text, and outputs executive-ready intelligence briefings directly into a database.

Features
Multi-Source Aggregation: Automatically fetches real-time updates from official EU institutions and specialized media (European Commission, European Parliament, Council of the EU, Euractiv, Politico EU).
AI Synthesis: Uses OpenAI (gpt-4o-mini) with structured JSON responses to merge complex regulatory topics into a single, cohesive briefing.
Playbook Journalistic Style: Applies a strictly serious, objective tone—structuring reports into Drive Time, What to Watch, and Policy Deep Dive sections using precise institutional EU nomenclature.
Database Storage: Saves processed briefings, metadata, and source attributions into a local SQLite database (eu_playbook_news.db).
Robust Networking: Built with custom headers and SSL context handling to prevent feed blocking and handle Mac environment certificate checks cleanly.

Tech Stack
Language: Python 3.10+
Parsing: feedparser
AI Processing: OpenAI API (gpt-4o-mini)
Database: SQLite3
