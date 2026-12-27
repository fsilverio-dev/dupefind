# Changelog

All notable changes to DupeFind are documented here. The project follows
semantic versioning for public releases.

## Unreleased

### Added

- Use [`--terminal-privacy`](README.md#terminal-privacy) with an explicit TXT
  report to keep sensitive paths out of terminal output ([#10](https://github.com/fsilverio-dev/dupefind/issues/10)).

## 0.2.0

### Added

- Read-only leaf-empty and recursively empty directory discovery, reported
  deepest first and available for explicit file-manager reveal.
- Exact duplicate directory-tree detection using deterministic Merkle-style
  digests over child names, sizes, verified content hashes, and child digests.
- Duplicate-tree nested-result suppression while retaining independent matches.
- Directory-analysis progress and monotonic timing.
- `--no-empty-dirs` and `--no-directory-duplicates` controls.

### Changed

- Windows `$RECYCLE.BIN` is now excluded before traversal or hashing by default;
  matching follows Windows case-insensitive semantics. `--include-trash` is the
  explicit override. Ordinary directories named `trash` or `recycle` are not
  heuristically excluded.
- TXT and terminal reports separate file-level and directory-level reclaimable
  storage to avoid misleading double counting.

### Fixed

- Report the package version consistently in release metadata and `dupefind --version`.
- Keep the current selection when an interactive group or file number is invalid.
- Fail when the scan root is inaccessible and skip Windows junctions on Python 3.11.

### Compatibility

- DupeFind supports Linux and Windows with Python 3.11 or later. The release
  test matrix covers Python 3.11–3.15.

### Safety

- v0.2 remains inspection-only: find, verify, report, and reveal—never mutate.
- Scans leave contents and modification times intact. Reads may update access
  times. Reports and exports use exclusive creation.

## 0.1.0 — 2026-08-25

Foundational release.

### Added

- Read-only recursive duplicate-file discovery and staged exact-size → sample
  SHA-256 → full SHA-256 verification.
- Human-readable reports, CSV/JSON exports, interactive file-manager reveal,
  terminal progress, monotonic timing, and cross-platform CI.

### Validation

- 29 automated unit tests at foundation freeze.
- Real-world SSD acceptance scan indexed 293.0 GB and fully verified 111.2 GB
  of candidate data, confirming 416 duplicate groups and 1,494 duplicate files.

### Safety

- No delete, move, rename, overwrite, hard-link, or scanned-file modification
  commands; existing report/export destinations are never overwritten.
