# DupeFind

DupeFind is a reliable Python terminal application for finding files with
identical content across SSDs, HDDs, external drives, and directories. It is
designed to make duplicate-file review clear and safe: it finds and displays
matches; you decide what, if anything, to remove manually.

## Read-only by design

DupeFind never deletes, moves, renames, overwrites, hard-links, or changes the
timestamps of scanned files. There is no deletion command. Scan reports are
new files explicitly requested by the reporting workflow and are never
overwritten.

## How matching works

Duplicate identity is based only on file content, never filenames, extensions,
or timestamps. To avoid unnecessary disk reads, DupeFind uses a staged
pipeline:

```text
exact size → sample SHA-256 → full SHA-256 → confirmed duplicate groups
```

Only same-size files reach the sample stage, and only matching samples receive
a buffered full SHA-256 verification. Files are read in chunks rather than
loaded into memory. Directory symlinks are not followed, and permission,
disappearing-file, and external-drive errors are reported without aborting the
whole scan.

## Installation

Requires Python 3.9 or later.

```bash
python -m pip install .
```

For development, run directly from a checkout:

```bash
python -m dupefind.cli --help
```

## Usage

```bash
# Scan a Windows drive or a Unix directory
dupefind D:\\
dupefind /mnt/storage

# Exclude folders and skip small files
dupefind D:\\ --min-size 10MB --exclude .git node_modules

# Change ordering and write optional machine-readable exports
dupefind D:\\ --sort size --newest-first --csv duplicates.csv --json duplicates.json

# Choose a TXT report destination, print every group, and open folders interactively
dupefind D:\\ --report D:\\reports\\scan.txt --full-output --interactive
```

### Sorting and filtering

Duplicate groups are sorted by potential reclaimable storage by default. Use
`--sort wasted`, `--sort size`, `--sort created`, or `--sort modified`, plus
`--oldest-first` or `--newest-first` for file order within a group. `--min-size`
accepts values such as `10MB` or `1GB`; `--exclude` accepts one or more
directory names.

### Terminal progress

Interactive terminals show throttled, in-place progress in three phases:

1. Discovering files, with a spinner and discovered file/byte totals.
2. Checking same-size candidates, with a file-count progress bar.
3. Verifying candidates with full SHA-256, with verified bytes and confirmed groups.

No unreliable overall percentage is shown while discovery is still in progress.
Progress is automatically disabled when output is redirected, and
`--no-progress` disables it explicitly.

The final terminal summary and TXT report include elapsed discovery,
candidate-checking, full-verification, and total scan durations, measured with
a monotonic high-resolution clock.

### Reports and exports

Every successful scan creates a timestamped TXT report by default:

```text
dupefind-report-YYYY-MM-DD_HH-MM-SS.txt
```

Use `--report PATH` to choose a location or `--no-report` to opt out. Reports
include scan metadata, the summary, every duplicate group, directory summaries,
and a confirmation that no scanned files changed. `--csv PATH` and `--json PATH`
write optional structured duplicate results. Existing report/export paths are
never overwritten.

### Interactive mode

Run with `--interactive` after results are displayed. The interface is still
terminal-only; it only invokes the system file manager when you explicitly ask.

```text
G <number>   Go to duplicate group
F <number>   Select file within current group
O            Reveal selected file in its containing folder
A            Open all unique folders for the current duplicate group
H / ?        Show help
Q            Quit
```

`O` highlights the selected file in Windows Explorer, reveals it in Finder on
macOS, and opens its containing folder with `xdg-open` on Linux. `A` deduplicates
folder paths and asks for confirmation before opening more than ten folders.
Neither action modifies files.

## Platform notes

- Windows uses Explorer for reveal/open operations and reads creation time from
  `st_ctime`.
- macOS uses Finder's reveal/open behavior and `st_birthtime` where available.
- Linux uses `xdg-open` for folders. Linux `ctime` is metadata-change time, not
  creation time, so creation is shown as `N/A` unless a genuine birth time is
  exposed by the filesystem.

## Architecture

```text
dupefind/
├── cli.py            Command-line parsing and orchestration
├── scanner.py        Safe recursive, regular-file discovery
├── hasher.py         Buffered sample and full SHA-256 hashing
├── duplicates.py     Candidate grouping and duplicate confirmation
├── progress.py       Throttled terminal progress renderer
├── reporter.py       Terminal, TXT, CSV, and JSON reporting
├── platform_open.py  Read-only Finder/Explorer/file-manager integration
└── utils.py          Size, date, and argument formatting
```

The scanner and detector expose callbacks for progress events; rendering stays
separate so the core can also be reused in non-interactive contexts.

## Testing

The standard-library unit suite covers duplicate groups of varying sizes,
content collisions, empty and Unicode files, exclusions, timestamp handling,
read-only behavior, reports, platform opening helpers, and progress callbacks.

```bash
python -m unittest discover -s tests -v
python -m pip wheel . --no-deps --wheel-dir dist
```

## Project status

**Version 0.1.0 — pre-release.** DupeFind is undergoing real-world SSD
acceptance scanning. The first GitHub Release and tag will follow that work;
this repository intentionally has no release tag yet.

## AI-assisted development

Codex was used for implementation, testing, refactoring, and review. Product
requirements, architecture, validation criteria, and release decisions are
directed by the project author. DupeFind is a filesystem utility, not an AI
application.
