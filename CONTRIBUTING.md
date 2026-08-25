# Contributing to DupeFind

DupeFind is intentionally small and safety-first. Contributions are welcome when they preserve that focus.

## Design principles

1. **Read-only first.** Scanning and inspection must never modify user files.
2. **Correctness over convenience.** False duplicate matches are worse than missed optimizations.
3. **Content defines identity.** Filenames, extensions, and timestamps are metadata, not proof of duplication.
4. **Keep the core reusable.** Filesystem scanning, detection, progress events, reporting, and UI concerns should remain separated.
5. **Prefer the standard library.** Add dependencies only when the benefit clearly justifies the maintenance cost.
6. **Cross-platform behavior must be explicit.** Do not assume Windows path semantics on POSIX hosts or vice versa.
7. **Protect user privacy.** Never commit real scan reports, exported file inventories, personal paths, or test fixtures containing private data.

## Development setup

```bash
git clone https://github.com/fsilverio-dev/dupefind.git
cd dupefind
python -m pip install .
```

For source-tree development you can invoke the CLI directly:

```bash
python -m dupefind.cli --help
```

## Tests

Run the full standard-library suite:

```bash
python -m unittest discover -s tests -v
```

Build the package as an additional packaging check:

```bash
python -m pip wheel . --no-deps --wheel-dir dist
```

GitHub Actions currently validates Ubuntu on Python 3.9–3.12 and Windows on Python 3.12.

## Pull requests

A focused pull request should:

- explain the user problem being solved;
- keep duplicate-detection behavior unchanged unless the change explicitly targets the detector;
- include tests for new behavior and regressions;
- avoid adding automatic destructive actions without an explicit safety design;
- update README/CHANGELOG documentation when public behavior changes;
- pass the full test suite and package build.

## Platform-specific code

Keep operating-system integration isolated. Tests for Windows, Linux, and macOS behavior should use deterministic path/platform doubles where practical rather than depending on the host filesystem.

## Reports and test data

Local reports can contain absolute paths and filenames. The repository ignores the default report/export names, but contributors should still review `git status` before committing.

Do not submit real personal scan output. Construct synthetic temporary files in tests instead.

## Feature scope

Good candidates for incremental releases include performance improvements, reporting improvements, additional filters, terminal UX improvements, and safer inspection workflows.

Large changes such as automatic deletion, hard-link replacement, persistent indexing, background monitoring, or a desktop GUI should begin with an issue describing safety, portability, and complexity tradeoffs before implementation.
