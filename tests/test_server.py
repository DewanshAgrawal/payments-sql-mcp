import sqlite3

import pytest

from payments_sql_mcp import server
from payments_sql_mcp.guard import GuardError


def test_list_and_describe():
    assert server.list_tables() == ["cards", "merchants", "transactions"]
    cols = {c["name"] for c in server.describe_table("transactions")}
    assert {"amount_aed", "is_fraud", "merchant_id"} <= cols
    with pytest.raises(GuardError):
        server.describe_table("audit_log")


def test_fraud_rate_by_channel():
    res = server.run_query(
        "SELECT channel, ROUND(100.0*AVG(is_fraud),2) AS fraud_pct, COUNT(*) AS n "
        "FROM transactions GROUP BY channel ORDER BY fraud_pct DESC")
    assert res["columns"] == ["channel", "fraud_pct", "n"]
    assert res["rows"][0][0] == "ecom"          # ecom carries the most fraud in the demo data
    assert not res["truncated"]


def test_truncation_flag():
    res = server.run_query("SELECT tx_id FROM transactions")
    assert res["truncated"] and len(res["rows"]) == server.MAX_ROWS


def test_connection_is_read_only_even_without_guard():
    con = server._connect()
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM transactions")


def test_long_query_is_stopped(monkeypatch):
    monkeypatch.setattr(server, "TIMEOUT_S", 0.05)
    with pytest.raises(GuardError, match="too long"):
        server.run_query("SELECT COUNT(*) FROM transactions a, transactions b, transactions c")


async def test_tools_registered_over_mcp():
    names = {t.name for t in await server.server.list_tools()}
    assert names == {"list_tables", "describe_table", "run_query"}
