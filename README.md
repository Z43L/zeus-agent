<p align="center">
  <img src="assets/banner.png" alt="Zeus Agent" width="100%">
</p>

# Zeus Agent ☤

<p align="center">
  <a href="https://zeus-agent.nousresearch.com/docs/"><img src="https://img.shields.io/badge/Docs-zeus--agent.nousresearch.com-FFD700?style=for-the-badge" alt="Documentation"></a>
  <a href="https://discord.gg/NousResearch"><img src="https://img.shields.io/badge/Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Discord"></a>
  <a href="https://github.com/Z43L/zeus-agent/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License: MIT"></a>
  <a href="https://nousresearch.com"><img src="https://img.shields.io/badge/Built%20by-Nous%20Research-blueviolet?style=for-the-badge" alt="Built by Nous Research"></a>
</p>

**The self-improving AI agent built by [Nous Research](https://nousresearch.com).** It's the only agent with a built-in learning loop — it creates skills from experience, improves them during use, nudges itself to persist knowledge, searches its own past conversations, and builds a deepening model of who you are across sessions. Run it on a $5 VPS, a GPU cluster, or serverless infrastructure that costs nearly nothing when idle. It's not tied to your laptop — talk to it from Telegram while it works on a cloud VM.

Use any model you want — [Nous Portal](https://portal.nousresearch.com), [OpenRouter](https://openrouter.ai) (200+ models), [NVIDIA NIM](https://build.nvidia.com) (Nemotron), [Xiaomi MiMo](https://platform.xiaomimimo.com), [z.ai/GLM](https://z.ai), [Kimi/Moonshot](https://platform.moonshot.ai), [MiniMax](https://www.minimax.io), [Hugging Face](https://huggingface.co), OpenAI, or your own endpoint. Switch with `zeus model` — no code changes, no lock-in.

## Proyecto Base y Objetivo Acordado

Zeus Agent es una **modificación y mejora de Hermes Agent**. Partimos del core
estable de Hermes y lo evolucionamos con foco en identidad propia, experiencia
de uso más profesional y arquitectura local-first de máxima eficiencia.

### Stack base acordado (potencia + huella mínima, sin Docker)

- `sqlite-vec`
- `Haystack + LlamaIndex`
- `Hindsight + DSPy`
- `GraphRAG` en fase avanzada y uso selectivo (solo donde aporte)
- Instalación en flujo único de setup

### Mejoras principales aplicadas / en curso

1. **Fase 0 — Rebranding Hermes -> Zeus**
   Renombrado de branding, UI, ayudas y documentación pública para eliminar
   referencias visibles a Hermes, manteniendo compatibilidad temporal con
   aliases internos.
2. **Fase 1 — Rediseño UI Web**
   Sistema visual profesional y minimalista en azul, design tokens
   centralizados, layout limpio, estados UX completos y responsive real.
3. **Fase 2 — Rediseño TUI estilo CodexCLI**
   Nueva identidad Zeus con rayo ASCII, jerarquía visual más legible, menor
   ruido visual y tema azul minimal (claro/oscuro).
4. **Fase 3 — Setup unificado “cero Docker”**
   Script único para preparar entorno, dependencias y validaciones, incluyendo
   instalación de `sqlite-vec` y chequeo final con `zeus doctor`.
5. **Fase 4 — Núcleo de datos mínimo y potente**
   Persistencia principal en SQLite con índice vectorial local (`sqlite-vec`)
   y esquema versionado: `documents`, `chunks`, `embeddings`,
   `retrieval_logs`, `memory_events`, `eval_runs`.
6. **Fase 5 — RAG v1 (Haystack + LlamaIndex)**
   Pipeline completo de ingestión/retrieval con trazabilidad de top-k, scores y
   fuentes en SQLite, priorizando respuestas con citas.
7. **Fase 6 — Memoria y automejora v1 (Hindsight + DSPy)**
   Memoria por sesión/perfil y bucle offline de mejora con evaluación y
   umbrales para evitar regresiones.
8. **Fase 7 — Evaluación y calidad continua**
   Benchmarks locales (exactitud, grounding, latencia, coste) y gates de
   release para publicar solo cuando la calidad mejora.
9. **Fase 8 — GraphRAG v2 selectivo**
   Router dual: RAG clásico por defecto y GraphRAG en dominios relacionales,
   activado solo cuando supera al baseline.

### Arquitectura objetivo (resumen)

- **Core:** Zeus Agent + tool orchestration actual
- **Storage:** SQLite + `sqlite-vec`
- **RAG:** Haystack pipeline + conectores LlamaIndex
- **Memory:** Hindsight
- **Optimization:** DSPy
- **Advanced:** Router GraphRAG selectivo

<table>
<tr><td><b>A real terminal interface</b></td><td>Full TUI with multiline editing, slash-command autocomplete, conversation history, interrupt-and-redirect, and streaming tool output.</td></tr>
<tr><td><b>Lives where you do</b></td><td>Telegram, Discord, Slack, WhatsApp, Signal, and CLI — all from a single gateway process. Voice memo transcription, cross-platform conversation continuity.</td></tr>
<tr><td><b>A closed learning loop</b></td><td>Agent-curated memory with periodic nudges. Autonomous skill creation after complex tasks. Skills self-improve during use. FTS5 session search with LLM summarization for cross-session recall. <a href="https://github.com/plastic-labs/honcho">Honcho</a> dialectic user modeling. Compatible with the <a href="https://agentskills.io">agentskills.io</a> open standard.</td></tr>
<tr><td><b>Scheduled automations</b></td><td>Built-in cron scheduler with delivery to any platform. Daily reports, nightly backups, weekly audits — all in natural language, running unattended.</td></tr>
<tr><td><b>Delegates and parallelizes</b></td><td>Spawn isolated subagents for parallel workstreams. Write Python scripts that call tools via RPC, collapsing multi-step pipelines into zero-context-cost turns.</td></tr>
<tr><td><b>Runs anywhere, not just your laptop</b></td><td>Six terminal backends — local, Docker, SSH, Daytona, Singularity, and Modal. Daytona and Modal offer serverless persistence — your agent's environment hibernates when idle and wakes on demand, costing nearly nothing between sessions. Run it on a $5 VPS or a GPU cluster.</td></tr>
<tr><td><b>Research-ready</b></td><td>Batch trajectory generation, Atropos RL environments, trajectory compression for training the next generation of tool-calling models.</td></tr>
</table>

---

## Quick Install

```bash
curl -fsSL https://raw.githubusercontent.com/Z43L/zeus-agent/main/scripts/install.sh | bash
```

Works on Linux, macOS, WSL2, and Android via Termux. The installer handles the platform-specific setup for you.

> **Android / Termux:** The tested manual path is documented in the [Termux guide](https://zeus-agent.nousresearch.com/docs/getting-started/termux). On Termux, Zeus installs a curated `.[termux]` extra because the full `.[all]` extra currently pulls Android-incompatible voice dependencies.
>
> **Windows:** Native Windows is not supported. Please install [WSL2](https://learn.microsoft.com/en-us/windows/wsl/install) and run the command above.

After installation:

```bash
source ~/.bashrc    # reload shell (or: source ~/.zshrc)
zeus              # start chatting!
```

---

## Getting Started

```bash
zeus              # Interactive CLI — start a conversation
zeus model        # Choose your LLM provider and model
zeus tools        # Configure which tools are enabled
zeus config set   # Set individual config values
zeus gateway      # Start the messaging gateway (Telegram, Discord, etc.)
zeus setup        # Run the full setup wizard (configures everything at once)
zeus claw migrate # Migrate from OpenClaw (if coming from OpenClaw)
zeus update       # Update to the latest version
zeus doctor       # Diagnose any issues
```

📖 **[Full documentation →](https://zeus-agent.nousresearch.com/docs/)**

## RAG v1 (Local-First)

Zeus includes a local-first RAG pipeline with traceable retrieval evidence and source-cited responses.

### What it does

- **Ingestion pipeline** for files/directories with incremental re-indexing.
- **Structured chunking by type**:
  - Markdown: headers, code fences, and table rows.
  - Code files: function/class-oriented chunking plus fallback chunk windows.
  - PDF text (optional): text + table-like row extraction.
- **Vector retrieval** with embeddings + sqlite-backed storage:
  - Primary: vector retrieval with `sqlite-vec` when available.
  - Fallback: Haystack BM25 retriever, then lexical scoring.
- **Optional semantic rerank**:
  - Cross-encoder reranking (if installed), with safe heuristic fallback.
- **Source citations** appended to final answers (`[S1]`, `[S2]`, ...).
- **Evidence and metrics logging in SQLite** for reproducibility and auditing.

### Configuration (`config.yaml`)

RAG settings live under `rag:` and support project-level overrides.

```yaml
rag:
  enabled: true
  store_dir: rag
  project_overrides: {}

  ingestion:
    extensions: [".md", ".markdown", ".txt", ".rst", ".py"]
    pdf_enabled: false
    ingest_on_turn: false

  chunking:
    default_size: 800
    markdown_size: 1000
    code_size: 1000
    pdf_size: 1200
    overlap: 120

  embeddings:
    provider: sentence_transformers
    model: all-MiniLM-L6-v2

  retrieval:
    top_k: 5
    fallback_top_k: 8

  reranker:
    enabled: true
    model: cross-encoder/ms-marco-MiniLM-L-6-v2

  citations:
    enabled: true
    max_sources: 5
```

### Slash commands

- `/rag status` — show index size, last query, and latest RAG metrics.
- `/rag last-sources` — inspect retrieved chunks used for the last response.
- `/rag ingest [path] [--force]` — incremental indexing (manual, recommended).
- `/rag benchmark [dataset.jsonl]` — run benchmark and report:
  - latency `P50/P95`
  - `hit@k`
  - `factual_accuracy`
  - `grounding_score`

### Benchmark dataset format

`/rag benchmark` expects JSONL (one JSON object per line):

```json
{"query":"How to run tests?","expected_sources":["AGENTS.md"],"expected_facts":["scripts/run_tests.sh"]}
{"query":"Where are logs stored?","expected_sources":["AGENTS.md"],"expected_facts":["~/.hermes/logs","agent.log","errors.log"]}
```

- `query` is required.
- `expected_sources` and `expected_facts` are optional but strongly recommended for meaningful scoring.
- Example file: `rag-benchmark.example.jsonl`.

### Storage and traceability

RAG data is stored in `rag/rag.sqlite` under your active Hermes home (or your configured `rag.store_dir`), including:

- document/chunk index tables
- embedding table
- retrieval evidence logs per stage
- turn-level RAG metrics
- benchmark run summaries

## Local Data Nucleus (SQLite + sqlite-vec)

Zeus ships a local persistence layer built on SQLite with the ``sqlite-vec``
extension for vector search. It lives under ``~/.zeus/data/zeus_local.db``
(profile-aware via ``get_hermes_home()``) and provides versioned migrations,
thread-safe connections, and repository-style data access.

### Schema

| Table | Purpose |
|-------|---------|
| ``documents`` | Ingested file metadata (source, uri, checksum, JSON metadata) |
| ``chunks`` | Text segments with FK to documents, ordered by chunk index |
| ``embeddings`` | Float32 embedding vectors with model name and dimension |
| ``retrieval_logs`` | Append-only audit trail: query → top-k results → latency |
| ``memory_events`` | Agent memory events keyed by session and kind |
| ``eval_runs`` | Evaluation run tracking with per-suite JSON scores |
| ``_schema_version`` | Migration version tracking |

### Vector Search

The ``EmbeddingRepository`` supports two distance functions via sqlite-vec:

- ``search_cosine()`` — cosine similarity (lower distance = more similar)
- ``search_l2()`` — Euclidean (L2) distance

Optional ``model`` parameter filters results to embeddings from a specific
model, useful when mixing multiple embedding providers.

### Data Access Layer

Six repository classes in ``agent/storage/repositories.py`` provide typed
read/write access:

- ``DocumentRepository`` — upsert with idempotent uri matching,
  lookup by uri, checksum, or id; paginated listing
- ``ChunkRepository`` — single and bulk insert (transactional),
  document-scoped queries, LIKE-based text search
- ``EmbeddingRepository`` — create, get-by-chunk, vector search with
  cosine or L2 distance
- ``RetrievalLogRepository`` — append-only query logging with
  JSON-serialized top-k results and latency
- ``MemoryEventRepository`` — session-scoped and kind-scoped queries
- ``EvalRunRepository`` — suite-scoped queries with ``list_suites()``

### Database Manager

``agent/storage/database.py`` provides ``DatabaseManager`` (singleton via
``get_db_manager()``) with:

- **WAL journal mode** for concurrent reads during writes
- **Foreign key enforcement** with CASCADE deletes
- **Versioned migrator** — bump ``_SCHEMA_VERSION`` and add SQL steps to
  ``_MIGRATIONS`` for forward-only migrations
- **Thread-safe contexts** — ``get_conn()`` for auto-commit reads,
  ``transaction()`` for explicit ``BEGIN IMMEDIATE`` write locks
- **Profile-safe paths** — always uses ``get_hermes_home()`` so each
  profile gets its own database

## CLI vs Messaging Quick Reference

Zeus has two entry points: start the terminal UI with `zeus`, or run the gateway and talk to it from Telegram, Discord, Slack, WhatsApp, Signal, or Email. Once you're in a conversation, many slash commands are shared across both interfaces.

| Action | CLI | Messaging platforms |
|---------|-----|---------------------|
| Start chatting | `zeus` | Run `zeus gateway setup` + `zeus gateway start`, then send the bot a message |
| Start fresh conversation | `/new` or `/reset` | `/new` or `/reset` |
| Change model | `/model [provider:model]` | `/model [provider:model]` |
| Set a personality | `/personality [name]` | `/personality [name]` |
| Retry or undo the last turn | `/retry`, `/undo` | `/retry`, `/undo` |
| Compress context / check usage | `/compress`, `/usage`, `/insights [--days N]` | `/compress`, `/usage`, `/insights [days]` |
| Browse skills | `/skills` or `/<skill-name>` | `/<skill-name>` |
| Interrupt current work | `Ctrl+C` or send a new message | `/stop` or send a new message |
| Platform-specific status | `/platforms` | `/status`, `/sethome` |

For the full command lists, see the [CLI guide](https://zeus-agent.nousresearch.com/docs/user-guide/cli) and the [Messaging Gateway guide](https://zeus-agent.nousresearch.com/docs/user-guide/messaging).

---

## Documentation

All documentation lives at **[zeus-agent.nousresearch.com/docs](https://zeus-agent.nousresearch.com/docs/)**:

| Section | What's Covered |
|---------|---------------|
| [Quickstart](https://zeus-agent.nousresearch.com/docs/getting-started/quickstart) | Install → setup → first conversation in 2 minutes |
| [CLI Usage](https://zeus-agent.nousresearch.com/docs/user-guide/cli) | Commands, keybindings, personalities, sessions |
| [Configuration](https://zeus-agent.nousresearch.com/docs/user-guide/configuration) | Config file, providers, models, all options |
| [Messaging Gateway](https://zeus-agent.nousresearch.com/docs/user-guide/messaging) | Telegram, Discord, Slack, WhatsApp, Signal, Home Assistant |
| [Security](https://zeus-agent.nousresearch.com/docs/user-guide/security) | Command approval, DM pairing, container isolation |
| [Tools & Toolsets](https://zeus-agent.nousresearch.com/docs/user-guide/features/tools) | 40+ tools, toolset system, terminal backends |
| [Skills System](https://zeus-agent.nousresearch.com/docs/user-guide/features/skills) | Procedural memory, Skills Hub, creating skills |
| [Memory](https://zeus-agent.nousresearch.com/docs/user-guide/features/memory) | Persistent memory, user profiles, best practices |
| [MCP Integration](https://zeus-agent.nousresearch.com/docs/user-guide/features/mcp) | Connect any MCP server for extended capabilities |
| [Cron Scheduling](https://zeus-agent.nousresearch.com/docs/user-guide/features/cron) | Scheduled tasks with platform delivery |
| [Context Files](https://zeus-agent.nousresearch.com/docs/user-guide/features/context-files) | Project context that shapes every conversation |
| [Architecture](https://zeus-agent.nousresearch.com/docs/developer-guide/architecture) | Project structure, agent loop, key classes |
| [Contributing](https://zeus-agent.nousresearch.com/docs/developer-guide/contributing) | Development setup, PR process, code style |
| [CLI Reference](https://zeus-agent.nousresearch.com/docs/reference/cli-commands) | All commands and flags |
| [Environment Variables](https://zeus-agent.nousresearch.com/docs/reference/environment-variables) | Complete env var reference |

---

## Migrating from OpenClaw

If you're coming from OpenClaw, Zeus can automatically import your settings, memories, skills, and API keys.

**During first-time setup:** The setup wizard (`zeus setup`) automatically detects `~/.openclaw` and offers to migrate before configuration begins.

**Anytime after install:**

```bash
zeus claw migrate              # Interactive migration (full preset)
zeus claw migrate --dry-run    # Preview what would be migrated
zeus claw migrate --preset user-data   # Migrate without secrets
zeus claw migrate --overwrite  # Overwrite existing conflicts
```

What gets imported:
- **SOUL.md** — persona file
- **Memories** — MEMORY.md and USER.md entries
- **Skills** — user-created skills → `~/.zeus/skills/openclaw-imports/`
- **Command allowlist** — approval patterns
- **Messaging settings** — platform configs, allowed users, working directory
- **API keys** — allowlisted secrets (Telegram, OpenRouter, OpenAI, Anthropic, ElevenLabs)
- **TTS assets** — workspace audio files
- **Workspace instructions** — AGENTS.md (with `--workspace-target`)

See `zeus claw migrate --help` for all options, or use the `openclaw-migration` skill for an interactive agent-guided migration with dry-run previews.

---

## Contributing

We welcome contributions! See the [Contributing Guide](https://zeus-agent.nousresearch.com/docs/developer-guide/contributing) for development setup, code style, and PR process.

Quick start for contributors — clone and go with `setup-zeus.sh`:

```bash
git clone https://github.com/Z43L/zeus-agent.git
cd zeus-agent
./setup-zeus.sh     # installs uv, creates venv, installs .[all], symlinks ~/.local/bin/zeus
./zeus              # auto-detects the venv, no need to `source` first
```

Manual path (equivalent to the above):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv venv venv --python 3.11
source venv/bin/activate
uv pip install -e ".[all,dev]"
scripts/run_tests.sh
```

> **RL Training (optional):** The RL/Atropos integration (`environments/`) ships via the `atroposlib` and `tinker` dependencies pulled in by `.[all,dev]` — no submodule setup required.

---

## Community

- 💬 [Discord](https://discord.gg/NousResearch)
- 📚 [Skills Hub](https://agentskills.io)
- 🐛 [Issues](https://github.com/Z43L/zeus-agent/issues)
- 🔌 [HermesClaw](https://github.com/AaronWong1999/hermesclaw) — Community WeChat bridge: Run Zeus Agent and OpenClaw on the same WeChat account.

---

## License

MIT — see [LICENSE](LICENSE).

Built by [Nous Research](https://nousresearch.com).
