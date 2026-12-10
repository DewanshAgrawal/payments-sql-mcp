"""Read-only SQL MCP server over a card-payments database.

Defence in depth:
  1. guard.check() parses the SQL and allows one SELECT over allow-listed tables.
  2. The database is opened read-only (SQLite URI mode=ro) with query_only on.
  3. A progress handler aborts queries that run too long.
"""
import os
import sqlite3
import time
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from .guard import GuardError, check

DB_PATH = Path(os.environ.get("PAYMENTS_DB", Path(__file__).resolve().parents[2] / "data" / "payments_demo.db"))
ALLOWED_TABLES = {"merchants", "cards", "transactions"}   # audit_log is deliberately hidden
MAX_ROWS = int(os.environ.get("MAX_ROWS", "200"))
TIMEOUT_S = float(os.environ.get("QUERY_TIMEOUT_S", "3"))

server = MCPServer(
    name="payments-sql",
    instructions=(
        "Answer questions about card payments by querying a read-only SQLite database. "
        "Call list_tables and describe_table before writing SQL. Only SELECT is allowed; "
        f"results are capped at {MAX_ROWS} rows, so aggregate in SQL instead of fetching raw rows."
    ),
)


def _connect() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"{DB_PATH} not found. Run: python scripts/make_demo_db.py")
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    con.execute("PRAGMA query_only = ON")
    deadline = time.monotonic() + TIMEOUT_S
    con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    return con


@server.tool()
def list_tables() -> list[str]:
    """List the tables you are allowed to query."""
    return sorted(ALLOWED_TABLES)


@server.tool()
def describe_table(table: str) -> list[dict]:
    """Columns of one table: name, type, and whether it is a primary key."""
    if table.lower() not in ALLOWED_TABLES:
        raise GuardError(f"Unknown table {table!r}. Allowed: {', '.join(sorted(ALLOWED_TABLES))}.")
    with _connect() as con:
        rows = con.execute(f'PRAGMA table_info("{table.lower()}")').fetchall()
    return [{"name": r[1], "type": r[2], "primary_key": bool(r[5])} for r in rows]


@server.tool()
def run_query(sql: str) -> dict:
    """Run one read-only SELECT. Returns columns, rows and whether rows were truncated."""
    q = check(sql, ALLOWED_TABLES, max_rows=MAX_ROWS + 1)
    try:
        with _connect() as con:
            cur = con.execute(q.sql)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
    except sqlite3.OperationalError as e:
        msg = "Query took too long and was stopped." if "interrupted" in str(e) else f"SQLite error: {e}"
        raise GuardError(msg) from None
    truncated = len(rows) > MAX_ROWS
    return {"columns": cols, "rows": [list(r) for r in rows[:MAX_ROWS]], "truncated": truncated}


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
