# Changelog

All notable changes to DupeFind are documented here.

The project follows semantic versioning for public releases.

## 0.1.0 — 2026-08-25

Foundational release.

### Added

- Read-only recursive duplicate-file discovery.
- Content-based matching independent of filenames and extensions.
- Staged exact-size → sample SHA-256 → full SHA-256 verification pipeline.
- Duplicate groups supporting two, three, or any number of identical copies.
- Reclaimable-space calculation and largest-first default ordering.
- Creation/birth and modification timestamp reporting with platform-correct semantics.
- Human-readable terminal output with top-group limiting and `--full-output`.
- Automatic timestamped TXT reports and optional CSV/JSON exports.
- Interactive terminal navigation with file selection and group navigation.
- Explorer/Finder/Linux file-manager reveal/open helpers.
- Unique-folder opening for a duplicate group with large-group confirmation.
- Three-phase throttled terminal progress and `--no-progress`.
- Monotonic timing for discovery, candidate checking, full verification, and total scan duration.
- Minimum-size and directory-exclusion filters.
- Graceful handling of permission errors, disappearing files, Unicode paths, and broken/inaccessible paths.
- Python package metadata and `dupefind` console entry point.
- MIT license.
- Cross-platform GitHub Actions testing on Ubuntu/Python 3.9–3.12 and Windows/Python 3.12.

### Validation

- 29 automated unit tests at foundation freeze.
- Wheel build validated locally.
- Synthetic duplicate groups validated with renamed files and timestamp ties.
- Real-world SSD acceptance scan indexed 293.0 GB and fully verified 111.2 GB of candidate data, confirming 416 duplicate groups and 1,494 duplicate files with a 10 MB minimum-size filter.

### Safety

- No delete, move, rename, overwrite, hard-link, or scanned-file modification commands.
- Existing report/export destinations are never overwritten.
- Generated local reports/exports are excluded from version control because they may contain private filesystem paths.
