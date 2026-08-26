# DupeFind

[![Tests](https://github.com/fsilverio-dev/dupefind/actions/workflows/tests.yml/badge.svg)](https://github.com/fsilverio-dev/dupefind/actions/workflows/tests.yml)

**DupeFind** is a safety-first Python terminal utility for finding files with identical content across SSDs, HDDs, external drives, and directories.

It is intentionally conservative: DupeFind identifies duplicates, ranks them by useful cleanup value, generates reviewable reports, and can reveal files in the system file manager. **The v0.1/v0.2 inspection line never deletes, moves, renames, overwrites, hard-links, or changes scanned files.** You remain in control of cleanup.

## Why DupeFind

Duplicate-file cleanup becomes risky once backups overlap, filenames change, or the same file exists three, four, or more times. DupeFind compares content rather than names and presents every confirmed copy together with its path, timestamps, size, and reclaimable-space estimate.

A real-world acceptance scan used during development indexed **293.0 GB**, fully verified **111.2 GB** of candidate content, and found **416 duplicate groups / 1,494 duplicate files**, representing **72.2 GB of potentially reclaimable storage** with a `10MB` minimum-size filter.

## Features

- Content-based duplicate detection; filenames and extensions do not need to match.
- Handles duplicate groups of any size: pairs, triples, six copies, or more.
- Efficient staged matching: exact size → sample SHA-256 → full SHA-256.
- Chunked hashing so large files are never loaded fully into memory.
- Live three-phase terminal progress with elapsed time.
- Final timing breakdown for discovery, candidate checking, full verification, and total runtime.
- Automatic human-readable TXT report after each successful scan.
- Optional CSV and JSON exports.
- Sorting by reclaimable space, size, creation time, or modification time.
- Minimum-size and directory-exclusion filters.
- Interactive terminal navigation after a scan.
- Reveal the selected duplicate in Explorer/Finder or open its containing folder.
- Open all unique folders represented by a duplicate group, with confirmation for large groups.
- Graceful handling of inaccessible, disappearing, Unicode, and broken-path cases.
- Directory symlinks are not followed by default.
- Cross-platform application logic for Windows, Linux, and macOS.

## Quick start

Requires **Python 3.9+**.

```bash
git clone https://github.com/fsilverio-dev/dupefind.git
cd dupefind
python -m pip install .
```

Then scan a drive or directory:

```powershell
# Windows
dupefind E:\ --interactive
```

```bash
# Linux / macOS
dupefind /mnt/storage --interactive
```

A useful first pass on a large drive is to skip small files:

```powershell
dupefind E:\ --min-size 10MB --interactive
```

## Example output

```text
Scan complete

Files scanned:             2,490
Data scanned:              293.0 GB
Duplicate groups:          416
Duplicate files:           1,494
Potential reclaimable:     72.2 GB

Timing
Discovery:                 18.0s
Candidate checking:        7.0s
Full verification:         12m 41s
Total elapsed:             13m 06s
```

DupeFind then shows the highest-value duplicate groups first and saves the complete result set to a timestamped report.

## Read-only safety model

DupeFind v0.1 deliberately does **not** contain a delete command.

It never:

- deletes files;
- moves or renames files;
- modifies file contents;
- changes file timestamps;
- replaces duplicates with links;
- overwrites existing reports or exports.

The only filesystem writes performed by normal operation are newly created report/export files requested by the user. Those outputs are refused if the destination already exists.

Interactive `O` and `A` commands only invoke the operating system's file manager so you can inspect files and decide manually what to remove.

## How duplicate detection works

Duplicate identity is based on **file content**, not filename, extension, creation date, or modification date.

```text
recursive discovery
        ↓
exact file size
        ↓
same-size candidates only
        ↓
sample SHA-256
        ↓
matching samples only
        ↓
full buffered SHA-256
        ↓
confirmed duplicate groups
```

This staged approach avoids reading every byte of every file. Only plausible candidates reach full verification.

Potential reclaimable space for a confirmed group is:

```text
file size × (number of copies - 1)
```

One copy is always assumed to remain.

## Terminal progress and timing

Interactive terminals display three throttled phases:

1. **Discovering files** — spinner plus files/bytes discovered. No misleading percentage is shown because the total is not yet known.
2. **Checking candidates** — progress bar over same-size/sample-hash candidates.
3. **Verifying duplicates** — full-hash bytes processed, percentage, confirmed groups, and elapsed time.

Progress updates in place and is throttled to avoid materially affecting scan performance. It disables automatically when stdout is not a TTY; `--no-progress` disables it explicitly.

The final terminal summary and TXT report include phase timings measured with a monotonic high-resolution clock.

## Interactive mode

Run with `--interactive` to navigate confirmed groups after the scan:

```text
G <number>   Go to duplicate group
F <number>   Select file within current group
O            Reveal selected file in its containing folder
A            Open all unique folders for the current duplicate group
H / ?        Show help
Q            Quit interactive mode
```

Platform behavior:

- **Windows:** `O` reveals/highlights the selected file in Explorer.
- **macOS:** `O` uses Finder reveal behavior.
- **Linux:** `O` opens the containing directory with `xdg-open`.

`A` deduplicates folder paths before opening them and asks for confirmation before opening more than ten folders.

## Reports and exports

Every successful scan creates a timestamped TXT report by default:

```text
dupefind-report-YYYY-MM-DD_HH-MM-SS.txt
```

The report includes scan metadata, duplicate totals, reclaimable storage, phase timing, every duplicate path, timestamps, ranked directory summaries, and explicit confirmation that scanned files were not changed or deleted.

Useful options:

```bash
--report PATH
--no-report
--csv PATH
--json PATH
--full-output
```

Generated scan reports and default CSV/JSON outputs are ignored by this repository because they may contain private local filesystem paths.

## Sorting and filtering

Duplicate groups are sorted by potential reclaimable storage by default.

```bash
--sort wasted
--sort size
--sort created
--sort modified
--oldest-first
--newest-first
--min-size 10MB
--exclude .git node_modules
```

If creation/birth time is unavailable, DupeFind falls back to modification time for chronological ordering. Unix/Linux `ctime` is never misrepresented as file creation time.

## Platform support

| Platform | Core scanning | Interactive reveal/open | CI coverage |
| --- | --- | --- | --- |
| Windows | Yes | Explorer | Windows + Python 3.12 |
| Linux | Yes | `xdg-open` | Ubuntu + Python 3.9–3.12 |
| macOS | Supported by implementation | Finder | Not currently in CI |

Platform-specific open/reveal behavior is isolated behind a small helper module and tested with deterministic platform/path doubles.

## Architecture

```text
dupefind/
├── cli.py            CLI parsing, orchestration, interactive navigation
├── scanner.py        Safe recursive regular-file discovery
├── hasher.py         Buffered sample and full SHA-256 hashing
├── duplicates.py     Candidate grouping and duplicate confirmation
├── progress.py       Throttled terminal progress renderer
├── timing.py         Monotonic phase and total scan timing
├── reporter.py       Terminal, TXT, CSV, and JSON reporting
├── platform_open.py  Explorer/Finder/file-manager integration
└── utils.py          Size, date, and argument formatting
```

The scanner and detector emit callbacks for progress instead of depending on terminal rendering directly, keeping the core reusable and testable.

## Validation

DupeFind's standard-library test suite covers duplicate groups of varying sizes, different filenames with identical content, same-size content collisions, empty files, Unicode paths, exclusions, timestamp behavior, report safety, platform opening helpers, progress callbacks, scan timing, and source-file immutability.

```bash
python -m unittest discover -s tests -v
python -m pip wheel . --no-deps --wheel-dir dist
```

The current foundation has **29 unit tests** and GitHub Actions coverage across Ubuntu/Python 3.9–3.12 and Windows/Python 3.12.

## Versioned roadmap

The release boundaries are deliberate:

- **v0.1.x — duplicate-file foundation and maintenance fixes.** Keep the proven file-duplicate workflow stable and improve correctness/performance without broadening into new structural features.
- **v0.2 — directory intelligence, still read-only.** Expand inspection from individual files to directory structure while preserving the same no-mutation model as v0.1.
- **v0.3 — controlled filesystem operations.** Introduce planning, review, revalidation, audit, rollback, and only then explicitly approved moves/consolidation.

### v0.1.x — maintenance

- [#4 — Exclude operating-system recycle/trash directories by default](https://github.com/fsilverio-dev/dupefind/issues/4): files already moved to `$RECYCLE.BIN` are not part of the user's active filesystem and should not consume duplicate-scan/hash time or distort reclaimable-space results. The scanner should skip the recycle tree during traversal by default, with an explicit advanced override if intentional trash inspection is ever needed.

The observed Windows `$RECYCLE.BIN` case is the immediate target. Equivalent OS trash locations should only be added where their semantics are well-defined; ordinary folders named `trash` or `recycle` must never be guessed/excluded.

### v0.2 — directory intelligence

- [#1 — Detect and report empty directory trees](https://github.com/fsilverio-dev/dupefind/issues/1): identify leaf-empty and recursively empty directory structures and report/reveal them without deleting anything.
- [#2 — Detect and report duplicate directory trees](https://github.com/fsilverio-dev/dupefind/issues/2): identify entire exact duplicate folder trees using deterministic structure/content signatures and present them like higher-level duplicate groups.

v0.2 follows the same product contract as v0.1: **find, verify, report, reveal — never mutate.** It broadens DupeFind from file intelligence to filesystem-structure intelligence.

### v0.3 — safe organization and consolidation

- [#5 — Safety-first plan/review/apply operations framework](https://github.com/fsilverio-dev/dupefind/issues/5): establish dry-run plans, physical-volume identity, stale-state revalidation, no-overwrite rules, protected paths, symlink containment, interruption safety, audit/rollback journals, hard-link awareness, and cross-volume copy verification before mutation features are allowed.
- [#3 — Rule-based filesystem reorganization planner and controlled apply workflow](https://github.com/fsilverio-dev/dupefind/issues/3): organize by configurable date/type rules using a reviewable manifest before any move is applied.
- [#6 — Safely consolidate duplicate or overlapping directory trees](https://github.com/fsilverio-dev/dupefind/issues/6): build on v0.2 directory detection to classify redundant, unique, and conflicting content before any folder merge.

A representative organization policy could group files into date buckets and categories such as documents/text, images, audio, video, archives, applications/installers, code/projects, and other. Planning remains read-only; state-changing apply modes are explicit and gated behind the v0.3 safety framework.

## Scope and non-goals

DupeFind is not intended to become an opaque automated cleanup engine. Features should preserve transparent evidence and user control.

Not part of the v0.1/v0.2 inspection line:

- automatic duplicate deletion;
- automatic folder deletion;
- silent folder merging;
- automatic file movement;
- replacing duplicates with hard links;
- background cleanup services.

## Project status

**v0.1.0 foundation — ready.**

The core workflow has been validated with synthetic tests, cross-platform CI, package builds, and a real multi-hundred-gigabyte SSD scan. Maintenance issue #4 is planned for the v0.1.x line; v0.2 and v0.3 are explicitly scoped above.

See [CHANGELOG.md](CHANGELOG.md) for release history and [CONTRIBUTING.md](CONTRIBUTING.md) for development guidance.

## AI-assisted development

DupeFind was built using an AI-assisted software-engineering workflow. Codex was used for implementation, testing, refactoring, and review; product requirements, architecture, safety constraints, validation criteria, and release decisions were directed by the project author.

DupeFind itself is a filesystem utility and does not use AI at runtime.

## License

MIT. See [LICENSE](LICENSE).
