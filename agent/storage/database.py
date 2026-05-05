"""Database connection manager and versioned migrator.

Uses ``get_hermes_home()`` for profile-safe DB path resolution.
sqlite-vec is loaded automatically on connection for vector search.
"""

import json
import logging
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Any, Dict, List, Optional, Tuple, Type

import sqlite_vec

from hermes_constants import get_hermes_home

logger = logging.getLogger(__name__)

# ── Schema Version ──────────────────────────────────────────────────────────
#
# Bump this when adding a new migration step to _MIGRATIONS.
# The migrator applies steps sequentially from the stored version
# to _SCHEMA_VERSION.

_SCHEMA_VERSION = 1

_MIGRATIONS: Dict[int, List[str]] = {
    # Version 1: initial tables
    1: [
        # documents
        """CREATE TABLE IF NOT EXISTS documents (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            source      TEXT    NOT NULL DEFAULT '',
            uri         TEXT    NOT NULL,
            checksum    TEXT    NOT NULL DEFAULT '',
            metadata    TEXT    NOT NULL DEFAULT '{}',
            created_at  REAL    NOT NULL DEFAULT (julianday('now'))
        )""",
        """CREATE INDEX IF NOT EXISTS idx_documents_uri ON documents(uri)""",
        """CREATE INDEX IF NOT EXISTS idx_documents_checksum ON documents(checksum)""",
        # chunks
        """CREATE TABLE IF NOT EXISTS chunks (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id  INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            chunk_index  INTEGER NOT NULL DEFAULT 0,
            text         TEXT    NOT NULL,
            metadata     TEXT    NOT NULL DEFAULT '{}',
            created_at   REAL    NOT NULL DEFAULT (julianday('now'))
        )""",
        """CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id)""",
        # embeddings
        """CREATE TABLE IF NOT EXISTS embeddings (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            chunk_id  INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            model     TEXT    NOT NULL DEFAULT '',
            dim       INTEGER NOT NULL DEFAULT 0,
            vector    BLOB   NOT NULL
        )""",
        """CREATE INDEX IF NOT EXISTS idx_embeddings_chunk_id ON embeddings(chunk_id)""",
        # retrieval_logs
        """CREATE TABLE IF NOT EXISTS retrieval_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            query       TEXT    NOT NULL,
            topk_json   TEXT    NOT NULL DEFAULT '[]',
            latency_ms  REAL    NOT NULL DEFAULT 0,
            created_at  REAL    NOT NULL DEFAULT (julianday('now'))
        )""",
        # memory_events
        """CREATE TABLE IF NOT EXISTS memory_events (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id   TEXT   NOT NULL DEFAULT '',
            kind         TEXT   NOT NULL DEFAULT '',
            payload_json TEXT   NOT NULL DEFAULT '{}',
            created_at   REAL   NOT NULL DEFAULT (julianday('now'))
        )""",
        """CREATE INDEX IF NOT EXISTS idx_memory_events_session ON memory_events(session_id)""",
        """CREATE INDEX IF NOT EXISTS idx_memory_events_kind ON memory_events(kind)""",
        # eval_runs
        """CREATE TABLE IF NOT EXISTS eval_runs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            suite       TEXT    NOT NULL DEFAULT '',
            score_json  TEXT    NOT NULL DEFAULT '{}',
            created_at  REAL    NOT NULL DEFAULT (julianday('now'))
        )""",
        """CREATE INDEX IF NOT EXISTS idx_eval_runs_suite ON eval_runs(suite)""",
        # schema version tracking
        """CREATE TABLE IF NOT EXISTS _schema_version (
            version INTEGER NOT NULL
        )""",
    ],
}


class MigrationError(RuntimeError):
    """Raised when a schema migration fails."""


class DatabaseManager:
    """Manages the SQLite connection, migrations, and thread safety.

    The database is stored at ``<HERMES_HOME>/data/zeus_local.db``.
    Use ``get_db_manager()`` to obtain the singleton.
    """

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self._db_path = db_path or (get_hermes_home() / "data" / "zeus_local.db")
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._lock = threading.Lock()
        self._migrated = False

    # ── Connection ──────────────────────────────────────────────────────────

    def connect(self) -> sqlite3.Connection:
        """Open (or return) the shared connection with sqlite-vec loaded."""
        if self._conn is not None:
            return self._conn

        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA busy_timeout=5000")

        # Load sqlite-vec extension
        self._conn.enable_load_extension(True)
        sqlite_vec.load(self._conn)
        self._conn.enable_load_extension(False)

        if not self._migrated:
            self._run_migrations(self._conn)
            self._migrated = True

        logger.info("Connected to local DB at %s", self._db_path)
        return self._conn

    def close(self) -> None:
        """Close the database connection."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None
            self._migrated = False

    @property
    def db_path(self) -> Path:
        return self._db_path

    # ── Migration ───────────────────────────────────────────────────────────

    def _run_migrations(self, conn: sqlite3.Connection) -> None:
        """Apply pending migrations in order."""
        current_version = self._get_current_version(conn)

        if current_version > _SCHEMA_VERSION:
            raise MigrationError(
                f"DB schema version {current_version} is ahead of code version "
                f"{_SCHEMA_VERSION}. Downgrade not supported."
            )

        for version in range(current_version + 1, _SCHEMA_VERSION + 1):
            stmts = _MIGRATIONS.get(version)
            if stmts is None:
                raise MigrationError(f"Migration steps for version {version} not found.")
            try:
                for stmt in stmts:
                    conn.execute(stmt)
                self._set_version(conn, version)
                conn.commit()
                logger.info("Migrated DB schema to version %d", version)
            except sqlite3.Error as exc:
                conn.rollback()
                raise MigrationError(
                    f"Migration to version {version} failed: {exc}"
                ) from exc

    def _get_current_version(self, conn: sqlite3.Connection) -> int:
        try:
            row = conn.execute(
                "SELECT version FROM _schema_version ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            return row["version"] if row else 0
        except sqlite3.OperationalError:
            return 0

    def _set_version(self, conn: sqlite3.Connection, version: int) -> None:
        conn.execute("DELETE FROM _schema_version")
        conn.execute("INSERT INTO _schema_version (version) VALUES (?)", (version,))

    # ── Context manager ─────────────────────────────────────────────────────

    @contextmanager
    def get_conn(self) -> sqlite3.Connection:
        """Context manager yielding the shared connection with auto-commit.

        Acquires a thread lock for safe concurrent access.
        Commits on normal exit; rolls back on exception.
        Designed for short-lived operations — do not hold across async yields.
        """
        with self._lock:
            conn = self.connect()
            try:
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise

    @contextmanager
    def transaction(self) -> sqlite3.Connection:
        """Context manager wrapping work in a transaction with auto-rollback.

        Unlike get_conn, BEGIN IMMEDIATE is explicitly issued so
        bulk writes acquire a write lock immediately.
        """
        conn = self.connect()
        with self._lock:
            try:
                conn.execute("BEGIN IMMEDIATE")
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise

    # ── Utility ─────────────────────────────────────────────────────────────

    def optimize(self) -> Dict[str, Any]:
        """Run pragma optimize and return stats."""
        with self.get_conn() as conn:
            conn.execute("PRAGMA optimize")
            row = conn.execute(
                "SELECT page_count, page_size FROM pragma_page_count(), pragma_page_size()"
            ).fetchone()
            return {
                "page_count": row["page_count"],
                "page_size": row["page_size"],
                "db_path": str(self._db_path),
            }


# ── Singleton ───────────────────────────────────────────────────────────────

_manager: Optional[DatabaseManager] = None
_manager_lock = threading.Lock()


def get_db_manager(db_path: Optional[Path] = None) -> DatabaseManager:
    """Return the singleton DatabaseManager, creating it if needed."""
    global _manager
    if _manager is None:
        with _manager_lock:
            if _manager is None:
                _manager = DatabaseManager(db_path=db_path)
    return _manager


def reset_db_manager() -> None:
    """Reset the singleton (for testing)."""
    global _manager
    with _manager_lock:
        if _manager is not None:
            _manager.close()
            _manager = None
