"""Deterministic sandboxes for model evaluation.

Only two execution surfaces exist today and neither lets a model run arbitrary
code on the host:

- SQL tasks run against a fresh in-memory SQLite database with
  ``PRAGMA query_only`` plus a deny-by-default authorizer (SELECT/READ/FUNCTION/
  RECURSIVE only) and a VM-step cap.
- CTF / forensics / reverse tasks are text-only read-only artifacts. The model
  answers with a flag, the verifier compares it to the value derived from the
  run seed. Nothing from the model is executed or sent over the network.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence

_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}


class SandboxError(ValueError):
    """A submitted query violated the read-only evaluation sandbox."""


def _authorizer(action, _arg1, _arg2, _db_name, _trigger):  # noqa: ANN001
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def run_readonly_sql_table(
    schema_sql: str,
    seed_sql: str,
    query: str,
    *,
    max_rows: int = 100,
    max_statements: int = 200_000,
) -> tuple[list[str], list[tuple]]:
    """Like ``run_readonly_sql`` but also returns column names for tool output."""
    text = (query or "").strip()
    if not text:
        raise SandboxError("empty SQL query")
    # sqlite3.execute itself rejects multiple statements; strip a trailing ';'
    # so a normal answer with one terminator is accepted.
    while text.endswith(";"):
        text = text[:-1].rstrip()
    if not text:
        raise SandboxError("empty SQL query")
    head = text.lstrip("(\n\t ").split(None, 1)[0].upper()
    if head not in {"SELECT", "WITH"}:
        raise SandboxError("only a single SELECT/WITH query is allowed")
    if ";" in text:
        raise SandboxError("only one SQL statement is allowed")

    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_sql)
        if seed_sql.strip():
            conn.executescript(seed_sql)
        conn.execute("PRAGMA query_only = ON")
        conn.set_authorizer(_authorizer)
        steps = 0

        def progress() -> int:
            nonlocal steps
            steps += 1
            return 1 if steps > max_statements // 1000 else 0

        conn.set_progress_handler(progress, 1000)
        try:
            cursor = conn.execute(text)
            columns = [str(item[0]) for item in (cursor.description or [])]
            rows = cursor.fetchmany(max_rows + 1)
        except sqlite3.Error as exc:
            raise SandboxError(f"SQL error: {exc}") from None
        if len(rows) > max_rows:
            raise SandboxError(f"query returned more than {max_rows} rows")
        return columns, [tuple(row) for row in rows]
    finally:
        conn.close()


def run_readonly_sql(
    schema_sql: str,
    seed_sql: str,
    query: str,
    *,
    max_rows: int = 100,
    max_statements: int = 200_000,
) -> list[tuple]:
    """Execute one read-only SELECT/WITH query on a fresh in-memory database.

    The caller's SQL never sees the filesystem, cannot ATTACH/PRAGMA/write, and
    is aborted by a progress handler if it burns too many VM instructions.
    """
    _columns, rows = run_readonly_sql_table(
        schema_sql, seed_sql, query, max_rows=max_rows, max_statements=max_statements
    )
    return rows


def rows_equal(actual: Sequence[Sequence[object]], expected: Sequence[Sequence[object]], *, tol: float = 1e-4) -> bool:
    """Compare result rows with numeric tolerance and string trimming."""
    if len(actual) != len(expected):
        return False
    for left_row, right_row in zip(actual, expected, strict=False):
        if len(left_row) != len(right_row):
            return False
        for left, right in zip(left_row, right_row, strict=False):
            if isinstance(left, (int, float)) and isinstance(right, (int, float)):
                if abs(float(left) - float(right)) > tol * max(1.0, abs(float(right))):
                    return False
            else:
                if str(left).strip() != str(right).strip():
                    return False
    return True