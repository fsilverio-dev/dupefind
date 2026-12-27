"""Safe recursive regular-file enumeration."""

from __future__ import annotations

import os
import stat
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable

from .directory_models import DirectoryEntry, EmptyDirectoryRecord


@dataclass(frozen=True)
class FileRecord:
    path: Path
    size: int
    created: float | None
    modified: float


ErrorHandler = Callable[[Path, OSError], None]
ProgressHandler = Callable[..., None]


@dataclass
class _DirectoryNode:
    entry: DirectoryEntry
    parent: "_DirectoryNode | None"
    children: list["_DirectoryNode"]
    has_file: bool = False
    has_special_or_excluded_child: bool = False
    accessible: bool = True
    recursively_empty: bool = False


def creation_time(stat_result: os.stat_result) -> float | None:
    """Return a genuine filesystem birth time, never Unix ctime."""
    if sys.platform == "win32":
        return stat_result.st_ctime
    return getattr(stat_result, "st_birthtime", None)


def _name_key(name: str) -> str:
    return name.casefold() if sys.platform == "win32" else name


def _is_system_trash(name: str, include_trash: bool) -> bool:
    """Exclude only Windows' well-defined recycle-bin directory by default."""
    return not include_trash and sys.platform == "win32" and name.casefold() == "$recycle.bin"


def scan_files(root: Path, *, min_size: int = 0, excluded: Iterable[str] = (),
               suffixes: Iterable[str] = (),
               on_error: ErrorHandler | None = None,
               on_progress: ProgressHandler | None = None,
               include_trash: bool = False,
               all_records: list[FileRecord] | None = None,
               directory_entries: list[DirectoryEntry] | None = None,
               empty_directories: list[EmptyDirectoryRecord] | None = None) -> list[FileRecord]:
    # Preserve the caller's absolute Windows path spelling. Path.resolve()
    # may convert a long user-directory component to an 8.3 alias, while
    # scandir and callers retain the long spelling.
    root = root.expanduser().absolute()
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")
    excluded_names = {_name_key(name) for name in excluded}
    candidate_suffixes = tuple(suffix.casefold() for suffix in suffixes)
    records: list[FileRecord] = []
    discovered_bytes = 0
    root_metadata = root.stat()
    root_node = _DirectoryNode(DirectoryEntry(
        path=root.absolute(), depth=0, created=creation_time(root_metadata), modified=root_metadata.st_mtime,
    ), None, [])
    nodes = [root_node]
    pending = [root_node]
    while pending:
        node = pending.pop()
        directory = node.entry.path
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    # Keep every discovered path in the same spelling as the
                    # resolved scan root. On Windows, DirEntry.path can expand
                    # a short (8.3) ancestor while the root retains it.
                    path = directory / entry.name
                    try:
                        if entry.is_symlink():
                            node.has_special_or_excluded_child = True
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if _name_key(entry.name) in excluded_names or _is_system_trash(entry.name, include_trash):
                                node.has_special_or_excluded_child = True
                                continue
                            metadata = entry.stat(follow_symlinks=False)
                            # Path.is_junction is unavailable on Python 3.11.
                            # A Windows mount-point reparse tag identifies junctions.
                            if getattr(metadata, "st_reparse_tag", None) == getattr(
                                stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003
                            ):
                                node.has_special_or_excluded_child = True
                                continue
                            child = _DirectoryNode(DirectoryEntry(
                                path=path.absolute(), depth=node.entry.depth + 1,
                                created=creation_time(metadata), modified=metadata.st_mtime,
                            ), node, [])
                            node.children.append(child)
                            nodes.append(child)
                            pending.append(child)
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            node.has_special_or_excluded_child = True
                            continue
                        metadata = entry.stat(follow_symlinks=False)
                        node.has_file = True
                        record = FileRecord(
                            path=path.absolute(), size=metadata.st_size,
                            created=creation_time(metadata), modified=metadata.st_mtime,
                        )
                        if all_records is not None:
                            all_records.append(record)
                        matches_suffix = not candidate_suffixes or entry.name.casefold().endswith(candidate_suffixes)
                        if matches_suffix and record.size >= min_size:
                            discovered_bytes += metadata.st_size
                            records.append(record)
                            if on_progress:
                                on_progress("discover", files=len(records),
                                            bytes=discovered_bytes)
                    except OSError as error:
                        node.has_special_or_excluded_child = True
                        if on_error:
                            on_error(path, error)
        except OSError as error:
            if node.parent is None:
                raise
            node.accessible = False
            node.parent.has_special_or_excluded_child = True
            if on_error:
                on_error(directory, error)
    for node in sorted(nodes, key=lambda item: item.entry.depth, reverse=True):
        complete = (node.accessible and not node.has_special_or_excluded_child and
                    all(child.entry.is_complete for child in node.children))
        node.entry = replace(node.entry, is_complete=complete)
        node.recursively_empty = (node.accessible and not node.has_file and
                                  not node.has_special_or_excluded_child and
                                  all(child.recursively_empty for child in node.children))
        if directory_entries is not None:
            directory_entries.append(node.entry)
        if (empty_directories is not None and node is not root_node and node.recursively_empty):
            empty_directories.append(EmptyDirectoryRecord(
                path=node.entry.path, depth=node.entry.depth, created=node.entry.created,
                modified=node.entry.modified, is_leaf_empty=not node.children,
                is_recursively_empty=True,
            ))
    if empty_directories is not None:
        empty_directories.sort(key=lambda record: (-record.depth, str(record.path)))
    if directory_entries is not None:
        directory_entries.sort(key=lambda record: (record.depth, str(record.path)))
    return records
