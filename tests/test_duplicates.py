from io import StringIO
from pathlib import Path
import tempfile
import unittest

from dupefind.duplicates import DuplicateGroup, find_duplicates, sort_groups
from dupefind.reporter import print_report, write_csv, write_json
from dupefind.scanner import FileRecord, scan_files


class DuplicateTests(unittest.TestCase):
    def _groups(self, root: Path):
        return find_duplicates(scan_files(root))

    def test_finds_groups_of_two_three_five_and_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for count, content in ((2, b"two"), (3, b"three"), (5, b"five"), (2, b"")):
                for index in range(count):
                    (root / f"{content.decode() if content else 'empty'}-{index}").write_bytes(content)
            groups = self._groups(root)
            self.assertEqual(sorted(len(group.files) for group in groups), [2, 2, 3, 5])

    def test_different_names_nested_same_content_and_same_size_difference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested").mkdir()
            (root / "one.jpg").write_bytes(b"identical")
            (root / "nested" / "renamed.bin").write_bytes(b"identical")
            (root / "different").write_bytes(b"xxxxxxxxx")
            groups = self._groups(root)
            self.assertEqual(len(groups), 1)
            self.assertEqual({item.path.name for item in groups[0].files}, {"one.jpg", "renamed.bin"})

    def test_detection_progress_reports_candidate_and_full_hash_work(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one").write_bytes(b"duplicate")
            (root / "two").write_bytes(b"duplicate")
            events = []
            groups = find_duplicates(scan_files(root), on_progress=lambda event, **details: events.append((event, details)))
            self.assertEqual(len(groups), 1)
            self.assertIn(("candidate_start", {"total": 2}), events)
            self.assertIn(("candidate", {"processed": 2, "total": 2}), events)
            self.assertIn(("verify_start", {"total_bytes": 18}), events)
            self.assertEqual(events[-1], ("verify", {
                "hashed_bytes": 18, "total_bytes": 18, "groups_confirmed": 1,
            }))

    def test_reports_and_scan_are_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = root / "a", root / "b"
            first.write_bytes(b"duplicate")
            second.write_bytes(b"duplicate")
            before = [(path.read_bytes(), path.stat().st_mtime_ns) for path in (first, second)]
            groups = sort_groups(self._groups(root))
            stream = StringIO()
            print_report(groups, 2, 18, stream)
            self.assertIn("DUPLICATE GROUP #1", stream.getvalue())
            write_csv(root / "out.csv", groups)
            write_json(root / "out.json", groups)
            after = [(path.read_bytes(), path.stat().st_mtime_ns) for path in (first, second)]
            self.assertEqual(before, after)

    def test_newest_order_uses_modified_when_creation_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old, new = root / "old", root / "new"
            old.write_bytes(b"same")
            new.write_bytes(b"same")
            group = DuplicateGroup("digest", 4, (
                FileRecord(old, 4, None, 1000),
                FileRecord(new, 4, None, 2000),
            ))
            group = sort_groups([group], newest_first=True)[0]
            self.assertEqual(group.files[0].path.name, "new")

    def test_timestamp_labels_are_accurate_for_ties_and_distinct_extremes(self):
        tied = DuplicateGroup("tied", 1, (
            FileRecord(Path("first"), 1, None, 100),
            FileRecord(Path("second"), 1, None, 100),
        ))
        stream = StringIO()
        print_report([tied], 2, 2, stream)
        output = stream.getvalue()
        self.assertEqual(output.count("SAME TIMESTAMP"), 2)
        self.assertNotIn("OLDEST", output)
        self.assertNotIn("NEWEST", output)

        distinct = DuplicateGroup("distinct", 1, (
            FileRecord(Path("first"), 1, None, 100),
            FileRecord(Path("second"), 1, None, 100),
            FileRecord(Path("third"), 1, None, 200),
        ))
        stream = StringIO()
        print_report([distinct], 3, 3, stream)
        output = stream.getvalue()
        self.assertEqual(output.count("OLDEST"), 2)
        self.assertEqual(output.count("NEWEST"), 1)

    def test_subsecond_timestamp_differences_are_tied_at_display_precision(self):
        group = DuplicateGroup("milliseconds", 1, (
            FileRecord(Path("first"), 1, None, 100.001),
            FileRecord(Path("second"), 1, None, 100.999),
            FileRecord(Path("third"), 1, None, 100.500),
        ))
        stream = StringIO()
        print_report([group], 3, 3, stream)
        output = stream.getvalue()
        self.assertEqual(output.count("SAME TIMESTAMP"), 3)
        self.assertNotIn("OLDEST", output)
        self.assertNotIn("NEWEST", output)
