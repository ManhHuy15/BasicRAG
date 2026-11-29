"""All project Protocols live under this package.

Grouped into 3 categories by responsibility:
  - repositories : data access
  - services     : business logic
  - components   : helpers used by services (file loading, chunking)

Re-exported here so `from interfaces import X` remains stable even when split across files.
"""

from interfaces.components import ChunkerInterface, FileLoaderInterface
from interfaces.repositories import ChunkRepositoryInterface
from interfaces.services import (
    ChatServiceInterface,
    IndexingServiceInterface,
    KnowledgeServiceInterface,
    TrainingServiceInterface,
)

__all__ = [
    # components
    "ChunkerInterface",
    "FileLoaderInterface",
    # repositories
    "ChunkRepositoryInterface",
    # services
    "ChatServiceInterface",
    "IndexingServiceInterface",
    "KnowledgeServiceInterface",
    "TrainingServiceInterface",
]
