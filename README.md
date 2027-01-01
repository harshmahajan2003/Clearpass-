# Aruba ClearPass L3 Copilot

Local, version-aware **Hybrid RAG + L3 Troubleshooting Assistant** designed for Aruba ClearPass presales POCs and implementation debugging.

## Quick Start (Windows PowerShell)

```powershell
cd e:\Clearpass
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Optional: edit .env and add GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY
python -m src.ingest
streamlit run app.py
```

## What Works Out of the Box

- **No API Key Needed to Start:** Hybrid local search (BM25 + TF-IDF with Reciprocal Rank Fusion), Log Sanitizer, Field Notes saving, and Doc Upload work 100% offline.
- **Upgrade to Full L3 AI Reasoning:** Add a `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or local `OLLAMA_MODEL` in `.env` (or in the app sidebar) for step-by-step cited answers and **screenshot debugging** (Gemini / OpenAI / Anthropic).
- **True Dense + Keyword Hybrid Search:** Automatically activates vector embeddings when a Gemini or OpenAI API key is present.

## Folder Structure

- `knowledge_base/official_docs/<6.11|6.12|6.14>/` — Drop official HPE Aruba Networking TechDocs PDFs, HTML, or Markdown files here.
- `knowledge_base/runbooks/` — Starter L3 runbooks (deployment, troubleshooting ladder, ports matrix, common POC errors).
- `knowledge_base/field_notes/` — Your own solved client POC issues (auto-saved from the UI!).
- `data/` — Local SQLite hybrid index (generated automatically, git-ignored).
- `src/` — Ingestion, chunking, sanitizer, hybrid store, URL fetcher, L3 engine, and field notes helpers.

## Useful CLI Commands

```powershell
# Index all docs inside knowledge_base/
python -m src.ingest

# Full clean rebuild of the index
python -m src.ingest --rebuild

# Fetch a public HPE Aruba TechDocs page safely into knowledge_base/official_docs/<version>/
python -m src.fetch_docs --url "https://arubanetworking.hpe.com/techdocs/..." --version 6.12

# Run smoke tests
python -m tests.smoke_test
```

## Security & Legal Notes

- **Never paste real client passwords or shared secrets** into any cloud LLM. Use the built-in **Log Sanitizer** tab (auto-enabled on chat/log uploads).
- For **strict no-cloud NDA clients**, set `LLM_PROVIDER=ollama` in `.env` for 100% offline usage.
- Only ingest **public TechDocs** or PDFs you are authorized to store locally. Do **not** run automated scrapers against login-walled HPE Support Portal (NSP/ASP) pages.
