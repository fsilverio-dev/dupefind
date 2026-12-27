# DupeFind

[![Tests](https://github.com/fsilverio-dev/dupefind/actions/workflows/tests.yml/badge.svg)](https://github.com/fsilverio-dev/dupefind/actions/workflows/tests.yml)

**DupeFind** is a safety-first Python terminal utility for finding duplicate
files and exact duplicate directory trees across local and attached storage.
It identifies, verifies, reports, and can reveal results in the system file
manager. The v0.1/v0.2 inspection line never changes scanned content.

## Why DupeFind

Duplicate cleanup becomes risky when backups overlap, filenames change, or a
file exists many times. DupeFind compares contents rather than names and shows
all confirmed copies with paths, timestamps, size, and reclaimable-space
estimates. A real-world acceptance scan indexed 293.0 GB, fully verified 111.2
GB of candidates, and found 416 duplicate groups / 1,494 duplicate files.

## Read-only safety model

DupeFind reads scanned content and creates reports and exports with exclusive
creation. Put outputs outside the scanned tree to preserve its directory entries
and modification times. The operating system may update access times as files
are read. Interactive mode opens folders only when explicitly requested.

Symlinks and Windows junctions encountered below the explicitly selected scan
root are skipped. Inaccessible descendants produce warnings and make containing
trees ineligible for exact matches. An inaccessible scan root fails the scan.

On Windows, discovery skips child directories named `$RECYCLE.BIN` before hashing,
including case variants. Ordinary `trash`, `recycle`, `deleted`, and `old` directories
remain in scope. Use `--include-trash` for intentional recycle-bin inspection.

## Features

- Content-based duplicate-file detection with staged size → sample SHA-256 →
  full SHA-256 verification.
- Read-only empty-directory inventory: leaf-empty and recursively empty trees.
- Exact duplicate directory-tree detection with deterministic Merkle-style
  digests; top-level names and timestamps do not determine identity.
- Nested duplicate-tree suppression that preserves independent subtree matches.
- Automatic TXT reports, optional CSV/JSON file-duplicate exports, sorting and
  minimum-size/exclusion filters.
- Throttled terminal progress, monotonic phase timing, and explicit
  file-manager reveal actions on Linux and Windows.

## Quick start

Requires **Python 3.11 or later**.

```bash
git clone https://github.com/fsilverio-dev/dupefind.git
cd dupefind
python -m venv .venv
# Activate with source .venv/bin/activate on POSIX or .venv\Scripts\Activate.ps1 in PowerShell.
python -m pip install .
dupefind --version
```

```powershell
# Windows
dupefind E:\ --min-size 10MB --interactive
```

```bash
# Linux
dupefind /mnt/storage --interactive
```

Useful v0.2 controls:

```text
--include-trash              Include Windows $RECYCLE.BIN deliberately
--no-empty-dirs              Skip empty-directory discovery
--no-directory-duplicates    Skip exact duplicate-tree analysis
```

## Filter duplicate-file candidates

```bash
dupefind /mnt/storage --category images --category video --extension .log --extension tar.gz --min-size 1KB
```

Repeat `--category` and `--extension` to include files that match any selected
suffix. Each candidate must also meet `--min-size`. Matching uses the end of
the filename, ignoring case, and is based on the name alone. Custom extensions
can start with a dot and can contain multiple dot-separated parts. Each part uses
letters, digits, hyphens, or underscores and must contain a letter or digit.
Unknown suffixes can be selected with `--extension`. With neither filter,
files of every type are eligible, including extensionless files.

| Category | Filename suffixes |
| --- | --- |
| `images` | `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.bmp`, `.tif`, `.tiff`, `.heic`, `.svg` |
| `video` | `.mp4`, `.mkv`, `.mov`, `.avi`, `.webm`, `.m4v`, `.wmv`, `.mpeg`, `.mpg` |
| `audio` | `.mp3`, `.wav`, `.flac`, `.aac`, `.m4a`, `.ogg`, `.opus`, `.wma` |
| `documents` | `.pdf`, `.txt`, `.md`, `.rtf`, `.doc`, `.docx`, `.odt`, `.csv`, `.xls`, `.xlsx`, `.ods`, `.ppt`, `.pptx`, `.odp` |
| `archives` | `.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz`, `.tgz`, `.7z`, `.rar`, `.gz`, `.bz2`, `.xz` |

The directory inventory still includes files excluded from duplicate-file
matching. The separate exact duplicate-tree pass may hash those files.
Use `--no-directory-duplicates` to skip that pass. Empty-directory detection
still considers all files in scanned directories.

## How matching and directory analysis work

Duplicate-file identity is content only:

```text
exact size → sample SHA-256 → full SHA-256 → confirmed duplicate groups
```

For complete directory trees, DupeFind computes a canonical SHA-256 digest from
sorted child entries. File entries include their internal name, size, and
verified content hash; directory entries include their child name and digest.
Thus parent directory names may differ, while internal names, paths, contents,
and empty-directory structure must match. Full hashes already confirmed by the
file pipeline are reused. Exact directory analysis includes files below the
file-level minimum size. Trees containing only empty directories appear in the
empty-directory inventory.

## Progress, timing, reports, and exports

Interactive terminals show phase-based, throttled in-place progress:

1. Discovering files: spinner plus discovered files and bytes, with no false
   overall percentage.
2. Checking candidates: same-size/sample-hash candidate file progress.
3. Verifying duplicates: full SHA-256 verification progress.
4. Analyzing directory structure: only while uncached file identities remain.

Progress disables automatically for redirected output; `--no-progress` also
disables it. Timing is measured with a monotonic clock for discovery, candidate
checking, full verification, directory analysis, and total elapsed time.

Every successful scan writes a complete timestamped TXT report by default:

```text
dupefind-report-YYYY-MM-DD_HH-MM-SS.txt
```

Use `--report PATH` to choose the path or `--no-report` to opt out. Reports
contain `SCAN SUMMARY`, `DUPLICATE FILE GROUPS`, `EMPTY DIRECTORIES`,
`DUPLICATE DIRECTORY GROUPS`, `DIRECTORY/HOTSPOT SUMMARY`, and `CONCLUSION`.
File-level and directory-level reclaimable space are deliberately reported
separately, because combining them would double-count files inside duplicate
directory trees. `--csv PATH` and `--json PATH` retain their file-duplicate
export schema.

Reclaimable space is a logical estimate. Hard links, filesystem storage sharing,
and overlapping directory groups can change how much space would be freed.
Import CSV exports as text when filenames may contain spreadsheet formulas.

## Terminal privacy

```sh
dupefind photos --terminal-privacy --report scan-details.txt
```

Run this command from the parent of `photos`. Choose a new `.txt` file in an
existing directory outside the scan root. DupeFind resolves directory aliases
and symlinks when checking the destination and creates the report exclusively.

With `--terminal-privacy`, progress, totals, warning counts, and timings are
path-free on both output streams, including when redirected. A successful
scan writes duplicate-file, duplicate-directory, empty-directory, and
per-path warning details to the report. **The TXT report contains sensitive
paths.** Keep it in a location with appropriate access permissions. Shell
history and process arguments can still contain paths you typed.

File filters work with privacy mode. Use `--report` as shown above. The mode
rejects `--no-report`, `--interactive`, `--full-output`, `--csv`, and `--json`.

## Interactive mode

Use `--interactive` after a scan:

```text
G <number>   Go to duplicate group
F <number>   Select file within current group
O            Open selected file in containing folder
A            Open all unique folders for current group
E <number>   Open an empty directory
H / ?        Show this help
Q            Quit interactive mode
```

`O` selects a file in Windows Explorer or opens its containing directory with
`xdg-open` on Linux. `A` deduplicates folders and
asks before opening more than ten. These are explicit inspection actions only.

## Platform support

| Platform | Core scanning | Interactive reveal/open | CI coverage |
| --- | --- | --- | --- |
| Windows | Yes | Explorer | Windows + Python 3.11–3.15 |
| Linux | Yes | `xdg-open` | Ubuntu + Python 3.11–3.15 |

## Architecture

```text
dupefind/
├── scanner.py             safe discovery, exclusions, empty-directory inventory
├── duplicates.py          staged duplicate-file confirmation
├── directory_models.py    typed directory records and groups
├── directory_analysis.py  Merkle-style exact duplicate-tree analysis
├── hasher.py              buffered SHA-256 helpers
├── progress.py            throttled terminal rendering
├── timing.py              monotonic phase timing
├── reporter.py            terminal, TXT, CSV, and JSON presentation
├── platform_open.py       explicit file-manager actions
└── cli.py                 orchestration and interactive commands
```

The scanner, detector, directory analysis, reporting, and platform actions are
separate. Progress uses callbacks so the core remains reusable and testable.

## Validation

```bash
python -m unittest discover -s tests -v
python -m build
```

The GitHub Actions matrix covers Ubuntu and Windows with Python 3.11–3.15.
The standard-library tests cover file-detection regressions, reports, timing,
platform helpers, recycle-bin exclusion, empty directories, inaccessible
branches, links, exact trees, Unicode paths, nested suppression, and read-only
behavior.

## Versioned roadmap

The release boundaries are deliberate:

- **v0.1.x — maintenance/foundation.** Stable duplicate-file workflow and
  targeted correctness/performance fixes.
- **v0.2 — read-only directory intelligence.** This release broadens inspection
  to empty directories and exact duplicate trees while keeping find, verify,
  report, reveal—never mutate.
- **v0.3 — file-type filters and controlled filesystem operations.** Add
  scan filters for video, audio, images, documents, and other common file types,
  plus custom extensions such as `.mp4` and `.exe`. Filters will narrow which
  files enter duplicate matching before hashing. Use
  [terminal privacy](#terminal-privacy) to keep filenames, paths, and per-path
  warnings in an explicitly saved local report.
  Controlled cleanup will use a local report to plan and revalidate actions,
  with explicit approval and an audit and recovery workflow. An age-based
  policy can keep the oldest copy and any copies tied for oldest. If an
  individual deletion fails, record the failure locally, continue with the
  other approved and verified files, and report how many were removed or
  skipped.
- **Future — Windows and Linux desktop UI.** Provide a graphical workflow for
  choosing folders, setting filters and privacy options, reviewing matches,
  and approving cleanup with the same safeguards as the CLI.

The Windows [$RECYCLE.BIN maintenance issue](https://github.com/fsilverio-dev/dupefind/issues/4)
is implemented in v0.2, with its history retained as a narrowly scoped
OS-trash exclusion rather than a heuristic for ordinary folder names.

- [#1 — Detect and report empty directory trees](https://github.com/fsilverio-dev/dupefind/issues/1)
  and [#2 — Detect and report duplicate directory trees](https://github.com/fsilverio-dev/dupefind/issues/2)
  are delivered as read-only v0.2 inspection features.
- v0.3 retains the planned [operations safety framework](https://github.com/fsilverio-dev/dupefind/issues/5),
  [reorganization planner](https://github.com/fsilverio-dev/dupefind/issues/3),
  and [directory-tree consolidation work](https://github.com/fsilverio-dev/dupefind/issues/6).

v0.2 does not delete empty folders, merge directory trees, move files, or
replace duplicates with links.

## Project status

**v0.2.0** is the first stable release of the read-only CLI.
See [CHANGELOG.md](CHANGELOG.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## AI-assisted development

DupeFind was built using an AI-assisted software-engineering workflow. Codex
was used for implementation, testing, refactoring, and review; product
requirements, architecture, safety constraints, validation criteria, and
release decisions were directed by the project author. DupeFind itself is a
filesystem utility and does not use AI at runtime.

## License

MIT. See [LICENSE](LICENSE).
