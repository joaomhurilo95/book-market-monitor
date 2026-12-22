"""Saves each source as a table in SQLite. A new collection replaces the previous one."""
import sqlite3
from contextlib import closing

from book_monitor.settings import DATABASE_FILE, OUTPUT_FOLDER

FAILURE_COLUMNS = ("source", "item", "reason")


def save_table(table_name: str, columns: tuple, rows: list[dict]) -> None:
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    placeholders = ", ".join(f":{column}" for column in columns)
    with closing(sqlite3.connect(DATABASE_FILE)) as connection, connection:
        connection.execute(f"DROP TABLE IF EXISTS {table_name}")
        connection.execute(f"CREATE TABLE {table_name} ({', '.join(columns)})")
        connection.executemany(f"INSERT INTO {table_name} VALUES ({placeholders})", rows)


def save_failures(source: str, failures: list[dict]) -> None:
    """Replaces the failures of one source and keeps those of the others."""
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE_FILE)) as connection, connection:
        connection.execute("CREATE TABLE IF NOT EXISTS failures (source, item, reason)")
        connection.execute("DELETE FROM failures WHERE source = ?", (source,))
        connection.executemany(
            "INSERT INTO failures VALUES (?, ?, ?)",
            [(source, failure["item"], failure["reason"]) for failure in failures],
        )


def read_table(table_name: str) -> list[dict]:
    """All rows of a table, or an empty list when that source was not collected yet."""
    if not DATABASE_FILE.exists():
        return []
    with closing(sqlite3.connect(DATABASE_FILE)) as connection:
        connection.row_factory = sqlite3.Row
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table_name,)
        ).fetchone()
        return [dict(row) for row in connection.execute(f"SELECT * FROM {table_name}")] if exists else []
