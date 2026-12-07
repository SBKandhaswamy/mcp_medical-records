# Medical Records MCP Server (Python / FastMCP)

A personal MCP server that stores treatments, visits, payments and documents in SQLite and exposes
them as tools to any MCP client (Claude, VS Code, ...). Same design and the same 19 tools as the C# version.

**No authentication yet - keep it on localhost until you add it.**

## Layers

| File / folder | Responsibility |
|---|---|
| `domain.py` | SQLAlchemy entities: Treatment, Visit, Payment, MedicalDocument (money stored as integer paise) |
| `db.py` | Engine, one transactional session per tool call, SQLite foreign keys on |
| `services/` | Business rules, validation, totals, search (treatments, visits, payments, documents) |
| `schemas.py`, `mapping.py` | Typed responses (become the tool output schema) and entity -> response mapping |
| `tools/` | MCP tools: thin wrappers. Parameter descriptions and docstrings are what the AI reads |
| `server.py` | Builds the FastMCP app, `/health`, runs HTTP or stdio |

Rule: tools never contain logic; services never know about MCP.

## Setup and run

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                                                  # 22 tests
medrec-server                                           # http://127.0.0.1:5100/mcp   (health: /health)
```
Data lives in `data/records.db`. **Back this file up.**

Settings (environment variables): `MEDREC_DB_URL`, `MEDREC_CURRENCY` (INR), `MEDREC_TIMEZONE` (Asia/Kolkata),
`MEDREC_TRANSPORT` (`http` or `stdio`), `MEDREC_HOST`, `MEDREC_PORT`.

## Test without any AI (MCP Inspector)

```bash
npx @modelcontextprotocol/inspector
```
Transport "Streamable HTTP", URL `http://localhost:5100/mcp`. Try `create_treatment` -> `add_visit` ->
`add_payment` -> `get_treatment_summary`.

## Connect an AI client (local)

- **Claude Code:** `claude mcp add --transport http medical-records http://localhost:5100/mcp`
- **Claude Desktop, stdio (no server to start, Claude launches it)** in `claude_desktop_config.json`:
  ```json
  { "mcpServers": { "medical-records": {
      "command": "/full/path/to/.venv/bin/medrec-server",
      "env": { "MEDREC_TRANSPORT": "stdio", "MEDREC_DB_URL": "sqlite:////full/path/to/records.db" } } } }
  ```
- Phone/web (custom connector) needs a public HTTPS URL **and authentication** - next step.

## Docker

```bash
docker build -t medical-records-mcp .
docker run -p 8080:8080 -v medrec-data:/data medical-records-mcp     # endpoint: http://localhost:8080/mcp
```

## Example conversations

- "Create three treatments: ..." / "How much have I paid for the knee treatment and what is pending?"
- "When is my next follow-up?" / "Which follow-ups am I overdue for?"
- "Visited Dr. Ravi today, paid 1500 by UPI, next visit 2026-11-20."
- "Here is today's bill (attach photo). Extract the details and add it to the knee treatment."
- "Which medicine was prescribed in the last visit?"

## Known limits / next steps

1. Add authentication before exposing beyond localhost (FastMCP has built-in auth providers).
2. Tables are created on first run; adopt Alembic migrations when the schema changes.
3. Original files are not stored, only extracted text plus a `source` note.
4. Single currency. Search is keyword-based (SQL LIKE); add SQLite FTS5 or embeddings later.
