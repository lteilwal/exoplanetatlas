# Exoplanet Atlas

A scientific exoplanet catalog: NASA Exoplanet Archive data pipeline, PostgreSQL database, FastAPI REST API,
React/Vite frontend, and an AI assistant that answers questions about a selected planet.

```
NASA TAP -> python -m src fetch -> cleaned CSV -> python -m src load -> PostgreSQL -> REST API -> React UI
                                                                              \-> MCP server -> LLM (Ollama or cloud)
```

## Setup

Requires Python 3.11+, PostgreSQL and Node 20+. Run everything from the repository root.

```
python -m venv venv && venv\Scripts\activate      # Windows; use source venv/bin/activate elsewhere
pip install -e ".[dev]"
copy .env.example .env                             # then edit DATABASE_URL and the LLM_* settings
cd frontend && npm install
```

## Commands

| Command | What it does |
|---|---|
| `python -m src fetch [--limit N] [--from-raw]` | Download from NASA, clean, write `data/` CSVs, metadata and `data_dictionary.json` |
| `python -m src load [--csv PATH] [--reset]` | Upsert the cleaned CSV into the database by name (`--reset` drops all tables first) |
| `python -m src serve [--host H] [--port P] [--reload]` | REST API at http://127.0.0.1:8000 (docs at `/docs`) |
| `python -m src mcp` | MCP server over stdio (the AI service starts it automatically) |
| `cd frontend && npm run dev` | UI at http://localhost:3000 (proxies `/api` to port 8000) |
| `pytest` | Test suite (uses in-memory SQLite, never your database) |

## AI assistant

`LLM_PROVIDER` in `.env` selects the model backend:

- `cloud` (default): any OpenAI-compatible chat API, Groq by default. Set `LLM_API_KEY` and `LLM_MODEL`.
- `ollama`: local model, default `qwen3:8b` (`ollama pull qwen3:8b`, then keep Ollama running).
  Optional: `OLLAMA_MODEL`, `OLLAMA_HOST`, `OLLAMA_NUM_CTX`.

## Layout

```
src/fields.py        single field table (NASA column, entity, DB attribute, dtype, unit, description)
src/pipeline/        NASA client, cleaning/derivation, orchestration
src/database/        models, connection, catalog queries, ingestion
src/schemas.py       response models; src/api.py: REST routes; src/main.py: app
src/ai/              service (orchestration), providers/ (ollama, openai_compatible), mcp/ (client, server)
frontend/src/        React app (pages, components, api.ts, types.ts, format.ts)
```
