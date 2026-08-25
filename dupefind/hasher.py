"""Buffered content hashing helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

CHUNK_SIZE = 1024 * 1024
SAMPLE_SIZE = 64 * 1024


def full_sha256(path: Path, chunk_size: int = CHUNK_SIZE,
                on_chunk: Callable[[int], None] | None = None) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
            if on_chunk:
                on_chunk(len(chunk))
    return digest.hexdigest()


def sample_sha256(path: Path, size: int, sample_size: int = SAMPLE_SIZE) -> str:
    """Hash the whole small file, or its beginning and end for a large file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        first = handle.read(sample_size)
        digest.update(first)
        if size > sample_size:
            handle.seek(max(sample_size, size - sample_size))
            digest.update(handle.read(sample_size))
    return digest.hexdigest()
