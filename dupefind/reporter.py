"""Terminal, CSV, and JSON reporting without touching scanned files."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Iterable, TextIO

from .duplicates import DuplicateGroup
from .directory_models import DuplicateDirectoryGroup, EmptyDirectoryRecord
from .timing import ScanTimings, format_duration
from .utils import format_time, human_size


def report_rows(groups: Iterable[DuplicateGroup]):
    for number, group in enumerate(groups, 1):
        for record in group.files:
            yield {"duplicate_group_id": number, "sha256": group.sha256,
                   "filename": record.path.name, "absolute_path": str(record.path),
                   "size_bytes": record.size, "human_size": human_size(record.size),
                   "created": format_time(record.created), "modified": format_time(record.modified),
                   "copies": len(group.files), "potential_reclaimable_bytes": group.reclaimable,
                   "potential_reclaimable": human_size(group.reclaimable)}


def write_csv(path: Path, groups: Iterable[DuplicateGroup]) -> None:
    rows = list(report_rows(groups))
    fields = list(rows[0]) if rows else ["duplicate_group_id", "sha256", "filename", "absolute_path", "size_bytes", "human_size", "created", "modified", "copies", "potential_reclaimable_bytes", "potential_reclaimable"]
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, groups: Iterable[DuplicateGroup]) -> None:
    with path.open("x", encoding="utf-8") as handle:
        json.dump(list(report_rows(groups)), handle, indent=2, ensure_ascii=False)


def _summary(groups: list[DuplicateGroup], files_scanned: int, data_scanned: int) -> tuple[int, int]:
    duplicate_files = sum(len(group.files) for group in groups)
    reclaimable = sum(group.reclaimable for group in groups)
    return duplicate_files, reclaimable


def _write_summary(groups: list[DuplicateGroup], files_scanned: int, data_scanned: int,
                   stream: TextIO, *, empty_directories: Iterable[EmptyDirectoryRecord] = (),
                   directory_groups: Iterable[DuplicateDirectoryGroup] = ()) -> None:
    empty_directories = list(empty_directories)
    directory_groups = list(directory_groups)
    duplicate_files, reclaimable = _summary(groups, files_scanned, data_scanned)
    print("\nScan complete\n", file=stream)
    print(f"Files scanned:             {files_scanned:,}", file=stream)
    print(f"Data scanned:              {human_size(data_scanned)}", file=stream)
    print(f"Duplicate groups:          {len(groups):,}", file=stream)
    print(f"Duplicate files:           {duplicate_files:,}", file=stream)
    print(f"File-level reclaimable:    {human_size(reclaimable)}", file=stream)
    print(f"Empty directories:         {len(empty_directories):,}", file=stream)
    print(f"Duplicate directory groups:{len(directory_groups):,}", file=stream)
    print(f"Duplicate directories:     {sum(len(group.directories) for group in directory_groups):,}", file=stream)
    print(f"Directory-level reclaimable: {human_size(sum(group.reclaimable for group in directory_groups))}", file=stream)


def _write_timing(timings: ScanTimings, stream: TextIO) -> None:
    print("\nTiming", file=stream)
    print(f"Discovery:              {format_duration(timings.discovery)}", file=stream)
    print(f"Candidate checking:     {format_duration(timings.candidate_checking)}", file=stream)
    print(f"Full verification:      {format_duration(timings.full_verification)}", file=stream)
    if timings.directory_analysis:
        print(f"Directory analysis:     {format_duration(timings.directory_analysis)}", file=stream)
    print(f"Total elapsed:          {format_duration(timings.total)}", file=stream)


def _write_group(number: int, group: DuplicateGroup, stream: TextIO) -> None:
    print("\n" + "=" * 60, file=stream)
    print(f"DUPLICATE GROUP #{number}\n", file=stream)
    print(f"Filename: {group.files[0].path.name}", file=stream)
    print(f"Size: {human_size(group.size)}", file=stream)
    print(f"Copies: {len(group.files)}", file=stream)
    print(f"Potential reclaimable space: {human_size(group.reclaimable)}", file=stream)
    print(f"SHA-256: {group.sha256}", file=stream)
    # Compare the same second-level values the user sees in the output. Raw
    # filesystem timestamps can differ by milliseconds without being visible.
    timestamps = [format_time(record.created if record.created is not None else record.modified)
                  for record in group.files]
    earliest, latest = min(timestamps), max(timestamps)
    for index, record in enumerate(group.files, 1):
        timestamp = format_time(record.created if record.created is not None else record.modified)
        if earliest == latest:
            label = " SAME TIMESTAMP"
        elif timestamp == earliest:
            label = " OLDEST"
        elif timestamp == latest:
            label = " NEWEST"
        else:
            label = ""
        print(f"\n[{index}]{label}\n    {record.path}\n", file=stream)
        print(f"    Created:  {format_time(record.created)}", file=stream)
        print(f"    Modified: {format_time(record.modified)}", file=stream)


def _write_empty_directories(records: list[EmptyDirectoryRecord], stream: TextIO,
                             max_items: int | None = None) -> None:
    print("\n" + "=" * 60, file=stream)
    print("EMPTY DIRECTORIES", file=stream)
    leaf_count = sum(record.is_leaf_empty for record in records)
    print(f"Empty directories:             {len(records):,}", file=stream)
    print(f"Leaf-empty:                    {leaf_count:,}", file=stream)
    print(f"Recursively empty parents:     {len(records) - leaf_count:,}", file=stream)
    visible = records if max_items is None else records[:max_items]
    for number, record in enumerate(visible, 1):
        print(f"\n[{number}] {record.label}\n    {record.path}", file=stream)
        print(f"    Depth:    {record.depth}", file=stream)
        print(f"    Created:  {format_time(record.created)}", file=stream)
        print(f"    Modified: {format_time(record.modified)}", file=stream)
    if max_items is not None and len(records) > max_items:
        print(f"\nShowing the first {max_items} empty directories (deepest first).", file=stream)


def _write_directory_groups(groups: list[DuplicateDirectoryGroup], stream: TextIO,
                            max_groups: int | None = None) -> None:
    print("\n" + "=" * 60, file=stream)
    print("DUPLICATE DIRECTORY GROUPS", file=stream)
    visible = groups if max_groups is None else groups[:max_groups]
    for number, group in enumerate(visible, 1):
        print("\n" + "=" * 60, file=stream)
        print(f"DUPLICATE DIRECTORY GROUP #{number}\n", file=stream)
        print(f"Logical size: {human_size(group.logical_size)}", file=stream)
        print(f"Files: {group.file_count:,}", file=stream)
        print(f"Directories: {group.subdirectory_count:,}", file=stream)
        print(f"Copies: {len(group.directories)}", file=stream)
        print(f"Potential reclaimable space: {human_size(group.reclaimable)}", file=stream)
        print(f"Directory digest: {group.digest}", file=stream)
        for index, directory in enumerate(group.directories, 1):
            print(f"\n[{index}]\n    {directory.path}", file=stream)
            print(f"    Created:  {format_time(directory.created)}", file=stream)
            print(f"    Modified: {format_time(directory.modified)}", file=stream)
    if max_groups is not None and len(groups) > max_groups:
        print(f"\nShowing the top {max_groups} duplicate directory groups by reclaimable space.", file=stream)


def directory_summary(groups: list[DuplicateGroup]) -> list[tuple[Path, int, int, int]]:
    """Rank folders by duplicate-file presence and the reclaimable groups they contain."""
    directories: dict[Path, list[int]] = defaultdict(lambda: [0, 0, 0])
    for group in groups:
        present_in = {record.path.parent.absolute() for record in group.files}
        for folder in present_in:
            entries = sum(record.path.parent.absolute() == folder for record in group.files)
            directories[folder][0] += entries
            directories[folder][1] += 1
            directories[folder][2] += group.reclaimable
    return sorted(((folder, *totals) for folder, totals in directories.items()),
                  key=lambda row: (row[1], row[2], row[3], str(row[0])), reverse=True)


def _write_directory_summary(groups: list[DuplicateGroup], stream: TextIO) -> None:
    print("\n" + "=" * 60, file=stream)
    print("DIRECTORY SUMMARY", file=stream)
    print("Folders are ranked by duplicate files, duplicate groups, then reclaimable storage.", file=stream)
    for folder, files, group_count, reclaimable in directory_summary(groups):
        print(f"\n{folder}", file=stream)
        print(f"    Duplicate files: {files}", file=stream)
        print(f"    Duplicate groups: {group_count}", file=stream)
        print(f"    Reclaimable represented: {human_size(reclaimable)}", file=stream)


def print_report(groups: list[DuplicateGroup], files_scanned: int, data_scanned: int,
                 stream: TextIO, *, max_groups: int | None = None,
                 report_path: Path | None = None, timings: ScanTimings | None = None,
                 empty_directories: Iterable[EmptyDirectoryRecord] = (),
                 directory_groups: Iterable[DuplicateDirectoryGroup] = (),
                 summary_only: bool = False) -> None:
    """Render the terminal view using the same summary/group formatter as TXT reports."""
    empty_directories, directory_groups = list(empty_directories), list(directory_groups)
    _write_summary(groups, files_scanned, data_scanned, stream,
                   empty_directories=empty_directories, directory_groups=directory_groups)
    if timings is not None:
        _write_timing(timings, stream)
    if summary_only:
        return
    visible = groups if max_groups is None else groups[:max_groups]
    for number, group in enumerate(visible, 1):
        _write_group(number, group, stream)
    if max_groups is not None and len(groups) > max_groups:
        print(f"\nShowing the top {max_groups} groups by reclaimable space.", file=stream)
    _write_empty_directories(empty_directories, stream, max_groups)
    _write_directory_groups(directory_groups, stream, max_groups)
    _write_directory_summary(groups, stream)
    if report_path is not None:
        print(f"\nComplete report: {report_path.absolute()}", file=stream)


def default_report_path(now: datetime | None = None) -> Path:
    timestamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
    return Path(f"dupefind-report-{timestamp}.txt")


def write_text_report(path: Path, groups: list[DuplicateGroup], files_scanned: int,
                      data_scanned: int, scan_directory: Path,
                      started_at: datetime, completed_at: datetime | None = None,
                      timings: ScanTimings | None = None,
                      empty_directories: Iterable[EmptyDirectoryRecord] = (),
                      directory_groups: Iterable[DuplicateDirectoryGroup] = (),
                      warnings: Iterable[tuple[Path, OSError]] = ()) -> None:
    """Create a complete, non-overwriting human-readable scan report."""
    completed_at = completed_at or datetime.now()
    with path.open("x", encoding="utf-8") as handle:
        print("dupefind scan report", file=handle)
        print(f"Scan directory: {scan_directory.absolute()}", file=handle)
        print(f"Scan started:   {started_at.strftime('%Y-%m-%d %H:%M:%S')}", file=handle)
        print(f"Scan completed: {completed_at.strftime('%Y-%m-%d %H:%M:%S')}", file=handle)
        empty_directories, directory_groups = list(empty_directories), list(directory_groups)
        print("SCAN SUMMARY", file=handle)
        _write_summary(groups, files_scanned, data_scanned, handle,
                       empty_directories=empty_directories, directory_groups=directory_groups)
        if timings is not None:
            _write_timing(timings, handle)
        print("\n" + "=" * 60, file=handle)
        print("DUPLICATE FILE GROUPS", file=handle)
        for number, group in enumerate(groups, 1):
            _write_group(number, group, handle)
        _write_empty_directories(empty_directories, handle)
        _write_directory_groups(directory_groups, handle)
        _write_directory_summary(groups, handle)
        warnings = list(warnings)
        if warnings:
            print("\n" + "=" * 60, file=handle)
            print("SCAN WARNINGS", file=handle)
            for warning_path, error in warnings:
                print(f"Warning: cannot access {warning_path}: {error}", file=handle)
        duplicate_files, reclaimable = _summary(groups, files_scanned, data_scanned)
        print("\n" + "=" * 60, file=handle)
        print("CONCLUSION", file=handle)
        print(f"Files scanned: {files_scanned:,}", file=handle)
        print(f"Duplicate groups: {len(groups):,}", file=handle)
        print(f"Duplicate files: {duplicate_files:,}", file=handle)
        print(f"Potential reclaimable storage: {human_size(reclaimable)}", file=handle)
        print("Directory-level reclaimable storage is reported separately and is not combined above.", file=handle)
        print("Safety: No files were changed or deleted.", file=handle)
