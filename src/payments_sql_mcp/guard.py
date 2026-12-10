"""SQL guard: only a single, read-only SELECT over allow-listed tables gets through."""
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

BLOCKED = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter,
           exp.Command, exp.Pragma, exp.Attach, exp.Detach, exp.Merge, exp.TruncateTable,
           exp.Transaction, exp.Commit, exp.Rollback)


class GuardError(ValueError):
    """Raised when a query is not allowed. The message is safe to show the model."""


@dataclass
class GuardedQuery:
    sql: str
    tables: set


def check(sql: str, allowed_tables: set, max_rows: int = 200) -> GuardedQuery:
    sql = (sql or "").strip()
    if not sql:
        raise GuardError("Empty query.")
    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise GuardError(f"Could not parse SQL: {str(e).splitlines()[0]}") from None
    if len(statements) != 1:
        raise GuardError("Only one statement per call is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise GuardError("Only SELECT queries are allowed.")
    for node in tree.walk():
        if isinstance(node, BLOCKED):
            raise GuardError(f"{type(node).__name__} is not allowed in a read-only query.")

    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    tables = {t.name.lower() for t in tree.find_all(exp.Table)} - ctes
    denied = tables - {t.lower() for t in allowed_tables}
    if denied:
        raise GuardError(f"Table(s) not allowed: {', '.join(sorted(denied))}. "
                         f"Allowed: {', '.join(sorted(allowed_tables))}.")

    # Cap rows: wrap the query so an inner LIMIT larger than max_rows cannot win.
    capped = f"SELECT * FROM ({tree.sql(dialect='sqlite')}) LIMIT {int(max_rows)}"
    return GuardedQuery(sql=capped, tables=tables)
