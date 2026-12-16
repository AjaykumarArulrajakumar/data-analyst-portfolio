# AI Revenue Root-Cause Assistant (n8n, DuckDB, Gemini)

Weekly revenue root-cause assistant built on the real UCI Online Retail dataset (541,909 rows, UK online retailer, Dec 2010 to Dec 2011).

- Data: data/online_retail_uci.csv is not stored here (45 MB). Download the UCI "Online Retail" dataset (archive.ics.uci.edu, dataset 352) and save it there.
- sql/weekly_facts.sql and prep_weekly_facts.py: DuckDB builds data/weekly_facts.json (53 weeks).
- n8n/rca_assistant_workflow.json: 19-node n8n workflow (import into n8n). Tested on n8n 2.50.9.
- n8n/rca_assistant_easy_run.json: the same workflow with the weekly facts built in, so it runs in n8n with no files or database.
- n8n/rca_engine.js: finds weeks that moved 25% or more vs a 4-week baseline and ranks causes.
- results/: report, run log, timeline chart, and the AI-branch fallback test.

Result: 49 weeks checked, 16 flagged, 12 traced to a specific cause.
The Gemini step is built but was tested without an API key, so every note used the rule-based fallback. Add a free Gemini key in n8n credentials (Header Auth, x-goog-api-key) to turn it on.
