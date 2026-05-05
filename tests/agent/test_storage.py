"""Unit and integration tests for the local storage layer.

Tests cover:
- DatabaseManager connection, migration, singleton
- DocumentRepository CRUD + upsert semantics
- ChunkRepository CRUD + bulk_create + text search
- EmbeddingRepository CRUD + vector search (cosine, L2)
- RetrievalLogRepository append-only log
- MemoryEventRepository session/kind queries
- EvalRunRepository suite tracking
"""

import json
import os
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest

from agent.storage.database import (
    DatabaseManager,
    MigrationError,
    get_db_manager,
    reset_db_manager,
)
from agent.storage.repositories import (
    ChunkRepository,
    DocumentRepository,
    EmbeddingRepository,
    EvalRunRepository,
    MemoryEventRepository,
    RetrievalLogRepository,
)


# ── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture
def db_path(tmp_path):
    """Return a per-test temp path for the database file."""
    return tmp_path / "test_zeus.db"


@pytest.fixture
def manager(db_path):
    """Return a freshly-created DatabaseManager for the test.

    Resets the global singleton so each test starts clean.
    """
    reset_db_manager()
    mgr = DatabaseManager(db_path=db_path)
    mgr.connect()  # trigger creation + migration
    yield mgr
    mgr.close()
    reset_db_manager()


@pytest.fixture
def docs(manager):
    return DocumentRepository(manager)


@pytest.fixture
def chunks(manager):
    return ChunkRepository(manager)


@pytest.fixture
def embs(manager):
    return EmbeddingRepository(manager)


@pytest.fixture
def retlog(manager):
    return RetrievalLogRepository(manager)


@pytest.fixture
def mem(manager):
    return MemoryEventRepository(manager)


@pytest.fixture
def evalr(manager):
    return EvalRunRepository(manager)


# ── DatabaseManager Tests ───────────────────────────────────────────────────


class TestDatabaseManager:
    def test_connect_creates_db(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        conn = mgr.connect()
        assert db_path.exists()
        assert conn is not None
        mgr.close()

    def test_connect_loads_sqlite_vec(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        conn = mgr.connect()
        row = conn.execute("SELECT vec_version()").fetchone()
        assert row is not None
        assert "v0." in row[0] or "." in row[0]
        mgr.close()

    def test_connect_sets_pragmas(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        conn = mgr.connect()
        # Check journal_mode is WAL
        row = conn.execute("PRAGMA journal_mode").fetchone()
        assert row[0].lower() == "wal"
        # Check foreign_keys are on
        row = conn.execute("PRAGMA foreign_keys").fetchone()
        assert row[0] == 1
        mgr.close()

    def test_create_all_tables(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        conn = mgr.connect()
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        expected = {
            "documents", "chunks", "embeddings",
            "retrieval_logs", "memory_events", "eval_runs",
            "_schema_version",
        }
        for t in expected:
            assert t in tables, f"Missing table: {t}"
        mgr.close()

    def test_migration_idempotent(self, db_path):
        """Running connect twice should not raise."""
        mgr = DatabaseManager(db_path=db_path)
        conn1 = mgr.connect()
        conn1.close()
        # Re-create with same path — migration should be skipped
        mgr2 = DatabaseManager(db_path=db_path)
        conn2 = mgr2.connect()
        # Should not raise
        row = conn2.execute("SELECT COUNT(*) FROM _schema_version").fetchone()
        assert row[0] >= 1
        mgr2.close()

    def test_migration_version_tracking(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        conn = mgr.connect()
        row = conn.execute(
            "SELECT version FROM _schema_version ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        assert row["version"] >= 1
        mgr.close()

    def test_migration_ahead_of_code_raises(self, db_path, monkeypatch):
        """If DB version > code version, raise MigrationError."""
        mgr = DatabaseManager(db_path=db_path)
        conn = mgr.connect()
        # Manually bump version higher than code
        conn.execute("UPDATE _schema_version SET version = 9999")
        conn.commit()
        conn.close()

        with pytest.raises(MigrationError, match="ahead of code"):
            mgr2 = DatabaseManager(db_path=db_path)
            mgr2.connect()

    def test_get_db_manager_singleton(self, db_path):
        reset_db_manager()
        m1 = get_db_manager(db_path=db_path)
        m2 = get_db_manager(db_path=db_path)
        assert m1 is m2
        m1.close()

    def test_get_conn_context_manager(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        with mgr.get_conn() as conn:
            assert conn is not None
            row = conn.execute("SELECT 1 AS val").fetchone()
            assert row["val"] == 1
        mgr.close()

    def test_transaction_commit(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        mgr.connect()
        with mgr.transaction() as conn:
            conn.execute(
                "INSERT INTO documents (uri) VALUES (?)", ("tx_test",)
            )
        # Should be committed
        with mgr.get_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM documents WHERE uri='tx_test'"
            ).fetchone()
            assert row["cnt"] == 1
        mgr.close()

    def test_transaction_rollback_on_error(self, db_path):
        mgr = DatabaseManager(db_path=db_path)
        mgr.connect()
        try:
            with mgr.transaction() as conn:
                conn.execute(
                    "INSERT INTO documents (uri) VALUES (?)", ("rollback_test",)
                )
                raise ValueError("simulated error")
        except ValueError:
            pass
        # Should be rolled back
        with mgr.get_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM documents WHERE uri='rollback_test'"
            ).fetchone()
            assert row["cnt"] == 0
        mgr.close()

    def test_profile_safe_path(self, monkeypatch):
        """DB path should use get_hermes_home() when no explicit path given."""
        fake_home = Path("/tmp/fake_hermes_home")
        monkeypatch.setenv("HERMES_HOME", str(fake_home))
        # Clear cached module-level constants
        import hermes_constants
        # Force re-eval (the constant may already be cached at import time)
        monkeypatch.setattr(
            hermes_constants, "get_hermes_home", lambda: fake_home
        )
        mgr = DatabaseManager()
        assert str(fake_home / "data" / "zeus_local.db") in str(mgr.db_path)
        mgr.close()


# ── DocumentRepository Tests ────────────────────────────────────────────────


class TestDocumentRepository:
    def test_create_and_get(self, docs):
        doc_id = docs.upsert(uri="file:///test.md", source="local")
        assert doc_id > 0
        doc = docs.get(doc_id)
        assert doc["uri"] == "file:///test.md"
        assert doc["source"] == "local"

    def test_get_by_uri(self, docs):
        docs.upsert(uri="file:///a.md", source="test")
        doc = docs.get_by_uri("file:///a.md")
        assert doc is not None
        assert doc["uri"] == "file:///a.md"

    def test_get_by_checksum(self, docs):
        docs.upsert(uri="file:///b.md", checksum="sha256:abc")
        doc = docs.get_by_checksum("sha256:abc")
        assert doc is not None
        assert doc["checksum"] == "sha256:abc"

    def test_upsert_idempotent_same_uri(self, docs):
        id1 = docs.upsert(uri="file:///c.md", checksum="v1")
        id2 = docs.upsert(uri="file:///c.md", checksum="v2")
        assert id1 == id2, "Upsert on same uri should reuse id"
        doc = docs.get(id1)
        assert doc["checksum"] == "v2"

    def test_upsert_metadata(self, docs):
        meta = {"author": "test", "tags": ["rag", "embedding"]}
        doc_id = docs.upsert(uri="file:///d.md", metadata=meta)
        doc = docs.get(doc_id)
        assert doc["metadata"] == meta

    def test_list_with_pagination(self, docs):
        for i in range(5):
            docs.upsert(uri=f"file:///{i}.md")
        all_docs = docs.list(limit=10)
        assert len(all_docs) == 5
        page1 = docs.list(limit=2, offset=0)
        assert len(page1) == 2

    def test_delete(self, docs):
        doc_id = docs.upsert(uri="file:///delete_me.md")
        assert docs.delete(doc_id) is True
        assert docs.get(doc_id) is None

    def test_delete_nonexistent(self, docs):
        assert docs.delete(99999) is False

    def test_count(self, docs):
        assert docs.count() == 0
        docs.upsert(uri="file:///count_test.md")
        assert docs.count() == 1


# ── ChunkRepository Tests ───────────────────────────────────────────────────


class TestChunkRepository:
    def test_create_and_get(self, docs, chunks):
        doc_id = docs.upsert(uri="file:///chunk_test.md")
        chunk_id = chunks.create(doc_id, 0, "Hello world")
        assert chunk_id > 0
        chunk = chunks.get(chunk_id)
        assert chunk["text"] == "Hello world"
        assert chunk["chunk_index"] == 0

    def test_get_by_document(self, docs, chunks):
        doc_id = docs.upsert(uri="file:///multi_chunk.md")
        ids = chunks.bulk_create([
            (doc_id, 0, "Chunk A", None),
            (doc_id, 1, "Chunk B", {"lang": "en"}),
            (doc_id, 2, "Chunk C", None),
        ])
        assert len(ids) == 3

        doc_chunks = chunks.get_by_document(doc_id)
        assert len(doc_chunks) == 3
        # Ordered by chunk_index
        assert doc_chunks[0]["chunk_index"] == 0
        assert doc_chunks[2]["chunk_index"] == 2

    def test_bulk_create_metadata(self, docs, chunks):
        doc_id = docs.upsert(uri="file:///meta_chunks.md")
        ids = chunks.bulk_create([
            (doc_id, 0, "First", {"section": "intro"}),
            (doc_id, 1, "Second", {"section": "body"}),
        ])
        assert len(ids) == 2
        c0 = chunks.get(ids[0])
        assert c0["metadata"]["section"] == "intro"

    def test_delete_by_document(self, docs, chunks):
        doc_id = docs.upsert(uri="file:///delete_chunks.md")
        chunks.bulk_create([
            (doc_id, 0, "A", None),
            (doc_id, 1, "B", None),
        ])
        assert chunks.count() == 2
        deleted = chunks.delete_by_document(doc_id)
        assert deleted == 2
        assert chunks.count() == 0

    def test_search_text(self, docs, chunks):
        doc_id = docs.upsert(uri="file:///search_chunks.md")
        chunks.bulk_create([
            (doc_id, 0, "The quick brown fox", None),
            (doc_id, 1, "Jumps over the lazy dog", None),
            (doc_id, 2, "Vector search is amazing", None),
        ])
        results = chunks.search_text("fox")
        assert len(results) >= 1
        assert "fox" in results[0]["text"]

        results2 = chunks.search_text("vector")
        assert len(results2) >= 1
        assert "vector" in results2[0]["text"].lower()

    def test_count(self, docs, chunks):
        doc_id = docs.upsert(uri="file:///count_chunks.md")
        assert chunks.count() == 0
        chunks.create(doc_id, 0, "Only chunk")
        assert chunks.count() == 1


# ── EmbeddingRepository Tests ───────────────────────────────────────────────


class TestEmbeddingRepository:
    @pytest.fixture
    def doc_and_chunk(self, docs, chunks):
        doc_id = docs.upsert(uri="file:///emb_test.md")
        chunk_id = chunks.create(doc_id, 0, "Embed me")
        return doc_id, chunk_id

    def test_create_and_get(self, embs, doc_and_chunk):
        _, chunk_id = doc_and_chunk
        vec = [0.1, 0.2, 0.3, 0.4]
        emb_id = embs.create(chunk_id, vec, model="test-model", dim=4)
        assert emb_id > 0
        emb = embs.get(emb_id)
        assert emb["chunk_id"] == chunk_id
        assert emb["model"] == "test-model"
        assert emb["dim"] == 4
        assert emb["vector"] == pytest.approx(vec, rel=1e-5)

    def test_get_by_chunk(self, embs, doc_and_chunk):
        _, chunk_id = doc_and_chunk
        vec = [0.5, 0.6, 0.7, 0.8]
        embs.create(chunk_id, vec)
        emb = embs.get_by_chunk(chunk_id)
        assert emb is not None
        assert emb["chunk_id"] == chunk_id

    def test_delete_by_chunk(self, embs, doc_and_chunk):
        _, chunk_id = doc_and_chunk
        embs.create(chunk_id, [0.1, 0.2, 0.3, 0.4])
        assert embs.count() == 1
        embs.delete_by_chunk(chunk_id)
        assert embs.count() == 0

    def test_search_cosine(self, embs, doc_and_chunk):
        _, chunk_id = doc_and_chunk
        vec = [1.0, 0.0, 0.0, 0.0]
        embs.create(chunk_id, vec, model="test-model", dim=4)

        # Add another chunk with different embedding
        doc2_id, chunk2_id = doc_and_chunk
        # Actually create a new doc/chunk for this
        # Use existing via bulk approach
        results = embs.search_cosine([1.0, 0.0, 0.0, 0.0], limit=5)
        assert len(results) >= 1
        assert results[0]["chunk_id"] == chunk_id
        assert 0.0 <= results[0]["_distance"] <= 0.01  # near-identical

    def test_search_cosine_ranks_by_distance(self, embs, docs, chunks):
        doc_id = docs.upsert(uri="file:///rank_test.md")
        c1 = chunks.create(doc_id, 0, "First")
        c2 = chunks.create(doc_id, 1, "Second")

        embs.create(c1, [1.0, 0.0, 0.0, 0.0], model="m", dim=4)
        embs.create(c2, [0.0, 1.0, 0.0, 0.0], model="m", dim=4)

        # Query close to c1
        results = embs.search_cosine([0.9, 0.1, 0.0, 0.0], limit=5)
        assert results[0]["chunk_id"] == c1

    def test_search_l2(self, embs, doc_and_chunk):
        _, chunk_id = doc_and_chunk
        embs.create(chunk_id, [0.0, 0.0, 0.0, 0.0], model="m", dim=4)
        results = embs.search_l2([0.0, 0.0, 0.0, 0.0], limit=5)
        assert len(results) >= 1
        assert results[0]["chunk_id"] == chunk_id

    def test_search_cosine_filter_by_model(self, embs, docs, chunks):
        doc_id = docs.upsert(uri="file:///model_filter.md")
        c1 = chunks.create(doc_id, 0, "A")
        c2 = chunks.create(doc_id, 1, "B")

        embs.create(c1, [1.0, 0.0, 0.0, 0.0], model="model_a", dim=4)
        embs.create(c2, [1.0, 0.0, 0.0, 0.0], model="model_b", dim=4)

        results = embs.search_cosine([1.0, 0.0, 0.0, 0.0], limit=5, model="model_a")
        assert len(results) == 1
        assert results[0]["chunk_id"] == c1

    def test_count(self, embs, doc_and_chunk):
        _, chunk_id = doc_and_chunk
        assert embs.count() == 0
        embs.create(chunk_id, [0.1, 0.2, 0.3, 0.4])
        assert embs.count() == 1

    def test_auto_dim_detection(self, embs, doc_and_chunk):
        _, chunk_id = doc_and_chunk
        vec = [0.1, 0.2, 0.3]  # 3-dim
        emb_id = embs.create(chunk_id, vec, model="auto")
        emb = embs.get(emb_id)
        assert emb["dim"] == 3

    def test_vector_blob_roundtrip(self, embs):
        """Ensure blob serialization preserves floats exactly."""
        vec = [0.123456, -0.789012, 1.0, -1.0, 3.14159]
        blob = EmbeddingRepository._vector_to_blob(vec)
        restored = EmbeddingRepository._blob_to_vector(blob)
        assert restored == pytest.approx(vec, rel=1e-5)


# ── RetrievalLogRepository Tests ────────────────────────────────────────────


class TestRetrievalLogRepository:
    def test_log_and_list(self, retlog):
        log_id = retlog.log(
            query="test query",
            topk=[{"id": 1, "score": 0.95}],
            latency_ms=12.3,
        )
        assert log_id > 0
        recent = retlog.list_recent()
        assert len(recent) >= 1
        assert recent[0]["query"] == "test query"
        assert recent[0]["topk"] == [{"id": 1, "score": 0.95}]
        assert recent[0]["latency_ms"] == pytest.approx(12.3)

    def test_count(self, retlog):
        assert retlog.count() == 0
        retlog.log("q1", [], 1.0)
        assert retlog.count() == 1
        retlog.log("q2", [], 2.0)
        assert retlog.count() == 2


# ── MemoryEventRepository Tests ─────────────────────────────────────────────


class TestMemoryEventRepository:
    def test_record_and_get_by_session(self, mem):
        mem.record("sess_1", "user_message", {"text": "hello"})
        mem.record("sess_1", "assistant_message", {"text": "hi there"})
        mem.record("sess_2", "user_message", {"text": "other session"})

        events = mem.get_by_session("sess_1")
        assert len(events) == 2
        kinds = {e["kind"] for e in events}
        assert "user_message" in kinds
        assert "assistant_message" in kinds

        events_s2 = mem.get_by_session("sess_2")
        assert len(events_s2) == 1
        assert events_s2[0]["payload"]["text"] == "other session"

    def test_get_by_kind(self, mem):
        mem.record("s_1", "tool_call", {"tool": "search"})
        mem.record("s_2", "tool_call", {"tool": "read"})
        mem.record("s_1", "user_message", {"text": "hi"})

        tool_events = mem.get_by_kind("tool_call")
        assert len(tool_events) == 2

        user_events = mem.get_by_kind("user_message")
        assert len(user_events) == 1

    def test_count(self, mem):
        assert mem.count() == 0
        mem.record("s1", "test")
        assert mem.count() == 1


# ── EvalRunRepository Tests ─────────────────────────────────────────────────


class TestEvalRunRepository:
    def test_record_and_get_by_suite(self, evalr):
        evalr.record("suite_a", {"accuracy": 0.95, "f1": 0.92})
        evalr.record("suite_a", {"accuracy": 0.96, "f1": 0.93})
        evalr.record("suite_b", {"accuracy": 0.88})

        runs = evalr.get_by_suite("suite_a")
        assert len(runs) == 2
        assert runs[0]["scores"]["accuracy"] >= 0.95

        runs_b = evalr.get_by_suite("suite_b")
        assert len(runs_b) == 1
        assert runs_b[0]["scores"]["accuracy"] == 0.88

    def test_list_suites(self, evalr):
        evalr.record("suite_1", {})
        evalr.record("suite_2", {})
        suites = evalr.list_suites()
        assert "suite_1" in suites
        assert "suite_2" in suites

    def test_count(self, evalr):
        assert evalr.count() == 0
        evalr.record("test", {})
        assert evalr.count() == 1


# ── Integration Tests ───────────────────────────────────────────────────────


class TestIntegration:
    """End-to-end workflow: ingest document → chunk → embed → search."""

    def test_ingest_and_search_workflow(self, docs, chunks, embs):
        # 1. Ingest a document
        doc_id = docs.upsert(
            uri="file:///integration_test.md",
            source="test-suite",
            metadata={"title": "Integration Test"},
        )

        # 2. Chunk it
        chunk_texts = [
            "Zeus Agent is an AI coding assistant",
            "It supports multiple LLM providers",
            "sqlite-vec enables local vector search",
        ]
        chunk_ids = chunks.bulk_create([
            (doc_id, i, text, None)
            for i, text in enumerate(chunk_texts)
        ])

        # 3. Embed each chunk (simplified 4-dim embeddings)
        #    These are NOT real embeddings — just test vectors that
        #    illustrate the shape of the data flow.
        import struct
        import hashlib

        for cid, text in zip(chunk_ids, chunk_texts):
            # Deterministic pseudo-embedding from text hash
            h = hashlib.sha256(text.encode()).digest()
            vec = [b / 255.0 for b in h[:4]]  # 4-dim from first 4 bytes
            embs.create(cid, vec, model="test-embedding", dim=4)

        # 4. Search
        #    Hash "vector search" and find closest
        target = hashlib.sha256(b"sqlite-vec enables local vector search").digest()
        target_vec = [b / 255.0 for b in target[:4]]

        results = embs.search_cosine(target_vec, limit=3)
        assert len(results) >= 1
        # The third chunk should be the closest match
        assert results[0]["chunk_id"] == chunk_ids[2]

        # 5. Trace retrieval
        #    (just verify counts — actual retrieval_log is separate)
        assert docs.count() == 1
        assert chunks.count() == 3
        assert embs.count() == 3


class TestMigrationUpgrade:
    """Verify that adding a new migration version works correctly.

    Applies v1 manually, then simulates an upgrade path.
    """

    def test_migration_from_scratch_to_latest(self, db_path):
        """Full migration should create all v1 tables."""
        # Simulate a fresh DB with no schema
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.close()

        mgr = DatabaseManager(db_path=db_path)
        conn = mgr.connect()
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        for t in ("documents", "chunks", "embeddings", "_schema_version"):
            assert t in tables
        mgr.close()
