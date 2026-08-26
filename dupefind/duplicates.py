"""Staged, read-only duplicate detection and sorting."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .hasher import full_sha256, sample_sha256
from .scanner import FileRecord


@dataclass(frozen=True)
class DuplicateGroup:
    sha256: str
    size: int
    files: tuple[FileRecord, ...]

    @property
    def reclaimable(self) -> int:
        return self.size * (len(self.files) - 1)


ErrorHandler = Callable[[Path, OSError], None]
ProgressHandler = Callable[..., None]


def _buckets(records: Iterable[FileRecord], key):
    groups = defaultdict(list)
    for record in records:
        groups[key(record)].append(record)
    return [group for group in groups.values() if len(group) > 1]


def find_duplicates(records: Iterable[FileRecord], on_error: ErrorHandler | None = None,
                    on_progress: ProgressHandler | None = None,
                    content_hashes: dict[Path, str] | None = None) -> list[DuplicateGroup]:
    """Confirm identity with complete SHA-256 only after cheap candidate stages."""
    size_groups = _buckets(records, lambda record: record.size)
    candidate_total = sum(len(candidates) for candidates in size_groups)
    if on_progress:
        on_progress("candidate_start", total=candidate_total)
    candidates_processed = 0
    sampled: list[list[FileRecord]] = []
    for candidates in size_groups:
        hashes = defaultdict(list)
        for record in candidates:
            try:
                hashes[sample_sha256(record.path, record.size)].append(record)
            except OSError as error:
                if on_error:
                    on_error(record.path, error)
            finally:
                candidates_processed += 1
                if on_progress:
                    on_progress("candidate", processed=candidates_processed, total=candidate_total)
        sampled.extend(group for group in hashes.values() if len(group) > 1)
    total_bytes = sum(record.size for candidates in sampled for record in candidates)
    if on_progress:
        on_progress("verify_start", total_bytes=total_bytes)
    results: list[DuplicateGroup] = []
    hashed_bytes = 0
    groups_confirmed = 0
    for candidates in sampled:
        hashes = defaultdict(list)
        for record in candidates:
            try:
                def counted_chunk(size: int) -> None:
                    nonlocal hashed_bytes
                    hashed_bytes += size
                    if on_progress:
                        on_progress("verify", hashed_bytes=hashed_bytes, total_bytes=total_bytes,
                                    groups_confirmed=groups_confirmed)
                digest = full_sha256(record.path, on_chunk=counted_chunk)
                if content_hashes is not None:
                    content_hashes[record.path] = digest
                hashes[digest].append(record)
            except OSError as error:
                if on_error:
                    on_error(record.path, error)
        confirmed = [DuplicateGroup(digest, candidates[0].size, tuple(group))
                     for digest, group in hashes.items() if len(group) > 1]
        results.extend(confirmed)
        groups_confirmed += len(confirmed)
        if on_progress:
            on_progress("verify", hashed_bytes=hashed_bytes, total_bytes=total_bytes,
                        groups_confirmed=groups_confirmed)
    return results


def _file_date(record: FileRecord) -> float:
    return record.created if record.created is not None else record.modified


def sort_groups(groups: Iterable[DuplicateGroup], sort_by: str = "wasted",
                newest_first: bool = False) -> list[DuplicateGroup]:
    def group_key(group: DuplicateGroup):
        if sort_by == "wasted":
            return group.reclaimable
        if sort_by == "size":
            return group.size
        dates = ([record.modified for record in group.files] if sort_by == "modified"
                 else [_file_date(record) for record in group.files])
        return max(dates)
    ordered = sorted(groups, key=lambda group: (group_key(group), str(group.files[0].path)), reverse=True)
    return [DuplicateGroup(group.sha256, group.size, tuple(sorted(
        group.files, key=lambda record: (_file_date(record), str(record.path)),
        reverse=newest_first))) for group in ordered]
