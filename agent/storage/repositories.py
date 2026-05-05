"""Repository-style data access layer for the local SQLite database.

Each repository wraps a table (or related set of tables) and provides
typed read/write methods.  Handles JSON serialization of metadata/payload
fields automatically.
"""

import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from agent.storage.database import DatabaseManager, get_db_manager

logger = logging.getLogger(__name__)


# ── Helpers ─────────────────────────────────────────────────────────────────


def _jnow() -> float:
    """Return current Julian day number (UTC)."""
    return time.time() / 86400.0 + 2440587.5


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


def _json_loads(raw: str) -> Any:
    if not raw or raw == "null":
        return {}
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {}


# ── DocumentRepository ──────────────────────────────────────────────────────


class DocumentRepository:
    """CRUD for the ``documents`` table."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self._db = db or get_db_manager()

    def upsert(self, uri: str, source: str = "", checksum: str = "",
               metadata: Optional[Dict[str, Any]] = None) -> int:
        """Insert a document, or update checksum/metadata if uri exists.

        Returns the document id.
        """
        meta_json = _json_dumps(metadata or {})
        with self._db.get_conn() as conn:
            existing = conn.execute(
                "SELECT id FROM documents WHERE uri = ?", (uri,)
            ).fetchone()
            if existing:
                doc_id = existing["id"]
                conn.execute(
                    """UPDATE documents
                       SET source = ?, checksum = ?, metadata = ?
                       WHERE id = ?""",
                    (source, checksum, meta_json, doc_id),
                )
                return doc_id
            cur = conn.execute(
                """INSERT INTO documents (source, uri, checksum, metadata)
                   VALUES (?, ?, ?, ?)""",
                (source, uri, checksum, meta_json),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get(self, doc_id: int) -> Optional[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE id = ?", (doc_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def get_by_uri(self, uri: str) -> Optional[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE uri = ?", (uri,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def get_by_checksum(self, checksum: str) -> Optional[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE checksum = ?", (checksum,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def list(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def delete(self, doc_id: int) -> bool:
        with self._db.get_conn() as conn:
            cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            return cur.rowcount > 0

    def count(self) -> int:
        with self._db.get_conn() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM documents").fetchone()
            return row["cnt"] if row else 0

    @staticmethod
    def _row_to_dict(row) -> Dict[str, Any]:
        d = dict(row)
        d["metadata"] = _json_loads(d.get("metadata", "{}"))
        return d


# ── ChunkRepository ─────────────────────────────────────────────────────────


class ChunkRepository:
    """CRUD for the ``chunks`` table."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self._db = db or get_db_manager()

    def create(self, document_id: int, chunk_index: int, text: str,
               metadata: Optional[Dict[str, Any]] = None) -> int:
        meta_json = _json_dumps(metadata or {})
        with self._db.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO chunks (document_id, chunk_index, text, metadata)
                   VALUES (?, ?, ?, ?)""",
                (document_id, chunk_index, text, meta_json),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def bulk_create(self, chunks: List[Tuple[int, int, str, Optional[Dict[str, Any]]]]) -> List[int]:
        """Insert multiple chunks in a single transaction.

        Each tuple is ``(document_id, chunk_index, text, metadata_dict)``.
        """
        ids: List[int] = []
        with self._db.transaction() as conn:
            for doc_id, idx, text, meta in chunks:
                meta_json = _json_dumps(meta or {})
                cur = conn.execute(
                    """INSERT INTO chunks (document_id, chunk_index, text, metadata)
                       VALUES (?, ?, ?, ?)""",
                    (doc_id, idx, text, meta_json),
                )
                ids.append(cur.lastrowid)
        return ids

    def get(self, chunk_id: int) -> Optional[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM chunks WHERE id = ?", (chunk_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def get_by_document(self, document_id: int, limit: int = 1000,
                        offset: int = 0) -> List[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            rows = conn.execute(
                """SELECT * FROM chunks
                   WHERE document_id = ?
                   ORDER BY chunk_index ASC
                   LIMIT ? OFFSET ?""",
                (document_id, limit, offset),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def delete_by_document(self, document_id: int) -> int:
        with self._db.get_conn() as conn:
            cur = conn.execute(
                "DELETE FROM chunks WHERE document_id = ?", (document_id,)
            )
            return cur.rowcount

    def count(self) -> int:
        with self._db.get_conn() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM chunks").fetchone()
            return row["cnt"] if row else 0

    def search_text(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Basic LIKE-based text search across chunks."""
        pattern = f"%{query}%"
        with self._db.get_conn() as conn:
            rows = conn.execute(
                """SELECT * FROM chunks
                   WHERE text LIKE ?
                   ORDER BY chunk_index ASC
                   LIMIT ?""",
                (pattern, limit),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    @staticmethod
    def _row_to_dict(row) -> Dict[str, Any]:
        d = dict(row)
        d["metadata"] = _json_loads(d.get("metadata", "{}"))
        return d


# ── EmbeddingRepository ─────────────────────────────────────────────────────


class EmbeddingRepository:
    """CRUD for the ``embeddings`` table with sqlite-vec vector search.

    The ``vector`` column stores raw float32 bytes. sqlite-vec provides
    the ``vec_distance_L2`` and ``vec_distance_cosine`` virtual table
    functions for vector similarity search.
    """

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self._db = db or get_db_manager()

    @staticmethod
    def _vector_to_blob(vector: List[float]) -> bytes:
        """Pack a list of floats into raw float32 bytes (little-endian)."""
        import struct
        return struct.pack(f"<{len(vector)}f", *vector)

    @staticmethod
    def _blob_to_vector(blob: bytes) -> List[float]:
        import struct
        n = len(blob) // 4
        return list(struct.unpack(f"<{n}f", blob))

    def create(self, chunk_id: int, vector: List[float], model: str = "",
               dim: Optional[int] = None) -> int:
        """Store an embedding vector for a chunk.

        Args:
            chunk_id: FK to chunks.id (must exist, or FK violation).
            vector: List of floats representing the embedding.
            model: Embedding model name (e.g. 'text-embedding-3-small').
            dim: Vector dimension. Auto-detected from vector length if omitted.

        Returns:
            The new embedding row id.
        """
        dim = dim or len(vector)
        blob = self._vector_to_blob(vector)
        with self._db.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO embeddings (chunk_id, model, dim, vector)
                   VALUES (?, ?, ?, ?)""",
                (chunk_id, model, dim, blob),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get(self, embedding_id: int) -> Optional[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM embeddings WHERE id = ?", (embedding_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def get_by_chunk(self, chunk_id: int) -> Optional[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM embeddings WHERE chunk_id = ?", (chunk_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def delete_by_chunk(self, chunk_id: int) -> int:
        with self._db.get_conn() as conn:
            cur = conn.execute(
                "DELETE FROM embeddings WHERE chunk_id = ?", (chunk_id,)
            )
            return cur.rowcount

    def count(self) -> int:
        with self._db.get_conn() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM embeddings").fetchone()
            return row["cnt"] if row else 0

    # ── Vector search ──────────────────────────────────────────────────────

    def search_cosine(self, query_vector: List[float], limit: int = 10,
                      model: Optional[str] = None) -> List[Dict[str, Any]]:
        """Cosine similarity search using sqlite-vec.

        Returns rows with an extra ``_distance`` key (lower = more similar).
        Optionally filter by model.
        """
        blob = self._vector_to_blob(query_vector)
        dim = len(query_vector)

        if model:
            rows = self._db.connect().execute(
                """SELECT e.*, vec_distance_cosine(e.vector, ?) AS _distance
                   FROM embeddings e
                   WHERE e.dim = ? AND e.model = ?
                   ORDER BY _distance ASC
                   LIMIT ?""",
                (blob, dim, model, limit),
            ).fetchall()
        else:
            rows = self._db.connect().execute(
                """SELECT e.*, vec_distance_cosine(e.vector, ?) AS _distance
                   FROM embeddings e
                   WHERE e.dim = ?
                   ORDER BY _distance ASC
                   LIMIT ?""",
                (blob, dim, limit),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def search_l2(self, query_vector: List[float], limit: int = 10,
                  model: Optional[str] = None) -> List[Dict[str, Any]]:
        """L2 (Euclidean) distance search using sqlite-vec."""
        blob = self._vector_to_blob(query_vector)
        dim = len(query_vector)

        if model:
            rows = self._db.connect().execute(
                """SELECT e.*, vec_distance_L2(e.vector, ?) AS _distance
                   FROM embeddings e
                   WHERE e.dim = ? AND e.model = ?
                   ORDER BY _distance ASC
                   LIMIT ?""",
                (blob, dim, model, limit),
            ).fetchall()
        else:
            rows = self._db.connect().execute(
                """SELECT e.*, vec_distance_L2(e.vector, ?) AS _distance
                   FROM embeddings e
                   WHERE e.dim = ?
                   ORDER BY _distance ASC
                   LIMIT ?""",
                (blob, dim, limit),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    @staticmethod
    def _row_to_dict(row) -> Dict[str, Any]:
        d = dict(row)
        if "vector" in d and isinstance(d["vector"], bytes):
            d["vector"] = EmbeddingRepository._blob_to_vector(d["vector"])
        return d


# ── RetrievalLogRepository ──────────────────────────────────────────────────


class RetrievalLogRepository:
    """Write-only log for retrieval queries (append-only audit trail)."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self._db = db or get_db_manager()

    def log(self, query: str, topk: List[Dict[str, Any]],
            latency_ms: float) -> int:
        """Record a retrieval query and its results."""
        topk_json = _json_dumps(topk)
        with self._db.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO retrieval_logs (query, topk_json, latency_ms)
                   VALUES (?, ?, ?)""",
                (query, topk_json, latency_ms),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def list_recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM retrieval_logs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def count(self) -> int:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM retrieval_logs"
            ).fetchone()
            return row["cnt"] if row else 0

    @staticmethod
    def _row_to_dict(row) -> Dict[str, Any]:
        d = dict(row)
        d["topk"] = _json_loads(d.pop("topk_json", "[]"))
        return d


# ── MemoryEventRepository ───────────────────────────────────────────────────


class MemoryEventRepository:
    """Append-only store for agent memory events."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self._db = db or get_db_manager()

    def record(self, session_id: str, kind: str,
               payload: Optional[Dict[str, Any]] = None) -> int:
        """Record a memory event."""
        payload_json = _json_dumps(payload or {})
        with self._db.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO memory_events (session_id, kind, payload_json)
                   VALUES (?, ?, ?)""",
                (session_id, kind, payload_json),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get_by_session(self, session_id: str, limit: int = 100,
                       offset: int = 0) -> List[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            rows = conn.execute(
                """SELECT * FROM memory_events
                   WHERE session_id = ?
                   ORDER BY created_at DESC
                   LIMIT ? OFFSET ?""",
                (session_id, limit, offset),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_by_kind(self, kind: str, limit: int = 100) -> List[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            rows = conn.execute(
                """SELECT * FROM memory_events
                   WHERE kind = ?
                   ORDER BY created_at DESC
                   LIMIT ?""",
                (kind, limit),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def count(self) -> int:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM memory_events"
            ).fetchone()
            return row["cnt"] if row else 0

    @staticmethod
    def _row_to_dict(row) -> Dict[str, Any]:
        d = dict(row)
        d["payload"] = _json_loads(d.pop("payload_json", "{}"))
        return d


# ── EvalRunRepository ───────────────────────────────────────────────────────


class EvalRunRepository:
    """Append-only store for evaluation runs."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self._db = db or get_db_manager()

    def record(self, suite: str,
               scores: Optional[Dict[str, Any]] = None) -> int:
        """Record an eval run."""
        score_json = _json_dumps(scores or {})
        with self._db.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO eval_runs (suite, score_json)
                   VALUES (?, ?)""",
                (suite, score_json),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get_by_suite(self, suite: str, limit: int = 50,
                     offset: int = 0) -> List[Dict[str, Any]]:
        with self._db.get_conn() as conn:
            rows = conn.execute(
                """SELECT * FROM eval_runs
                   WHERE suite = ?
                   ORDER BY created_at DESC
                   LIMIT ? OFFSET ?""",
                (suite, limit, offset),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def list_suites(self) -> List[str]:
        with self._db.get_conn() as conn:
            rows = conn.execute(
                "SELECT DISTINCT suite FROM eval_runs ORDER BY suite"
            ).fetchall()
            return [r["suite"] for r in rows]

    def count(self) -> int:
        with self._db.get_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM eval_runs"
            ).fetchone()
            return row["cnt"] if row else 0

    @staticmethod
    def _row_to_dict(row) -> Dict[str, Any]:
        d = dict(row)
        d["scores"] = _json_loads(d.pop("score_json", "{}"))
        return d
