from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dupefind.cli import main


class Terminal(StringIO):
    def isatty(self):
        return True


class TerminalPrivacyTests(unittest.TestCase):
    def setUp(self):
        workspace = self.enterContext(tempfile.TemporaryDirectory())
        self.workspace = Path(workspace).resolve()
        self.root = self.workspace / "SECRET_ROOT"
        self.root.mkdir()
        self.report = self.workspace / "SECRET_REPORT.txt"

    def assert_private(self, stdout, stderr):
        for stream in (stdout, stderr):
            self.assertNotIn("SECRET_", stream)
            self.assertNotIn("Traceback", stream)

    def invoke(self, *options, root=None):
        result = subprocess.run(
            [sys.executable, "-m", "dupefind.cli", str(root or self.root), *options],
            capture_output=True, text=True, check=False,
        )
        self.assert_private(result.stdout, result.stderr)
        return result

    def test_redirected_summary_and_full_report_with_filters(self):
        for folder in ("SECRET_LEFT", "SECRET_RIGHT"):
            directory = self.root / folder
            directory.mkdir()
            (directory / "SECRET_MATCH.JPG").write_bytes(b"identical image")
            (directory / "SECRET_OMITTED.bin").write_bytes(b"identical non-image")
        (self.root / "SECRET_EMPTY").mkdir()

        def snapshot():
            return {
                path: (path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else None)
                for path in [self.root, *self.root.rglob("*")]
            }

        before = snapshot()
        result = self.invoke("--terminal-privacy", "--report", str(self.report),
                             "--category", "images", "--min-size", "5B")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertNotIn("Discovering files", result.stdout)
        self.assertIn("Total elapsed:", result.stdout)
        self.assertIn("Duplicate groups:          1", result.stdout)
        self.assertEqual(snapshot(), before)

        contents = self.report.read_text(encoding="utf-8")
        for detail in ("SECRET_ROOT", "SECRET_MATCH.JPG", "SECRET_LEFT", "SECRET_RIGHT",
                       "SECRET_EMPTY", "DUPLICATE DIRECTORY GROUP #1", "DUPLICATE GROUP #1"):
            self.assertIn(detail, contents)
        self.assertNotIn("SECRET_OMITTED.bin", contents)
        result = self.invoke("--terminal-privacy", "--report", str(self.report))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.report.read_text(encoding="utf-8"), contents)

    def test_terminal_progress_and_scan_warnings(self):
        blocked = self.root / "SECRET_BLOCKED"
        blocked.mkdir()
        scandir = os.scandir

        def deny_child(path):
            if path == blocked:
                raise PermissionError(13, "SECRET_DIAGNOSTIC", str(blocked))
            return scandir(path)

        stdout, stderr = Terminal(), Terminal()
        with patch("dupefind.scanner.os.scandir", side_effect=deny_child):
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = main([str(self.root), "--terminal-privacy", "--report", str(self.report)])
        self.assertEqual(status, 0)
        self.assert_private(stdout.getvalue(), stderr.getvalue())
        self.assertIn("Discovering files", stdout.getvalue())
        self.assertIn("Scan warnings:             1", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        report = self.report.read_text(encoding="utf-8")
        self.assertIn(f"Warning: cannot access {blocked}", report)
        self.assertIn("SECRET_DIAGNOSTIC", report)

    def test_reject_invalid_arguments_and_destinations(self):
        for options in (
            (),
            ("--no-report",),
            ("--report", str(self.root / "SECRET_INSIDE.txt")),
            ("--report", str(self.workspace / "SECRET_MISSING" / "SECRET_REPORT.txt")),
            ("--report", str(self.report.with_suffix(".json"))),
            ("--report", str(self.report), "--category", "SECRET_CATEGORY"),
            ("--report", str(self.report), "--min-size", "SECRET_SIZE"),
            ("--report", str(self.report), "--extension", "SECRET_DIR/SECRET_FILE"),
            ("--report", str(self.report), "--SECRET_UNKNOWN"),
            ("--report", str(self.report), "--interactive"),
            ("--report", str(self.report), "--full-output"),
            ("--report", str(self.report), "--csv", str(self.report)),
            ("--report", str(self.report), "--json", str(self.report)),
        ):
            with self.subTest(options=options):
                result = self.invoke("--terminal-privacy", *options)
                self.assertEqual(result.returncode, 2)
                self.assertTrue(result.stderr.startswith("Error:"))
        self.assertFalse(self.report.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_fatal_scan_and_malformed_privacy_flag_keep_paths_hidden(self):
        for args in (
            ("--terminal-privacy", "--report", str(self.report)),
            ("--terminal-privacy=SECRET_VALUE",),
            ("--terminal-p", "--SECRET_ARGUMENT"),
        ):
            result = self.invoke(*args, root=self.root / "SECRET_MISSING")
            self.assertEqual(result.returncode, 2)
        with patch("dupefind.cli.scan_files", side_effect=OSError("SECRET_FATAL")):
            stdout, stderr = Terminal(), Terminal()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = main([str(self.root), "--terminal-privacy", "--report", str(self.report)])
        self.assertEqual(status, 2)
        self.assert_private(stdout.getvalue(), stderr.getvalue())
        self.assertFalse(self.report.exists())

    def test_resolves_both_root_and_report_parent_aliases(self):
        alias = self.workspace / "SECRET_ALIAS"
        child = self.root / "SECRET_CHILD"
        child.mkdir()
        try:
            alias.symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"Directory symlinks unavailable: {exc}")
        for root, report in (
            (self.root, alias / self.report.name),
            (alias, child / self.report.name),
            (self.root, child / ".." / self.report.name),
        ):
            result = self.invoke("--terminal-privacy", "--report", str(report), root=root)
            self.assertEqual(result.returncode, 2)
            self.assertIn("outside the scan directory", result.stderr)
            self.assertFalse(report.exists())

    def test_exclusive_creation_preserves_dangling_destination_symlink(self):
        target = self.workspace / "SECRET_TARGET.txt"
        try:
            self.report.symlink_to(target)
        except OSError as exc:
            self.skipTest(f"File symlinks unavailable: {exc}")
        original_link = self.report.readlink()
        result = self.invoke("--terminal-privacy", "--report", str(self.report))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.report.readlink(), original_link)
        self.assertFalse(target.exists())
