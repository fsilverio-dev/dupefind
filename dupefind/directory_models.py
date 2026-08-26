"""Typed, read-only directory-analysis records."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DirectoryEntry:
    path: Path
    depth: int
    created: float | None
    modified: float
    is_complete: bool = True


@dataclass(frozen=True)
class EmptyDirectoryRecord:
    path: Path
    depth: int
    created: float | None
    modified: float
    is_leaf_empty: bool
    is_recursively_empty: bool

    @property
    def label(self) -> str:
        return "LEAF EMPTY" if self.is_leaf_empty else "RECURSIVELY EMPTY"


@dataclass(frozen=True)
class DuplicateDirectoryGroup:
    digest: str
    directories: tuple[DirectoryEntry, ...]
    logical_size: int
    file_count: int
    subdirectory_count: int

    @property
    def reclaimable(self) -> int:
        return self.logical_size * (len(self.directories) - 1)
