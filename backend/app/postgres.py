"""PostgreSQL persistence for hosted deployments; SQLite remains the Docker default."""
import re
import sqlite3
from contextlib import contextmanager


class Row(dict):
    def __getitem__(self, key):
        return tuple(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


class Result:
    def __init__(self, cursor):
        self.rowcount = cursor.rowcount
        self.rows = [Row(row) for row in cursor.fetchall()] if cursor.description else []
        self.position = 0

    def fetchone(self):
        if self.position >= len(self.rows):
            return None
        row = self.rows[self.position]
        self.position += 1
        return row

    def fetchall(self):
        rows = self.rows[self.position:]
        self.position = len(self.rows)
        return rows

    def __iter__(self):
        return iter(self.fetchall())


def translate(statement):
    """Translate the store's fixed SQL statements, never user-supplied SQL."""
    query = statement.strip()
    if query.startswith("PRAGMA"):
        return "SELECT 1"
    if query == "BEGIN IMMEDIATE":
        # Owner enrollment must be serialized across cloud instances.
        return "LOCK TABLE accounts IN EXCLUSIVE MODE"
    if query.startswith("CREATE"):
        query = re.sub(r"\bREAL\b", "DOUBLE PRECISION", query)
    if "INSERT OR IGNORE INTO" in query:
        query = query.replace("INSERT OR IGNORE INTO", "INSERT INTO") + " ON CONFLICT DO NOTHING"
    query = query.replace("json_extract(response, '$.event.simulated') = 1", "(response::jsonb #>> '{event,simulated}') = 'true'")
    query = query.replace("json_extract(response, '$.pending.simulated') = 1", "(response::jsonb #>> '{pending,simulated}') = 'true'")
    query = query.replace("json_extract(pending, '$._created_at')", "(pending::jsonb ->> '_created_at')")
    return query.replace("?", "%s")


class Database:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement, parameters=None):
        import psycopg
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(translate(statement), tuple(int(value) if isinstance(value, bool) else value for value in parameters) if parameters is not None else None)
                return Result(cursor)
        except psycopg.IntegrityError as exc:
            # Existing account validation handles this portable exception.
            raise sqlite3.IntegrityError("Database integrity constraint failed.") from exc

    def executescript(self, statements):
        # PostgreSQL IF NOT EXISTS DDL also needs serialization during simultaneous cold starts.
        self.connection.execute("SELECT pg_advisory_xact_lock(707068155011)")
        for statement in statements.split(";"):
            if statement.strip():
                self.execute(statement)


@contextmanager
def connect(url, schema="public"):
    import psycopg
    from psycopg import sql
    from psycopg.rows import dict_row
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", schema):
        raise ValueError("Invalid DATABASE_SCHEMA.")
    with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as connection:
        if schema != "public":
            connection.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
        connection.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        yield Database(connection)
