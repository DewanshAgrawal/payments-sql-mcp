# payments-sql-mcp

An MCP server that lets Claude (or any MCP client) answer questions about card payments by querying a SQL database, **without being able to change it**.

Ask "Which merchant categories had the highest fraud rate last quarter?" and the model looks up the schema, writes the SQL, and gets back a capped result set. Every query passes through three layers of protection first.

## Why

Giving an LLM a database connection is the fastest way to answer ad-hoc business questions, and the fastest way to lose data if a prompt goes wrong. This server treats every model-written query as untrusted:

| Layer | What it stops |
|---|---|
| **Parser-based SQL guard** (`guard.py`, sqlglot) | Anything but a single `SELECT`: no `INSERT/UPDATE/DELETE/DROP/PRAGMA/ATTACH`, no stacked statements hidden behind comments, no tables outside the allow-list (including via CTEs and joins) |
| **Read-only connection** | SQLite opened with `mode=ro` and `query_only=ON`, so a write fails even if the guard were bypassed |
| **Row cap and timeout** | Results capped (default 200 rows, with a `truncated` flag) and long-running queries stopped (default 3 s) |

An `audit_log` table exists in the demo database but is deliberately left off the allow-list, to show that the model can't see tables it wasn't given.

## Tools

| Tool | Purpose |
|---|---|
| `list_tables()` | Tables the model may query |
| `describe_table(table)` | Column names, types and primary keys |
| `run_query(sql)` | One guarded `SELECT`; returns columns, rows and `truncated` |

## Quick start

```bash
pip install -e ".[dev]"
python scripts/make_demo_db.py     # synthetic data: 300 merchants, 2,000 cards, 20,000 transactions
pytest                             # 21 tests: guard bypass attempts, read-only connection, timeout, tool registration
```

Add it to Claude Code:

```bash
claude mcp add payments-sql -- python -m payments_sql_mcp.server
```

Or to Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "payments-sql": {
      "command": "python",
      "args": ["-m", "payments_sql_mcp.server"],
      "env": { "PAYMENTS_DB": "/absolute/path/to/data/payments_demo.db" }
    }
  }
}
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `PAYMENTS_DB` | `data/payments_demo.db` | SQLite file to serve |
| `MAX_ROWS` | `200` | Row cap per query |
| `QUERY_TIMEOUT_S` | `3` | Seconds before a query is stopped |

## Demo data

`scripts/make_demo_db.py` generates fully synthetic data with a fixed seed: merchants with MCC codes and categories, card products, and AED transactions with channel, approval status and a ~1.2% fraud flag (skewed toward e-commerce). No real card or customer data is used.

## Next steps

- Swap SQLite for Postgres or Snowflake behind the same guard, using a read-only role
- Column-level masking for sensitive fields
- Query logging for audit
