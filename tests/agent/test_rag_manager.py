from __future__ import annotations

import sqlite3
from pathlib import Path

from agent.rag_manager import RAGManager, build_rag_context_block


def _cfg(tmp_path: Path) -> dict:
    return {
        "enabled": True,
        "store_dir": str(tmp_path / "rag-store"),
        "ingestion": {"extensions": [".md", ".txt"], "pdf_enabled": False},
        "chunking": {"default_size": 80, "markdown_size": 90, "overlap": 10, "code_size": 90, "pdf_size": 90},
        "retrieval": {"top_k": 3, "fallback_top_k": 4, "enable_rerank": False},
        "reranker": {"enabled": False},
        "embeddings": {"provider": "none"},
        "citations": {"enabled": True, "max_sources": 3},
    }


def test_rag_ingest_and_retrieve_and_citations(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "a.md").write_text("Hermes uses context engines and memory providers.", encoding="utf-8")
    (corpus / "b.txt").write_text("RAG retrieval adds grounding and source citations.", encoding="utf-8")

    mgr = RAGManager(_cfg(tmp_path), cwd=str(corpus))
    mgr.on_session_start("s-1")
    out = mgr.ingest_paths([str(corpus)])
    assert out["ingested_docs"] >= 2
    rows = mgr.retrieve("How does RAG add source citations?")
    assert rows
    payload = mgr.build_context_payload()
    assert "Sources:" in payload
    assert "[S1]" in payload

    final = mgr.append_citations_to_response("RAG can ground answers.")
    assert "Sources:" in final
    assert "[S1]" in final
    metrics = mgr.record_turn_metrics("How does RAG add source citations?", final)
    assert "grounding_score" in metrics
    assert "citation_coverage" in metrics


def test_rag_retrieval_logging_sqlite(tmp_path):
    corpus = tmp_path / "proj"
    corpus.mkdir()
    (corpus / "doc.md").write_text("SQLite evidence logging for retrieval traces.", encoding="utf-8")
    cfg = _cfg(tmp_path)
    mgr = RAGManager(cfg, cwd=str(corpus))
    mgr.on_session_start("session-x")
    mgr.ingest_paths([str(corpus)])
    mgr.retrieve("retrieval traces")

    db = Path(cfg["store_dir"]) / "rag.sqlite"
    with sqlite3.connect(str(db)) as conn:
        count = conn.execute("SELECT COUNT(*) FROM rag_retrieval_log").fetchone()[0]
    assert count > 0


def test_build_rag_context_block():
    block = build_rag_context_block("example evidence")
    assert "<rag-context>" in block
    assert "example evidence" in block


def test_chunking_markdown_code_and_tables(tmp_path):
    corpus = tmp_path / "proj2"
    corpus.mkdir()
    (corpus / "doc.md").write_text(
        "# Title\n\nParagraph.\n\n```python\nprint('x')\n```\n\n|a|b|\n|1|2|\n",
        encoding="utf-8",
    )
    mgr = RAGManager(_cfg(tmp_path), cwd=str(corpus))
    mgr.ingest_paths([str(corpus)])
    status = mgr.get_status()
    assert status["chunks"] > 0


def test_benchmark_report(tmp_path):
    corpus = tmp_path / "benchproj"
    corpus.mkdir()
    (corpus / "doc.md").write_text(
        "The canonical test runner is scripts/run_tests.sh and logs are in ~/.hermes/logs.",
        encoding="utf-8",
    )
    ds = tmp_path / "bench.jsonl"
    ds.write_text(
        "\n".join(
            [
                '{"query":"How to run tests?","expected_sources":["doc.md"],"expected_facts":["scripts/run_tests.sh"]}',
                '{"query":"Where logs?","expected_sources":["doc.md"],"expected_facts":["~/.hermes/logs"]}',
            ]
        ),
        encoding="utf-8",
    )
    mgr = RAGManager(_cfg(tmp_path), cwd=str(corpus))
    mgr.ingest_paths([str(corpus)])
    out = mgr.benchmark(str(ds))
    assert out["success"] is True
    assert out["cases"] == 2
    assert "latency_ms" in out
