from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest

from dupefind.cli import main, parser


class CliReportingTests(unittest.TestCase):
    def test_no_progress_option_is_available(self):
        self.assertTrue(parser().parse_args(["example", "--no-progress"]).no_progress)

    def test_directory_analysis_switches_are_available(self):
        arguments = parser().parse_args(["example", "--include-trash", "--no-empty-dirs",
                                         "--no-directory-duplicates"])
        self.assertTrue(arguments.include_trash)
        self.assertTrue(arguments.no_empty_dirs)
        self.assertTrue(arguments.no_directory_duplicates)

    def _duplicate_sources(self, root: Path, count: int = 1) -> None:
        for index in range(count):
            content = f"content-{index}".encode()
            (root / f"left-{index}").write_bytes(content)
            (root / f"right-{index}").write_bytes(content)

    def _run(self, arguments: list[str]) -> tuple[int, str, str]:
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main(arguments)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_successful_scan_creates_timestamped_report_with_complete_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._duplicate_sources(root)
            original_directory = Path.cwd()
            try:
                os.chdir(root)
                status, output, errors = self._run([str(root)])
            finally:
                os.chdir(original_directory)
            reports = list(root.glob("dupefind-report-????-??-??_??-??-??.txt"))
            self.assertEqual(status, 0, errors)
            self.assertEqual(len(reports), 1)
            contents = reports[0].read_text(encoding="utf-8")
            self.assertIn("dupefind scan report", contents)
            self.assertIn("DUPLICATE GROUP #1", contents)
            self.assertIn("DIRECTORY SUMMARY", contents)
            self.assertIn("EMPTY DIRECTORIES", contents)
            self.assertIn("DUPLICATE DIRECTORY GROUPS", contents)
            self.assertIn("Reclaimable represented:", contents)
            self.assertIn("Timing", contents)
            self.assertIn("Total elapsed:", contents)
            self.assertIn("CONCLUSION", contents)
            self.assertIn("No files were changed or deleted.", contents)
            self.assertIn("not combined above", contents)
            self.assertIn(str(reports[0].absolute()), output)

    def test_directory_analysis_can_be_disabled_without_changing_file_results(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one").mkdir()
            (root / "two").mkdir()
            (root / "one" / "item").write_bytes(b"same")
            (root / "two" / "item").write_bytes(b"same")
            status, output, errors = self._run([str(root), "--no-report", "--no-empty-dirs",
                                                "--no-directory-duplicates"])
            self.assertEqual(status, 0, errors)
            self.assertIn("DUPLICATE GROUP #1", output)
            self.assertIn("Duplicate directory groups:0", output)

    def test_custom_report_path_is_used(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._duplicate_sources(root)
            report = root / "results" / "custom.txt"
            report.parent.mkdir()
            status, _, errors = self._run([str(root), "--report", str(report)])
            self.assertEqual(status, 0, errors)
            self.assertTrue(report.exists())

    def test_existing_report_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._duplicate_sources(root)
            report = root / "existing.txt"
            report.write_text("keep this", encoding="utf-8")
            status, _, errors = self._run([str(root), "--report", str(report)])
            self.assertEqual(status, 2)
            self.assertIn("cannot create report", errors)
            self.assertEqual(report.read_text(encoding="utf-8"), "keep this")

    def test_no_report_creates_no_txt_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._duplicate_sources(root)
            status, output, errors = self._run([str(root), "--no-report"])
            self.assertEqual(status, 0, errors)
            self.assertNotIn("Complete report:", output)
            self.assertEqual(list(root.glob("*.txt")), [])

    def test_terminal_limits_groups_unless_full_output_is_requested(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._duplicate_sources(root, count=11)
            status, output, errors = self._run([str(root), "--no-report"])
            self.assertEqual(status, 0, errors)
            self.assertEqual(output.count("DUPLICATE GROUP #"), 10)
            self.assertIn("Showing the top 10", output)
            status, output, errors = self._run([str(root), "--no-report", "--full-output"])
            self.assertEqual(status, 0, errors)
            self.assertEqual(output.count("DUPLICATE GROUP #"), 11)
