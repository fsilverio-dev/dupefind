from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dupefind.scanner import FileRecord, creation_time, scan_files


class ScannerTests(unittest.TestCase):
    def test_recurses_unicode_and_excludes_named_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested" / "深い").mkdir(parents=True)
            (root / "nested" / "深い" / "café.txt").write_text("hello", encoding="utf-8")
            (root / ".git").mkdir()
            (root / ".git" / "ignored").write_text("ignored")
            records = scan_files(root, excluded=[".git"])
            self.assertEqual([record.path.name for record in records], ["café.txt"])

    def test_minimum_size_and_timestamp_are_captured(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "small").write_bytes(b"x")
            large = root / "large"
            large.write_bytes(b"x" * 100)
            records = scan_files(root, min_size=10)
            self.assertEqual(len(records), 1)
            self.assertTrue(records[0].path.is_absolute())
            self.assertTrue(records[0].path.samefile(large))
            self.assertIsInstance(records[0].modified, float)

    def test_discovery_progress_reports_running_file_and_byte_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one").write_bytes(b"a")
            (root / "two").write_bytes(b"bc")
            events = []
            scan_files(root, on_progress=lambda event, **details: events.append((event, details)))
            self.assertEqual(events[-1], ("discover", {"files": 2, "bytes": 3}))

    def test_missing_candidate_is_reported_without_abort(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.write_bytes(b"same")
            errors = []
            records = [FileRecord(real, 4, None, 1), FileRecord(root / "gone", 4, None, 1)]
            from dupefind.duplicates import find_duplicates
            self.assertEqual(find_duplicates(records, lambda path, error: errors.append(path)), [])
            self.assertEqual(errors, [root / "gone"])

    def test_unix_ctime_is_not_reported_as_birth_time(self):
        class MetadataWithBirthTime:
            st_ctime = 10.0
            st_birthtime = 11.0
        class MetadataWithoutBirthTime:
            st_ctime = 10.0
        with patch("dupefind.scanner.sys.platform", "linux"):
            self.assertIsNone(creation_time(MetadataWithoutBirthTime()))
            self.assertEqual(creation_time(MetadataWithBirthTime()), 11.0)
        with patch("dupefind.scanner.sys.platform", "darwin"):
            self.assertEqual(creation_time(MetadataWithBirthTime()), 11.0)
        with patch("dupefind.scanner.sys.platform", "win32"):
            self.assertEqual(creation_time(MetadataWithBirthTime()), 10.0)
