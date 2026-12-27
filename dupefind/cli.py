"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from itertools import takewhile
from pathlib import Path

from . import __version__
from .duplicates import find_duplicates, sort_groups
from .directory_analysis import analyze_directory_duplicates
from .directory_models import EmptyDirectoryRecord
from .platform_open import open_containing_folder, open_folder, open_group_folders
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
E <number>   Open an empty directory
H / ?        Show this help
Q            Quit interactive mode"""

CATEGORY_SUFFIXES = {
    "images": (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".svg"),
    "video": (".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".wmv", ".mpeg", ".mpg"),
    "audio": (".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".opus", ".wma"),
    "documents": (".pdf", ".txt", ".md", ".rtf", ".doc", ".docx", ".odt", ".csv",
                  ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".odp"),
    "archives": (".zip", ".tar", ".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".7z", ".rar", ".gz", ".bz2", ".xz"),
}


def extension_suffix(value: str) -> str:
    extension = value.removeprefix(".")
    if not all(part and part.replace("-", "").replace("_", "").isalnum()
               for part in extension.split(".")):
        raise argparse.ArgumentTypeError("expected an extension such as jpg, .jpg, or tar.gz")
    return "." + extension


PRIVACY_FLAG = "--terminal-privacy"


class PrivacyArgumentParser(argparse.ArgumentParser):
    def __init__(self, **kwargs):
        super().__init__(prog="dupefind", **kwargs)

    def error(self, message: str) -> None:
        self.exit(2, "Error: invalid arguments. See --help for usage.\n")


def parser(*, private: bool = False) -> argparse.ArgumentParser:
    parser_type = PrivacyArgumentParser if private else argparse.ArgumentParser
    result = parser_type(description="Find duplicate files and directory trees without modifying them.")
    result.add_argument("--version", action="version", version=f"dupefind {__version__}")
    result.add_argument("directory", type=Path)
    result.add_argument("--min-size", default="0B", help="minimum file size, e.g. 10MB")
    result.add_argument("--category", action="append", default=[], type=str.casefold,
                        choices=CATEGORY_SUFFIXES, help="include a file category (repeatable)")
    result.add_argument("--extension", action="append", default=[], type=extension_suffix,
                        help="include a case-insensitive filename suffix, e.g. .jpg (repeatable)")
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
    result.add_argument(PRIVACY_FLAG, action="store_true",
                        help="show only scan totals and timings on the terminal, with details in --report")
    result.add_argument("--full-output", action="store_true", help="print every duplicate group to the terminal")
    result.add_argument("--interactive", action="store_true", help="interactively open duplicate-file folders")
    result.add_argument("--no-progress", action="store_true", help="disable terminal scan progress")
    result.add_argument("--include-trash", action="store_true", help="include Windows $RECYCLE.BIN contents")
    result.add_argument("--no-empty-dirs", action="store_true", help="skip empty-directory discovery and reporting")
    result.add_argument("--no-directory-duplicates", action="store_true", help="skip exact duplicate-directory analysis")
    return result


def interactive_groups(groups, *, empty_directories: list[EmptyDirectoryRecord] | None = None,
                       input_func=input, stream=sys.stdout, error_stream=sys.stderr) -> None:
    """Navigate groups/files and launch only explicit, read-only folder actions."""
    empty_directories = empty_directories or []
    if not groups and not empty_directories:
        print("\nNo duplicate groups to open.", file=stream)
        return
    group_index = 0
    file_index = 0
    print("\nInteractive mode: G <group>, F <file>, O open selected, A open group folders, E <number> open empty directory.", file=stream)
    while True:
        group = groups[group_index] if groups else None
        selected = group.files[file_index] if group else None
        command = input_func(
            (f"Group {group_index + 1}/{len(groups)}, file {file_index + 1}/{len(group.files)} ({selected.path.name}) > "
             if selected else "Empty directories available; use E <number> or Q > ")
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
            elif action == "E" and value:
                empty_index = int(value[0]) - 1
                if not 0 <= empty_index < len(empty_directories):
                    raise ValueError("empty directory number is out of range")
                empty = empty_directories[empty_index]
                open_folder(empty.path)
                print("Opened empty directory.", file=stream)
            elif action == "G" and value:
                index = int(value[0]) - 1
                if not 0 <= index < len(groups):
                    raise ValueError("group number is out of range")
                group_index = index
                file_index = 0
            elif action == "F" and value:
                index = int(value[0]) - 1
                if group is None or not 0 <= index < len(group.files):
                    raise ValueError("file number is out of range")
                file_index = index
            elif action == "O" and selected:
                open_containing_folder(selected.path)
                print("Opened containing folder.", file=stream)
            elif action == "A" and group:
                def confirm(count: int) -> bool:
                    return input_func(f"Open {count} folders? [y/N] ").strip().lower() in {"y", "yes"}
                opened = open_group_folders(group, confirm=confirm)
                print(f"Opened {opened} folder(s).", file=stream)
            else:
                print(INTERACTIVE_HELP, file=stream)
        except (OSError, ValueError) as exc:
            print(f"Warning: {exc}", file=error_stream)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # argparse can echo raw values before parsing finishes, including when
    # the privacy option is abbreviated or itself has an invalid value.
    options = takewhile(lambda value: value != "--", argv)
    private = any(value.startswith("--t") and PRIVACY_FLAG.startswith(value.partition("=")[0])
                  for value in options)
    args = parser(private=private).parse_args(argv)
    try:
        return run_scan(args)
    except (Exception, KeyboardInterrupt):
        if not args.terminal_privacy:
            raise
        print("Error: scan or reporting failed.", file=sys.stderr)
        return 2


def private_report_path(root: Path, report: Path) -> Path:
    parent = report.parent.resolve(strict=True)
    if any(root.samefile(ancestor) for ancestor in (parent, *parent.parents)):
        raise ValueError("The TXT report must be outside the scan directory.")
    if not parent.is_dir():
        raise NotADirectoryError()
    destination = parent / report.name
    # Windows exclusive open can follow a dangling symlink. Check the entry
    # itself and still use exclusive creation to protect ordinary files.
    try:
        destination.lstat()
    except FileNotFoundError:
        return destination
    raise FileExistsError()


def run_scan(args: argparse.Namespace) -> int:
    private = args.terminal_privacy
    if private:
        if args.interactive or args.full_output or args.csv or args.json:
            print("Error: terminal privacy is incompatible with --interactive, --full-output, --csv and --json.",
                  file=sys.stderr)
            return 2
        if args.report is None or args.report.suffix.casefold() != ".txt" or (
            sys.platform == "win32" and ":" in args.report.name
        ):
            print("Error: terminal privacy requires an explicit --report ending in .txt.", file=sys.stderr)
            return 2
        try:
            args.directory = args.directory.expanduser().resolve(strict=True)
        except (OSError, RuntimeError, ValueError):
            print("Error: cannot resolve the scan directory.", file=sys.stderr)
            return 2
        try:
            args.report = private_report_path(args.directory, args.report.expanduser())
        except ValueError:
            print("Error: the TXT report must be outside the scan directory.", file=sys.stderr)
            return 2
        except FileExistsError:
            print("Error: the TXT report destination already exists.", file=sys.stderr)
            return 2
        except (OSError, RuntimeError):
            print("Error: cannot access the TXT report directory.", file=sys.stderr)
            return 2
    try:
        minimum = parse_size(args.min_size)
    except ValueError as exc:
        if private:
            print("Error: invalid minimum file size.", file=sys.stderr)
            return 2
        parser().error(str(exc))
    suffixes = set(args.extension)
    for category in args.category:
        suffixes.update(CATEGORY_SUFFIXES[category])
    warnings: list[tuple[Path, OSError]] = []

    def error(path: Path, exc: OSError) -> None:
        if private:
            warnings.append((path, exc))
        else:
            print(f"Warning: cannot access {path}: {exc}", file=sys.stderr)
    started_at = datetime.now()
    timer = ScanTimer()
    timer.start()
    progress = TerminalProgress(sys.stdout, enabled=False if args.no_progress else None)
    progress.start(None if private else args.directory)
    progress_callback = progress.update if progress.enabled else None
    all_records = []
    directory_entries = []
    empty_directories = []
    try:
        records = scan_files(args.directory, min_size=minimum, excluded=args.exclude, suffixes=suffixes,
                             on_error=error, on_progress=progress_callback,
                             include_trash=args.include_trash,
                             all_records=all_records if not args.no_directory_duplicates else None,
                             directory_entries=directory_entries,
                             empty_directories=empty_directories if not args.no_empty_dirs else None)
        timer.begin_candidate_checking()
        def duplicate_progress(event: str, **details: int) -> None:
            timer.on_progress(event, **details)
            if progress_callback:
                progress_callback(event, **details)
        content_hashes = {}
        groups = sort_groups(find_duplicates(records, error, on_progress=duplicate_progress,
                                             content_hashes=content_hashes),
                             args.sort, args.newest_first)
        directory_groups = []
        if not args.no_directory_duplicates:
            timer.begin_directory_analysis()
            directory_groups = analyze_directory_duplicates(all_records, directory_entries, content_hashes,
                                                            on_error=error, on_progress=progress_callback)
    except (OSError, ValueError) as exc:
        progress.finish()
        print("Error: scan failed." if private else f"Error: {exc}", file=sys.stderr)
        return 2
    progress.finish()
    timings = timer.finish()
    data_scanned = sum(record.size for record in records)
    report_path = None if args.no_report else (args.report or default_report_path())
    try:
        if report_path:
            if private:
                report_path = private_report_path(args.directory, report_path)
            write_text_report(report_path, groups, len(records), data_scanned,
                              args.directory, started_at, timings=timings,
                              empty_directories=[] if args.no_empty_dirs else empty_directories,
                              directory_groups=directory_groups, warnings=warnings)
        if args.csv:
            write_csv(args.csv, groups)
        if args.json:
            write_json(args.json, groups)
    except OSError as exc:
        if not private:
            message = f"Error: cannot create report: {exc}"
        elif isinstance(exc, FileExistsError):
            message = "Error: the TXT report destination already exists."
        else:
            message = "Error: cannot create or write the TXT report."
        print(message, file=sys.stderr)
        return 2
    print_report(groups, len(records), data_scanned, sys.stdout,
                 max_groups=None if args.full_output else 10, report_path=report_path,
                 timings=timings,
                 empty_directories=[] if args.no_empty_dirs else empty_directories,
                 directory_groups=directory_groups, summary_only=private)
    if private:
        print(f"Scan warnings:             {len(warnings):,}")
    if args.interactive:
        interactive_groups(groups, empty_directories=[] if args.no_empty_dirs else empty_directories)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
