# Changelog

All notable changes to DupeFind are documented here. The project follows
semantic versioning for public releases.

## 0.2.0 — 2026-08-26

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

### Safety

- v0.2 remains inspection-only: find, verify, report, and reveal—never mutate.
- No empty directory, duplicate tree, scanned file, or timestamp is changed.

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
