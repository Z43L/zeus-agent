"""Local data persistence layer for Zeus Agent.

Provides SQLite-backed storage with sqlite-vec vector search,
versioned migrations, and repository-style data access.
"""

from agent.storage.database import (
    DatabaseManager,
    MigrationError,
    get_db_manager,
)
from agent.storage.repositories import (
    ChunkRepository,
    DocumentRepository,
    EmbeddingRepository,
    EvalRunRepository,
    MemoryEventRepository,
    RetrievalLogRepository,
)

__all__ = [
    "DatabaseManager", "MigrationError", "get_db_manager",
    "DocumentRepository", "ChunkRepository", "EmbeddingRepository",
    "RetrievalLogRepository", "MemoryEventRepository", "EvalRunRepository",
]
