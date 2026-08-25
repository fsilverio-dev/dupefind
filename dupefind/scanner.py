"""Safe recursive regular-file enumeration."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


@dataclass(frozen=True)
class FileRecord:
    path: Path
    size: int
    created: float | None
    modified: float


ErrorHandler = Callable[[Path, OSError], None]
ProgressHandler = Callable[..., None]


def creation_time(stat_result: os.stat_result) -> float | None:
    """Return a genuine filesystem birth time, never Unix ctime."""
    if sys.platform == "win32":
        return stat_result.st_ctime
    return getattr(stat_result, "st_birthtime", None)


def scan_files(root: Path, *, min_size: int = 0, excluded: Iterable[str] = (),
               on_error: ErrorHandler | None = None,
               on_progress: ProgressHandler | None = None) -> list[FileRecord]:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")
    excluded_names = set(excluded)
    records: list[FileRecord] = []
    discovered_bytes = 0
    pending = [root]
    while pending:
        directory = pending.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    path = Path(entry.path)
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if entry.name not in excluded_names:
                                pending.append(path)
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        metadata = entry.stat(follow_symlinks=False)
                        if metadata.st_size >= min_size:
                            discovered_bytes += metadata.st_size
                            records.append(FileRecord(
                                path=path.absolute(), size=metadata.st_size,
                                created=creation_time(metadata), modified=metadata.st_mtime,
                            ))
                            if on_progress:
                                on_progress("discover", files=len(records),
                                            bytes=discovered_bytes)
                    except OSError as error:
                        if on_error:
                            on_error(path, error)
        except OSError as error:
            if on_error:
                on_error(directory, error)
    return records
