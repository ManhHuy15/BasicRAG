"""Mọi Protocol của dự án nằm dưới package này.

Chia 3 nhóm theo vai trò:
  - repositories : truy cập dữ liệu
  - services     : logic nghiệp vụ
  - components   : công cụ được service dùng (đọc file, cắt chunk)

Re-export hết ở đây để `from interfaces import X` vẫn chạy như cũ — chia file
là để dễ đọc, KHÔNG phải để bắt mọi nơi đổi import.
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
