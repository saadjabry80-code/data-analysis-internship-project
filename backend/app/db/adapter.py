"""Thin database adapter so services run identical, parameterised SQL on
PostgreSQL (through SQLAlchemy) and SQLite (sqlite3, used by tests / local mode).

All SQL uses ``:name`` placeholders, which both drivers understand. Values are
always bound, never interpolated, so user input cannot alter a statement.
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator, Protocol, Sequence

import pandas as pd

SCHEMA_SQLITE = Path(__file__).with_name("schema_sqlite.sql")


class Database(Protocol):
    dialect: str

    def execute(self, sql: str, params: dict | None = None) -> None: ...
    def executemany(self, sql: str, rows: Sequence[dict]) -> None: ...
    def fetchall(self, sql: str, params: dict | None = None) -> list[dict]: ...
    def fetchone(self, sql: str, params: dict | None = None) -> dict | None: ...
    def scalar(self, sql: str, params: dict | None = None) -> Any: ...
    def read_df(self, sql: str, params: dict | None = None) -> pd.DataFrame: ...
    def transaction(self) -> Any: ...


class SqliteDatabase:
    dialect = "sqlite"

    def __init__(self, path: str = ":memory:", create_schema: bool = True):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL") if path != ":memory:" else None
        self._depth = 0
        self._lock = threading.RLock()  # one shared connection: serialise access across threads
        if create_schema:
            self.conn.executescript(SCHEMA_SQLITE.read_text())

    @contextmanager
    def transaction(self) -> Iterator["SqliteDatabase"]:
        with self._lock:
            yield from self._transaction()

    def _transaction(self) -> Iterator["SqliteDatabase"]:
        outer = self._depth == 0
        if outer:
            self.conn.execute("BEGIN")
        self._depth += 1
        try:
            yield self
            self._depth -= 1
            if outer:
                self.conn.execute("COMMIT")
        except BaseException:
            self._depth -= 1
            if outer:
                self.conn.execute("ROLLBACK")
            raise

    def execute(self, sql, params=None):
        with self._lock:
            self.conn.execute(sql, _sqlite_params(params or {}))

    def executemany(self, sql, rows):
        if rows:
            with self._lock:
                self.conn.executemany(sql, [_sqlite_params(r) for r in rows])

    def fetchall(self, sql, params=None):
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, _sqlite_params(params or {})).fetchall()]

    def fetchone(self, sql, params=None):
        with self._lock:
            rows = self.conn.execute(sql, _sqlite_params(params or {})).fetchall()
        return dict(rows[0]) if rows else None

    def scalar(self, sql, params=None):
        with self._lock:
            r = self.conn.execute(sql, _sqlite_params(params or {})).fetchone()
        return r[0] if r else None

    def read_df(self, sql, params=None):
        with self._lock:
            return pd.read_sql_query(sql, self.conn, params=_sqlite_params(params or {}))


def _sqlite_params(p: dict) -> dict:
    out = {}
    for k, v in p.items():
        if isinstance(v, pd.Timestamp):
            v = v.isoformat()
        elif hasattr(v, "isoformat") and not isinstance(v, str):
            v = v.isoformat()
        out[k] = v
    return out


class SqlAlchemyDatabase:
    """Production adapter (PostgreSQL via psycopg 3, or any SQLAlchemy URL)."""

    def __init__(self, engine):
        from sqlalchemy import text  # imported lazily so tests run without SQLAlchemy

        self._text = text
        self.engine = engine
        self.dialect = engine.dialect.name
        self._local = threading.local()  # per-thread transaction connection

    @property
    def _conn(self):
        return getattr(self._local, "conn", None)

    @_conn.setter
    def _conn(self, value):
        self._local.conn = value

    @contextmanager
    def transaction(self):
        if self._conn is not None:
            yield self
            return
        with self.engine.begin() as conn:
            self._conn = conn
            try:
                yield self
            finally:
                self._conn = None

    @contextmanager
    def _connection(self):
        if self._conn is not None:
            yield self._conn
        else:
            with self.engine.begin() as conn:
                yield conn

    def execute(self, sql, params=None):
        with self._connection() as c:
            c.execute(self._text(sql), params or {})

    def executemany(self, sql, rows):
        if not rows:
            return
        with self._connection() as c:
            c.execute(self._text(sql), list(rows))

    def fetchall(self, sql, params=None):
        with self._connection() as c:
            return [dict(r._mapping) for r in c.execute(self._text(sql), params or {})]

    def fetchone(self, sql, params=None):
        rows = self.fetchall(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql, params=None):
        with self._connection() as c:
            return c.execute(self._text(sql), params or {}).scalar()

    def read_df(self, sql, params=None):
        with self._connection() as c:
            return pd.read_sql_query(self._text(sql), c, params=params or {})


def in_clause(prefix: str, values: Iterable[Any], params: dict) -> str:
    """Expand a list into ``(:p0, :p1, ...)`` bound parameters (portable IN)."""
    names = []
    for i, v in enumerate(values):
        key = f"{prefix}{i}"
        params[key] = v
        names.append(f":{key}")
    return "(" + ", ".join(names) + ")" if names else "(NULL)"


def chunked(rows: list, size: int = 5000) -> Iterator[list]:
    for i in range(0, len(rows), size):
        yield rows[i:i + size]
