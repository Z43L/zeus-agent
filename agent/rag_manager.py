"""RAG v1 manager: local-first ingestion/retrieval with traceable evidence."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from hermes_constants import get_hermes_home

logger = logging.getLogger(__name__)

_RAG_TAG_RE = re.compile(r"</?\s*rag-context\s*>", re.IGNORECASE)
_MD_HEADER_RE = re.compile(r"^#{1,6}\s+.+$", re.MULTILINE)
_CODE_FENCE_RE = re.compile(r"```[\s\S]*?```", re.MULTILINE)
_TABLE_ROW_RE = re.compile(r"^\s*\|.+\|\s*$", re.MULTILINE)


def sanitize_rag_context(text: str) -> str:
    return _RAG_TAG_RE.sub("", text or "")


def build_rag_context_block(payload: str) -> str:
    if not payload or not payload.strip():
        return ""
    clean = sanitize_rag_context(payload)
    return (
        "<rag-context>\n"
        "[System note: Retrieved evidence below. Prefer grounding to these snippets and cite source IDs like [S1], [S2].]\n\n"
        f"{clean}\n"
        "</rag-context>"
    )


@dataclass
class RetrievedChunk:
    chunk_id: str
    source_path: str
    title: str
    snippet: str
    score: float


class RAGManager:
    def __init__(self, config: Dict[str, Any], cwd: Optional[str] = None) -> None:
        self.config = config or {}
        self.cwd = str(Path(cwd or os.getcwd()).resolve())
        self.enabled = bool(self._cfg("enabled", False))
        self.citations_enabled = bool(self._cfg("citations.enabled", True))
        self.max_citation_sources = int(self._cfg("citations.max_sources", 5))
        self.top_k = int(self._cfg("retrieval.top_k", 5))
        self.fallback_top_k = int(self._cfg("retrieval.fallback_top_k", 8))
        self.embedding_provider = str(self._cfg("embeddings.provider", "sentence_transformers"))
        self.embedding_model = str(self._cfg("embeddings.model", "all-MiniLM-L6-v2"))
        self.ingest_on_turn = bool(self._cfg("ingestion.ingest_on_turn", False))
        self._session_id = ""
        self._last_query = ""
        self._last_results: List[RetrievedChunk] = []
        self._last_metrics: Dict[str, float] = {}
        self._embedding_model_instance: Any = None
        self._ensure_db()

    def _cfg(self, dotted: str, default: Any) -> Any:
        cur: Any = self._resolve_project_override()
        for part in dotted.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur

    def _resolve_project_override(self) -> Dict[str, Any]:
        base = dict(self.config or {})
        overrides = base.get("project_overrides", {})
        if not isinstance(overrides, dict):
            return base
        current = self.cwd
        for root, override in overrides.items():
            try:
                rr = str(Path(root).expanduser().resolve())
                if current == rr or current.startswith(rr + os.sep):
                    if isinstance(override, dict):
                        merged = dict(base)
                        merged.update(override)
                        return merged
            except Exception:
                continue
        return base

    def _rag_dir(self) -> Path:
        configured = self.config.get("store_dir", "rag")
        p = Path(configured)
        if not p.is_absolute():
            p = get_hermes_home() / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _db_path(self) -> Path:
        return self._rag_dir() / "rag.sqlite"

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self._db_path()))

    def _ensure_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_documents (
                  doc_id TEXT PRIMARY KEY,
                  project_root TEXT NOT NULL,
                  source_path TEXT NOT NULL,
                  title TEXT,
                  content_hash TEXT NOT NULL,
                  updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_chunks (
                  chunk_id TEXT PRIMARY KEY,
                  doc_id TEXT NOT NULL,
                  project_root TEXT NOT NULL,
                  source_path TEXT NOT NULL,
                  chunk_index INTEGER NOT NULL,
                  chunk_type TEXT NOT NULL,
                  text TEXT NOT NULL,
                  token_estimate INTEGER NOT NULL,
                  updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_embeddings (
                  chunk_id TEXT PRIMARY KEY,
                  dim INTEGER NOT NULL,
                  vector_json TEXT NOT NULL,
                  updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_retrieval_log (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  ts REAL NOT NULL,
                  session_id TEXT,
                  project_root TEXT NOT NULL,
                  query TEXT NOT NULL,
                  stage TEXT NOT NULL,
                  chunk_id TEXT,
                  source_path TEXT,
                  score REAL,
                  metadata_json TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_turn_metrics (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  ts REAL NOT NULL,
                  session_id TEXT,
                  project_root TEXT NOT NULL,
                  query TEXT NOT NULL,
                  hit_at_k REAL NOT NULL,
                  grounding_score REAL NOT NULL,
                  citation_coverage REAL NOT NULL,
                  metadata_json TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_benchmark_runs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  ts REAL NOT NULL,
                  session_id TEXT,
                  project_root TEXT NOT NULL,
                  dataset_path TEXT NOT NULL,
                  cases INTEGER NOT NULL,
                  p50_ms REAL NOT NULL,
                  p95_ms REAL NOT NULL,
                  hit_at_k REAL NOT NULL,
                  factual_accuracy REAL NOT NULL,
                  grounding_score REAL NOT NULL,
                  metadata_json TEXT
                )
                """
            )

    def should_activate(self) -> bool:
        return self.enabled

    def on_session_start(self, session_id: str = "") -> None:
        self._session_id = session_id or ""

    def ingest_paths(self, paths: Iterable[str], *, force: bool = False) -> Dict[str, Any]:
        started = time.time()
        docs = 0
        chunks = 0
        for raw in paths:
            p = Path(raw).expanduser()
            if not p.is_absolute():
                p = (Path(self.cwd) / p).resolve()
            if p.is_dir():
                for f in self._iter_files(p):
                    c = self._ingest_one(f, force=force)
                    if c >= 0:
                        docs += 1
                        chunks += c
            elif p.is_file():
                c = self._ingest_one(p.resolve(), force=force)
                if c >= 0:
                    docs += 1
                    chunks += c
        return {
            "success": True,
            "ingested_docs": docs,
            "ingested_chunks": chunks,
            "latency_ms": int((time.time() - started) * 1000),
        }

    def retrieve(self, query: str) -> List[RetrievedChunk]:
        self._last_query = query or ""
        self._last_results = []
        if not self.enabled or not query or not query.strip():
            return []
        primary = self._retrieve_sqlite_vec(query, self.top_k)
        if primary:
            self._log_stage(query, "primary_vector", primary)
        else:
            primary = self._retrieve_haystack_bm25(query, self.fallback_top_k)
            if primary:
                self._log_stage(query, "primary_bm25", primary)
        if not primary:
            primary = self._retrieve_lexical(query, self.fallback_top_k)
            self._log_stage(query, "fallback_lexical", primary)
        if bool(self._cfg("reranker.enabled", True)):
            primary = self._rerank_semantic(query, primary)
            self._log_stage(query, "rerank", primary)
        self._last_results = primary[: self.max_citation_sources]
        self._last_metrics = self._compute_retrieval_metrics(query, self._last_results)
        return self._last_results

    def build_context_payload(self) -> str:
        if not self._last_results:
            return ""
        lines = [f"Query: {self._last_query}", "Sources:"]
        for i, r in enumerate(self._last_results, start=1):
            lines.append(f"[S{i}] {r.source_path}#{r.chunk_id} score={r.score:.4f}\n{r.snippet}")
        return "\n\n".join(lines)

    def append_citations_to_response(self, response: str) -> str:
        if not self.citations_enabled or not response or not self._last_results:
            return response
        if "[S1]" in response:
            return response
        refs = [f"[S{i}] {r.source_path}#{r.chunk_id}" for i, r in enumerate(self._last_results, start=1)]
        return response.rstrip() + "\n\nSources: " + "; ".join(refs)

    def record_turn_metrics(self, query: str, response: str) -> Dict[str, float]:
        m = dict(self._last_metrics or {})
        m["grounding_score"] = self._compute_grounding_score(response, self._last_results)
        m["citation_coverage"] = self._compute_citation_coverage(response, self._last_results)
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO rag_turn_metrics
                (ts, session_id, project_root, query, hit_at_k, grounding_score, citation_coverage, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    self._session_id,
                    self.cwd,
                    query or "",
                    float(m.get("hit_at_k", 0.0)),
                    float(m.get("grounding_score", 0.0)),
                    float(m.get("citation_coverage", 0.0)),
                    json.dumps({"retrieved": len(self._last_results)}),
                ),
            )
        self._last_metrics = m
        return m

    def get_status(self) -> Dict[str, Any]:
        with self._connect() as conn:
            doc_count = conn.execute(
                "SELECT COUNT(*) FROM rag_documents WHERE project_root=?",
                (self.cwd,),
            ).fetchone()[0]
            chunk_count = conn.execute(
                "SELECT COUNT(*) FROM rag_chunks WHERE project_root=?",
                (self.cwd,),
            ).fetchone()[0]
            last_metric = conn.execute(
                """
                SELECT hit_at_k, grounding_score, citation_coverage
                FROM rag_turn_metrics
                WHERE project_root=?
                ORDER BY id DESC LIMIT 1
                """,
                (self.cwd,),
            ).fetchone()
        return {
            "enabled": self.enabled,
            "project_root": self.cwd,
            "documents": int(doc_count),
            "chunks": int(chunk_count),
            "last_query": self._last_query,
            "last_sources": len(self._last_results),
            "last_metrics": (
                {
                    "hit_at_k": float(last_metric[0]),
                    "grounding_score": float(last_metric[1]),
                    "citation_coverage": float(last_metric[2]),
                }
                if last_metric
                else {}
            ),
        }

    def get_last_sources(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for i, r in enumerate(self._last_results, start=1):
            out.append(
                {
                    "id": f"S{i}",
                    "chunk_id": r.chunk_id,
                    "source_path": r.source_path,
                    "score": r.score,
                    "snippet": r.snippet,
                }
            )
        return out

    def benchmark(self, dataset_path: str) -> Dict[str, Any]:
        p = Path(dataset_path).expanduser()
        if not p.is_absolute():
            p = (Path(self.cwd) / p).resolve()
        cases = []
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict) and obj.get("query"):
                    cases.append(obj)
            except Exception:
                continue
        if not cases:
            return {"success": False, "error": f"No valid benchmark rows in {p}"}
        latencies: List[float] = []
        hit_scores: List[float] = []
        factual_scores: List[float] = []
        grounding_scores: List[float] = []
        for c in cases:
            query = str(c.get("query", ""))
            expected_sources = [str(x) for x in c.get("expected_sources", []) if x]
            expected_facts = [str(x) for x in c.get("expected_facts", []) if x]
            t0 = time.time()
            rows = self.retrieve(query)
            lat_ms = (time.time() - t0) * 1000.0
            latencies.append(lat_ms)
            sources = [r.source_path for r in rows]
            if expected_sources:
                hit = 1.0 if any(es in s for es in expected_sources for s in sources) else 0.0
            else:
                hit = 1.0 if rows else 0.0
            hit_scores.append(hit)
            combined = " ".join(r.snippet.lower() for r in rows)
            if expected_facts:
                present = 0
                for ef in expected_facts:
                    toks = set(re.findall(r"[a-zA-Z0-9_\-]{3,}", ef.lower()))
                    if toks and toks.intersection(set(re.findall(r"[a-zA-Z0-9_\-]{3,}", combined))):
                        present += 1
                factual_scores.append(present / max(1, len(expected_facts)))
            else:
                factual_scores.append(hit)
            grounding_scores.append(self._compute_grounding_score(combined, rows))

        p50 = self._percentile(latencies, 50.0)
        p95 = self._percentile(latencies, 95.0)
        hit_at_k = sum(hit_scores) / max(1, len(hit_scores))
        factual = sum(factual_scores) / max(1, len(factual_scores))
        grounding = sum(grounding_scores) / max(1, len(grounding_scores))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO rag_benchmark_runs
                (ts, session_id, project_root, dataset_path, cases, p50_ms, p95_ms, hit_at_k, factual_accuracy, grounding_score, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    time.time(),
                    self._session_id,
                    self.cwd,
                    str(p),
                    len(cases),
                    float(p50),
                    float(p95),
                    float(hit_at_k),
                    float(factual),
                    float(grounding),
                    json.dumps({}),
                ),
            )
        return {
            "success": True,
            "dataset_path": str(p),
            "cases": len(cases),
            "latency_ms": {"p50": p50, "p95": p95},
            "hit_at_k": hit_at_k,
            "factual_accuracy": factual,
            "grounding_score": grounding,
        }

    @staticmethod
    def _percentile(values: List[float], q: float) -> float:
        if not values:
            return 0.0
        vals = sorted(values)
        if len(vals) == 1:
            return float(vals[0])
        pos = (len(vals) - 1) * (q / 100.0)
        lo = int(pos)
        hi = min(len(vals) - 1, lo + 1)
        frac = pos - lo
        return float(vals[lo] * (1.0 - frac) + vals[hi] * frac)

    def _iter_files(self, root: Path) -> Iterable[Path]:
        exts = set(self._cfg("ingestion.extensions", [".md", ".markdown", ".txt", ".py", ".rst"]))
        for p in root.rglob("*"):
            if p.is_file() and p.suffix.lower() in exts:
                yield p

    def _read_file(self, path: Path) -> str:
        if path.suffix.lower() == ".pdf" and bool(self._cfg("ingestion.pdf_enabled", False)):
            try:
                from pypdf import PdfReader  # type: ignore

                reader = PdfReader(str(path))
                return "\n".join((pg.extract_text() or "") for pg in reader.pages)
            except Exception:
                return ""
        return path.read_text(encoding="utf-8", errors="ignore")

    def _ingest_one(self, path: Path, *, force: bool = False) -> int:
        text = self._read_file(path).strip()
        if not text:
            return -1
        doc_id = hashlib.sha256(str(path).encode("utf-8")).hexdigest()
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        now = time.time()
        with self._connect() as conn:
            row = conn.execute("SELECT content_hash FROM rag_documents WHERE doc_id=?", (doc_id,)).fetchone()
            if row and row[0] == content_hash and not force:
                return 0
            conn.execute("DELETE FROM rag_chunks WHERE doc_id=?", (doc_id,))
            conn.execute(
                """
                INSERT OR REPLACE INTO rag_documents
                (doc_id, project_root, source_path, title, content_hash, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (doc_id, self.cwd, str(path), path.name, content_hash, now),
            )
            chunks = self._chunk_by_type(text, path.suffix.lower())
            for idx, item in enumerate(chunks):
                chunk = item["text"].strip()
                if not chunk:
                    continue
                chunk_id = hashlib.sha256(f"{doc_id}:{idx}:{chunk}".encode("utf-8")).hexdigest()[:24]
                conn.execute(
                    """
                    INSERT OR REPLACE INTO rag_chunks
                    (chunk_id, doc_id, project_root, source_path, chunk_index, chunk_type, text, token_estimate, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk_id,
                        doc_id,
                        self.cwd,
                        str(path),
                        idx,
                        item.get("type", "text"),
                        chunk,
                        max(1, len(chunk) // 4),
                        now,
                    ),
                )
                vec = self._embed_text(chunk)
                if vec:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO rag_embeddings
                        (chunk_id, dim, vector_json, updated_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (chunk_id, len(vec), json.dumps(vec), now),
                    )
        return len(chunks)

    def _chunk_by_type(self, text: str, suffix: str) -> List[Dict[str, str]]:
        if suffix in (".md", ".markdown"):
            return self._chunk_markdown(text)
        if suffix == ".pdf":
            return self._chunk_pdf_like(text)
        if suffix in (".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs"):
            return self._chunk_code(text)
        return self._chunk_fixed(text, int(self._cfg("chunking.default_size", 900)), "text")

    def _chunk_markdown(self, text: str) -> List[Dict[str, str]]:
        parts: List[Dict[str, str]] = []
        code_blocks = _CODE_FENCE_RE.findall(text)
        for b in code_blocks:
            if b.strip():
                parts.append({"type": "code_block", "text": b.strip()})
        table_blocks = _TABLE_ROW_RE.findall(text)
        for b in table_blocks:
            if b.strip():
                parts.append({"type": "table", "text": b.strip()})
        sections = _MD_HEADER_RE.split(text)
        headers = _MD_HEADER_RE.findall(text)
        if sections and sections[0].strip():
            parts.extend(self._chunk_fixed(sections[0], int(self._cfg("chunking.markdown_size", 1100)), "markdown"))
        for i, body in enumerate(sections[1:]):
            h = headers[i] if i < len(headers) else "Section"
            combined = f"{h}\n{body}".strip()
            parts.extend(self._chunk_fixed(combined, int(self._cfg("chunking.markdown_size", 1100)), "markdown_section"))
        return parts

    def _chunk_pdf_like(self, text: str) -> List[Dict[str, str]]:
        table_rows = _TABLE_ROW_RE.findall(text)
        parts = [{"type": "pdf_table", "text": row.strip()} for row in table_rows if row.strip()]
        stripped = _TABLE_ROW_RE.sub("\n", text)
        parts.extend(self._chunk_fixed(stripped, int(self._cfg("chunking.pdf_size", 1200)), "pdf_text"))
        return parts

    def _chunk_code(self, text: str) -> List[Dict[str, str]]:
        blocks = re.split(r"(?=^\s*(def |class |function |export\s+function ))", text, flags=re.MULTILINE)
        parts: List[Dict[str, str]] = []
        for b in blocks:
            if not b or not b.strip():
                continue
            if len(b) < 1600:
                parts.append({"type": "code_unit", "text": b.strip()})
            else:
                parts.extend(self._chunk_fixed(b, int(self._cfg("chunking.code_size", 1000)), "code_chunk"))
        return parts

    def _chunk_fixed(self, text: str, size: int, ctype: str) -> List[Dict[str, str]]:
        overlap = int(self._cfg("chunking.overlap", 120))
        size = max(200, size)
        step = max(1, size - max(0, overlap))
        out = []
        for i in range(0, len(text), step):
            ch = text[i : i + size].strip()
            if ch:
                out.append({"type": ctype, "text": ch})
        return out

    def _embed_text(self, text: str) -> Optional[List[float]]:
        if self.embedding_provider != "sentence_transformers":
            return None
        try:
            if self._embedding_model_instance is None:
                from sentence_transformers import SentenceTransformer  # type: ignore

                self._embedding_model_instance = SentenceTransformer(self.embedding_model)
            vec = self._embedding_model_instance.encode([text], normalize_embeddings=True)[0]
            return [float(x) for x in vec]
        except Exception:
            return None

    def _retrieve_sqlite_vec(self, query: str, top_k: int) -> List[RetrievedChunk]:
        qvec = self._embed_text(query)
        if not qvec:
            return []
        # Preferred path: real sqlite-vec KNN in SQLite.
        knn = self._retrieve_with_sqlite_vec_knn(qvec, top_k)
        if knn:
            return knn
        # Fallback path: cosine in Python over persisted embeddings.
        scored: List[tuple[float, str]] = []
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT e.chunk_id, e.vector_json
                FROM rag_embeddings e
                JOIN rag_chunks c ON c.chunk_id=e.chunk_id
                WHERE c.project_root=?
                """,
                (self.cwd,),
            ).fetchall()
            for chunk_id, vector_json in rows:
                try:
                    v = json.loads(vector_json)
                    score = self._cosine(qvec, v)
                    scored.append((score, chunk_id))
                except Exception:
                    continue
            scored.sort(key=lambda x: x[0], reverse=True)
            ids = [cid for _, cid in scored[:top_k]]
            if not ids:
                return []
            placeholders = ",".join("?" for _ in ids)
            lookup = conn.execute(
                f"SELECT chunk_id, source_path, text FROM rag_chunks WHERE chunk_id IN ({placeholders})",
                tuple(ids),
            ).fetchall()
        by_id = {cid: (sp, txt) for cid, sp, txt in lookup}
        out: List[RetrievedChunk] = []
        for score, cid in scored[:top_k]:
            if cid not in by_id:
                continue
            sp, txt = by_id[cid]
            out.append(
                RetrievedChunk(
                    chunk_id=cid,
                    source_path=sp,
                    title=Path(sp).name,
                    snippet=(txt[:360] + "...") if len(txt) > 360 else txt,
                    score=float(score),
                )
            )
        return out

    def _retrieve_with_sqlite_vec_knn(self, qvec: List[float], top_k: int) -> List[RetrievedChunk]:
        try:
            with self._connect() as conn:
                if not self._load_sqlite_vec_extension(conn):
                    return []
                dim = len(qvec)
                conn.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS rag_vec_index USING vec0(embedding float[{dim}], chunk_id text)")
                conn.execute("DELETE FROM rag_vec_index")
                rows = conn.execute(
                    """
                    SELECT e.chunk_id, e.vector_json
                    FROM rag_embeddings e
                    JOIN rag_chunks c ON c.chunk_id=e.chunk_id
                    WHERE c.project_root=? AND e.dim=?
                    """,
                    (self.cwd, dim),
                ).fetchall()
                if not rows:
                    return []
                for chunk_id, vector_json in rows:
                    conn.execute(
                        "INSERT INTO rag_vec_index (embedding, chunk_id) VALUES (?, ?)",
                        (vector_json, chunk_id),
                    )
                qjson = json.dumps(qvec)
                knn = conn.execute(
                    """
                    SELECT chunk_id, distance
                    FROM rag_vec_index
                    WHERE embedding MATCH ?
                    ORDER BY distance
                    LIMIT ?
                    """,
                    (qjson, int(top_k)),
                ).fetchall()
                if not knn:
                    return []
                out: List[RetrievedChunk] = []
                for chunk_id, distance in knn:
                    row = conn.execute(
                        "SELECT source_path, text FROM rag_chunks WHERE chunk_id=?",
                        (chunk_id,),
                    ).fetchone()
                    if not row:
                        continue
                    source_path, text = row
                    score = 1.0 / (1.0 + float(distance))
                    out.append(
                        RetrievedChunk(
                            chunk_id=str(chunk_id),
                            source_path=str(source_path),
                            title=Path(str(source_path)).name,
                            snippet=(text[:360] + "...") if len(text) > 360 else text,
                            score=score,
                        )
                    )
                return out
        except Exception:
            return []

    def _load_sqlite_vec_extension(self, conn: sqlite3.Connection) -> bool:
        try:
            import sqlite_vec  # type: ignore

            if hasattr(sqlite_vec, "load"):
                sqlite_vec.load(conn)
                return True
            if hasattr(sqlite_vec, "loadable_path"):
                conn.enable_load_extension(True)
                conn.load_extension(sqlite_vec.loadable_path())
                return True
        except Exception:
            return False
        return False

    @staticmethod
    def _cosine(a: List[float], b: List[float]) -> float:
        if not a or not b or len(a) != len(b):
            return 0.0
        dot = 0.0
        na = 0.0
        nb = 0.0
        for x, y in zip(a, b):
            dot += x * y
            na += x * x
            nb += y * y
        if na <= 0 or nb <= 0:
            return 0.0
        return dot / ((na ** 0.5) * (nb ** 0.5))

    def _retrieve_haystack_bm25(self, query: str, top_k: int) -> List[RetrievedChunk]:
        try:
            from haystack import Document  # type: ignore
            from haystack.components.retrievers.in_memory import InMemoryBM25Retriever  # type: ignore
            from haystack.document_stores.in_memory import InMemoryDocumentStore  # type: ignore
        except Exception:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT chunk_id, source_path, text FROM rag_chunks WHERE project_root=?",
                (self.cwd,),
            ).fetchall()
        docs = [Document(content=t, meta={"chunk_id": cid, "source_path": sp}) for cid, sp, t in rows]
        if not docs:
            return []
        store = InMemoryDocumentStore()
        store.write_documents(docs)
        retriever = InMemoryBM25Retriever(document_store=store, top_k=top_k)
        out_docs = retriever.run(query=query).get("documents", [])
        out: List[RetrievedChunk] = []
        for d in out_docs:
            cid = str((d.meta or {}).get("chunk_id", ""))
            sp = str((d.meta or {}).get("source_path", ""))
            txt = d.content or ""
            out.append(
                RetrievedChunk(
                    chunk_id=cid,
                    source_path=sp,
                    title=Path(sp).name if sp else "",
                    snippet=(txt[:360] + "...") if len(txt) > 360 else txt,
                    score=float(getattr(d, "score", 0.0) or 0.0),
                )
            )
        return out

    def _retrieve_lexical(self, query: str, top_k: int) -> List[RetrievedChunk]:
        terms = [t for t in re.findall(r"[a-zA-Z0-9_\-]{2,}", query.lower()) if t]
        if not terms:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT chunk_id, source_path, text FROM rag_chunks WHERE project_root=?",
                (self.cwd,),
            ).fetchall()
        scored: List[RetrievedChunk] = []
        for cid, sp, txt in rows:
            low = (txt or "").lower()
            score = 0.0
            for t in terms:
                c = low.count(t)
                if c:
                    score += 1.0 + min(c, 6) * 0.2
            if score <= 0:
                continue
            scored.append(
                RetrievedChunk(
                    chunk_id=cid,
                    source_path=sp,
                    title=Path(sp).name,
                    snippet=(txt[:360] + "...") if len(txt) > 360 else txt,
                    score=score,
                )
            )
        scored.sort(key=lambda x: x.score, reverse=True)
        return scored[:top_k]

    def _rerank_semantic(self, query: str, rows: List[RetrievedChunk]) -> List[RetrievedChunk]:
        if not rows:
            return rows
        # Optional cross-encoder rerank (semantic). Fallback to overlap heuristic.
        try:
            from sentence_transformers import CrossEncoder  # type: ignore

            model_name = str(self._cfg("reranker.model", "cross-encoder/ms-marco-MiniLM-L-6-v2"))
            model = CrossEncoder(model_name)
            pairs = [[query, r.snippet] for r in rows]
            scores = model.predict(pairs)
            for r, s in zip(rows, scores):
                r.score = float(s)
            rows.sort(key=lambda x: x.score, reverse=True)
            return rows[: self.top_k]
        except Exception:
            qterms = set(re.findall(r"[a-zA-Z0-9_\-]{2,}", query.lower()))
            for r in rows:
                terms = set(re.findall(r"[a-zA-Z0-9_\-]{2,}", r.snippet.lower()))
                r.score = float(r.score) + 0.05 * len(qterms.intersection(terms))
            rows.sort(key=lambda x: x.score, reverse=True)
            return rows[: self.top_k]

    def _compute_retrieval_metrics(self, query: str, rows: List[RetrievedChunk]) -> Dict[str, float]:
        terms = set(re.findall(r"[a-zA-Z0-9_\-]{2,}", (query or "").lower()))
        hit = 0.0
        if terms and rows:
            for r in rows:
                if terms.intersection(set(re.findall(r"[a-zA-Z0-9_\-]{2,}", r.snippet.lower()))):
                    hit = 1.0
                    break
        return {"hit_at_k": hit}

    def _compute_grounding_score(self, response: str, rows: List[RetrievedChunk]) -> float:
        if not response or not rows:
            return 0.0
        r_terms = set(re.findall(r"[a-zA-Z0-9_\-]{3,}", response.lower()))
        if not r_terms:
            return 0.0
        evidence_terms: set[str] = set()
        for r in rows:
            evidence_terms.update(re.findall(r"[a-zA-Z0-9_\-]{3,}", r.snippet.lower()))
        overlap = len(r_terms.intersection(evidence_terms))
        return float(min(1.0, overlap / max(1, len(r_terms))))

    def _compute_citation_coverage(self, response: str, rows: List[RetrievedChunk]) -> float:
        if not response or not rows:
            return 0.0
        cited = set(re.findall(r"\[S(\d+)\]", response))
        if not cited:
            return 0.0
        return float(min(1.0, len(cited) / max(1, len(rows))))

    def _log_stage(self, query: str, stage: str, rows: List[RetrievedChunk]) -> None:
        now = time.time()
        with self._connect() as conn:
            if not rows:
                conn.execute(
                    """
                    INSERT INTO rag_retrieval_log
                    (ts, session_id, project_root, query, stage, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (now, self._session_id, self.cwd, query, stage, json.dumps({"empty": True})),
                )
                return
            for i, r in enumerate(rows):
                conn.execute(
                    """
                    INSERT INTO rag_retrieval_log
                    (ts, session_id, project_root, query, stage, chunk_id, source_path, score, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        now,
                        self._session_id,
                        self.cwd,
                        query,
                        stage,
                        r.chunk_id,
                        r.source_path,
                        float(r.score),
                        json.dumps({"rank": i + 1}),
                    ),
                )
