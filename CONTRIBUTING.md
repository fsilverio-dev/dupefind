# Contributing to DupeFind

DupeFind is intentionally small and safety-first. Contributions are welcome
when they preserve that focus.

## Design principles

1. **Read-only first.** v0.1 and v0.2 scanning and inspection never modify
   user files or directories.
2. **Correctness over convenience.** False duplicate matches are worse than
   missed optimizations.
3. **Content defines identity.** Names and timestamps are metadata, not proof.
4. **Keep the core reusable.** Scanning, hashing, directory analysis, progress,
   reporting, and platform actions remain separated and testable.
5. **Prefer the standard library.** Add dependencies only with clear benefit.
6. **Make platform behavior explicit.** Do not depend on host path semantics in
   platform-specific tests.
7. **Protect privacy.** Never commit real reports, exports, personal paths,
   credentials, or private fixtures.

## Development and validation

```bash
git clone https://github.com/fsilverio-dev/dupefind.git
cd dupefind
python -m venv .venv
# Activate the virtual environment before installing.
python -m pip install build
python -m unittest discover -s tests -v
python -m build
```

Install the built wheel into a fresh virtual environment and run `dupefind --help` and `dupefind --version` from outside the checkout. Use synthetic temporary fixtures. Test filesystem changes must remain limited
to explicitly requested new reports or exports; new features must not delete,
move, rename, overwrite, link, or remove scanned content. Directory links and
junctions must not be followed by default.

## Pull requests and scope

A focused pull request explains its user problem, includes regression coverage,
preserves duplicate-detection behavior unless intentionally changing it, and
updates public documentation when behavior changes.

v0.2 is read-only directory intelligence. Automatic deletion, hard-link
replacement, persistent indexing, background cleanup, and operations workflows
belong to separately designed v0.3 safety work with explicit review,
revalidation, interruption handling, and recovery semantics.
