"""Read-only exact duplicate-directory analysis using Merkle-style digests."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .directory_models import DirectoryEntry, DuplicateDirectoryGroup
from .hasher import full_sha256
from .scanner import FileRecord

ErrorHandler = Callable[[Path, OSError], None]
ProgressHandler = Callable[..., None]


@dataclass
class _Node:
    entry: DirectoryEntry
    files: list[FileRecord] = field(default_factory=list)
    children: list["_Node"] = field(default_factory=list)
    digest: str | None = None
    size: int = 0
    file_count: int = 0
    subdirectory_count: int = 0
    valid: bool = True


def analyze_directory_duplicates(files: Iterable[FileRecord], directories: Iterable[DirectoryEntry],
                                content_hashes: dict[Path, str],
                                on_error: ErrorHandler | None = None,
                                on_progress: ProgressHandler | None = None) -> list[DuplicateDirectoryGroup]:
    """Find exact directory trees without rehashing already verified file content."""
    nodes = {entry.path: _Node(entry, valid=entry.is_complete) for entry in directories}
    if not nodes:
        return []
    for node in nodes.values():
        parent = nodes.get(node.entry.path.parent)
        if parent is not None:
            parent.children.append(node)
    for record in files:
        parent = nodes.get(record.path.parent)
        if parent is not None:
            parent.files.append(record)
    uncached = [record for record in files if record.path not in content_hashes]
    total_bytes = sum(record.size for record in uncached)
    hashed_bytes = 0
    if on_progress:
        on_progress("directory_start", total_files=len(uncached), total_bytes=total_bytes)
    for record in uncached:
        try:
            def counted_chunk(size: int) -> None:
                nonlocal hashed_bytes
                hashed_bytes += size
                if on_progress:
                    on_progress("directory", hashed_bytes=hashed_bytes, total_bytes=total_bytes)
            content_hashes[record.path] = full_sha256(record.path, on_chunk=counted_chunk)
        except OSError as error:
            if on_error:
                on_error(record.path, error)
    if on_progress:
        on_progress("directory", hashed_bytes=hashed_bytes, total_bytes=total_bytes)
    for node in sorted(nodes.values(), key=lambda item: item.entry.depth, reverse=True):
        digest = hashlib.sha256()
        for record in sorted(node.files, key=lambda item: item.path.name):
            file_digest = content_hashes.get(record.path)
            if file_digest is None:
                node.valid = False
                continue
            digest.update(f"F\0{record.path.name}\0{record.size}\0{file_digest}\n".encode("utf-8"))
            node.size += record.size
            node.file_count += 1
        for child in sorted(node.children, key=lambda item: item.entry.path.name):
            if not child.valid or child.digest is None:
                node.valid = False
                continue
            digest.update(f"D\0{child.entry.path.name}\0{child.digest}\n".encode("utf-8"))
            node.size += child.size
            node.file_count += child.file_count
            node.subdirectory_count += child.subdirectory_count + 1
        if node.valid:
            node.digest = digest.hexdigest()
    by_digest: dict[str, list[_Node]] = defaultdict(list)
    for node in nodes.values():
        if node.valid and node.digest is not None and node.file_count:
            by_digest[node.digest].append(node)
    candidates = {digest: members for digest, members in by_digest.items() if len(members) > 1}
    member_digest = {node.entry.path: digest for digest, members in candidates.items() for node in members}
    results: list[DuplicateDirectoryGroup] = []
    for digest, members in candidates.items():
        parents = {member.entry.path.parent for member in members}
        parent_digests = {member_digest.get(parent) for parent in parents}
        # A group is redundant only when all of its copies occur inside copies
        # of the same already-identical parent tree.
        if len(parent_digests) == 1 and None not in parent_digests and digest not in parent_digests:
            continue
        members.sort(key=lambda item: str(item.entry.path))
        first = members[0]
        results.append(DuplicateDirectoryGroup(
            digest=digest, directories=tuple(member.entry for member in members),
            logical_size=first.size, file_count=first.file_count,
            subdirectory_count=first.subdirectory_count,
        ))
    return sorted(results, key=lambda group: (group.reclaimable, group.logical_size, group.digest), reverse=True)
