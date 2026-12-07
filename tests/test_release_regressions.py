from contextlib import contextmanager
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dupefind.cli import interactive_groups
from dupefind.duplicates import find_duplicates
from dupefind.scanner import scan_files


class ReleaseRegressionTests(unittest.TestCase):
    def test_version_without_scan_directory(self):
        result = subprocess.run(
            [sys.executable, "-m", "dupefind.cli", "--version"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "dupefind 0.2.0")

    def test_invalid_navigation_preserves_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("a", "b"):
                (root / name).write_bytes(b"duplicate")
            groups = find_duplicates(scan_files(root))
            commands = iter(["G 999", "F 999", "Q"])
            warnings = io.StringIO()
            interactive_groups(groups, input_func=lambda _: next(commands),
                               stream=io.StringIO(), error_stream=warnings)
            self.assertEqual(warnings.getvalue().count("out of range"), 2)

    def test_file_navigation_with_only_empty_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "empty").mkdir()
            empties = []
            scan_files(root, empty_directories=empties)
            commands = iter(["F 1", "Q"])
            warnings = io.StringIO()
            interactive_groups([], empty_directories=empties,
                               input_func=lambda _: next(commands),
                               stream=io.StringIO(), error_stream=warnings)
            self.assertIn("out of range", warnings.getvalue())

    def test_unreadable_scan_root_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("dupefind.scanner.os.scandir", side_effect=PermissionError):
                with self.assertRaises(PermissionError):
                    scan_files(Path(directory))

    def test_windows_junction_is_skipped_without_path_is_junction(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            link = root / "linked"
            link.mkdir()
            (link / "inside").write_bytes(b"outside the traversal")
            real_scandir = os.scandir

            @contextmanager
            def scandir(path):
                with real_scandir(path) as entries:
                    results = []
                    for entry in entries:
                        if entry.name == "linked":
                            entry = Mock(wraps=entry)
                            entry.name = "linked"
                            entry.stat.return_value = SimpleNamespace(
                                st_reparse_tag=0xA0000003, st_ctime=0, st_mtime=0,
                            )
                        results.append(entry)
                    yield results

            with patch("dupefind.scanner.sys.platform", "win32"), \
                 patch.object(type(root), "is_junction", None, create=True), \
                 patch("dupefind.scanner.os.scandir", side_effect=scandir):
                self.assertEqual(scan_files(root), [])
