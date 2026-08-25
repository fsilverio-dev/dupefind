"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from .duplicates import find_duplicates, sort_groups
from .platform_open import open_containing_folder, open_group_folders
from .progress import TerminalProgress
from .reporter import default_report_path, print_report, write_csv, write_json, write_text_report
from .scanner import scan_files
from .timing import ScanTimer
from .utils import parse_size

INTERACTIVE_HELP = """Interactive commands
--------------------
G <number>   Go to duplicate group
F <number>   Select file within current group
O            Open selected file in containing folder
A            Open all unique folders for current group
H / ?        Show this help
Q            Quit interactive mode"""


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Find duplicate files without modifying them.")
    result.add_argument("directory", type=Path)
    result.add_argument("--min-size", default="0B", help="minimum file size, e.g. 10MB")
    result.add_argument("--exclude", nargs="+", default=[], metavar="DIRECTORY")
    result.add_argument("--sort", choices=("wasted", "size", "created", "modified"), default="wasted")
    order = result.add_mutually_exclusive_group()
    order.add_argument("--oldest-first", action="store_true")
    order.add_argument("--newest-first", action="store_true")
    result.add_argument("--csv", type=Path, metavar="PATH")
    result.add_argument("--json", type=Path, metavar="PATH")
    reports = result.add_mutually_exclusive_group()
    reports.add_argument("--report", type=Path, metavar="PATH", help="write the complete TXT report to PATH")
    reports.add_argument("--no-report", action="store_true", help="do not create a TXT report")
    result.add_argument("--full-output", action="store_true", help="print every duplicate group to the terminal")
    result.add_argument("--interactive", action="store_true", help="interactively open duplicate-file folders")
    result.add_argument("--no-progress", action="store_true", help="disable terminal scan progress")
    return result


def interactive_groups(groups, *, input_func=input, stream=sys.stdout, error_stream=sys.stderr) -> None:
    """Navigate groups/files and launch only explicit, read-only folder actions."""
    if not groups:
        print("\nNo duplicate groups to open.", file=stream)
        return
    group_index = 0
    file_index = 0
    print("\nInteractive mode: G <group>, F <file>, O open selected, A open group folders.", file=stream)
    while True:
        group = groups[group_index]
        selected = group.files[file_index]
        command = input_func(
            f"Group {group_index + 1}/{len(groups)}, file {file_index + 1}/{len(group.files)} ({selected.path.name}) > "
        ).strip()
        if not command:
            continue
        action, *value = command.split(maxsplit=1)
        action = action.upper()
        try:
            if action == "Q":
                return
            if action in {"H", "HELP", "?"}:
                print(INTERACTIVE_HELP, file=stream)
            elif action == "G" and value:
                group_index = int(value[0]) - 1
                if not 0 <= group_index < len(groups):
                    raise ValueError("group number is out of range")
                file_index = 0
            elif action == "F" and value:
                file_index = int(value[0]) - 1
                if not 0 <= file_index < len(groups[group_index].files):
                    raise ValueError("file number is out of range")
            elif action == "O":
                open_containing_folder(selected.path)
                print("Opened containing folder.", file=stream)
            elif action == "A":
                def confirm(count: int) -> bool:
                    return input_func(f"Open {count} folders? [y/N] ").strip().lower() in {"y", "yes"}
                opened = open_group_folders(group, confirm=confirm)
                print(f"Opened {opened} folder(s).", file=stream)
            else:
                print(INTERACTIVE_HELP, file=stream)
        except (OSError, ValueError) as exc:
            print(f"Warning: {exc}", file=error_stream)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        minimum = parse_size(args.min_size)
    except ValueError as error:
        parser().error(str(error))
    def error(path: Path, exc: OSError) -> None:
        print(f"Warning: cannot access {path}: {exc}", file=sys.stderr)
    started_at = datetime.now()
    timer = ScanTimer()
    timer.start()
    progress = TerminalProgress(sys.stdout, enabled=False if args.no_progress else None)
    progress.start(args.directory)
    progress_callback = progress.update if progress.enabled else None
    try:
        records = scan_files(args.directory, min_size=minimum, excluded=args.exclude,
                             on_error=error, on_progress=progress_callback)
        timer.begin_candidate_checking()
        def duplicate_progress(event: str, **details: int) -> None:
            timer.on_progress(event, **details)
            if progress_callback:
                progress_callback(event, **details)
        groups = sort_groups(find_duplicates(records, error, on_progress=duplicate_progress),
                             args.sort, args.newest_first)
    except (OSError, ValueError) as exc:
        progress.finish()
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    progress.finish()
    timings = timer.finish()
    data_scanned = sum(record.size for record in records)
    report_path = None if args.no_report else (args.report or default_report_path())
    try:
        if report_path:
            write_text_report(report_path, groups, len(records), data_scanned,
                              args.directory, started_at, timings=timings)
        if args.csv:
            write_csv(args.csv, groups)
        if args.json:
            write_json(args.json, groups)
    except OSError as exc:
        print(f"Error: cannot create report: {exc}", file=sys.stderr)
        return 2
    print_report(groups, len(records), data_scanned, sys.stdout,
                 max_groups=None if args.full_output else 10, report_path=report_path,
                 timings=timings)
    if args.interactive:
        interactive_groups(groups)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
