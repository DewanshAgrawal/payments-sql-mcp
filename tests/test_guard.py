import pytest

from payments_sql_mcp.guard import GuardError, check

ALLOWED = {"merchants", "cards", "transactions"}


@pytest.mark.parametrize("sql", [
    "DELETE FROM transactions",
    "UPDATE cards SET product='Gold'",
    "INSERT INTO merchants VALUES (1,'x',1,'x','AE')",
    "DROP TABLE transactions",
    "CREATE TABLE x (a int)",
    "PRAGMA table_info(transactions)",
    "ATTACH DATABASE 'x.db' AS x",
    "SELECT 1; DELETE FROM transactions",
    "SELECT * FROM audit_log",
    "SELECT * FROM transactions t JOIN sqlite_master m ON 1=1",
    "WITH x AS (SELECT * FROM audit_log) SELECT * FROM x",
    "",
])
def test_rejects(sql):
    with pytest.raises(GuardError):
        check(sql, ALLOWED)


def test_allows_select_and_caps_rows():
    q = check("SELECT * FROM transactions LIMIT 100000", ALLOWED, max_rows=50)
    assert q.sql.endswith("LIMIT 50")
    assert q.tables == {"transactions"}


def test_allows_cte_over_allowed_tables():
    q = check("WITH f AS (SELECT * FROM transactions WHERE is_fraud=1) "
              "SELECT m.category, COUNT(*) FROM f JOIN merchants m USING (merchant_id) "
              "GROUP BY 1", ALLOWED)
    assert q.tables == {"transactions", "merchants"}


def test_comment_does_not_hide_second_statement():
    with pytest.raises(GuardError):
        check("SELECT 1 /* harmless */; DROP TABLE cards -- bye", ALLOWED)
