from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dupefind.directory_analysis import analyze_directory_duplicates
from dupefind.duplicates import find_duplicates
from dupefind.hasher import full_sha256
from dupefind.scanner import scan_files


class DirectoryAnalysisTests(unittest.TestCase):
    def _inventory(self, root: Path):
        all_records, directories = [], []
        candidate_records = scan_files(root, all_records=all_records, directory_entries=directories)
        hashes = {}
        find_duplicates(candidate_records, content_hashes=hashes)
        return all_records, directories, hashes

    def _groups(self, root: Path):
        records, directories, hashes = self._inventory(root)
        return analyze_directory_duplicates(records, directories, hashes)

    def test_identical_trees_ignore_parent_names_and_suppress_nested_groups(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for parent in ("Backup A", "Archive B"):
                (root / parent / "nested").mkdir(parents=True)
                (root / parent / "nested" / "café.txt").write_text("same", encoding="utf-8")
            groups = self._groups(root)
            self.assertEqual(len(groups), 1)
            group = groups[0]
            self.assertEqual({entry.path.name for entry in group.directories}, {"Backup A", "Archive B"})
            self.assertEqual(group.file_count, 1)
            self.assertEqual(group.subdirectory_count, 1)
            self.assertEqual(group.logical_size, len("same".encode()))
            self.assertEqual(group.reclaimable, group.logical_size)

    def test_three_copies_have_expected_reclaimable_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for parent in ("one", "two", "three"):
                (root / parent).mkdir()
                (root / parent / "same.bin").write_bytes(b"abc")
            group = self._groups(root)[0]
            self.assertEqual(len(group.directories), 3)
            self.assertEqual(group.logical_size, 3)
            self.assertEqual(group.reclaimable, 6)

    def test_tree_identity_requires_internal_names_contents_and_empty_structure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, filename, content, empty_child in (
                ("same-a", "item", b"same", True),
                ("same-b", "item", b"same", True),
                ("renamed", "other", b"same", True),
                ("different-content", "item", b"diff", True),
                ("extra-file", "item", b"same", True),
                ("missing-empty", "item", b"same", False),
            ):
                path = root / name
                path.mkdir()
                (path / filename).write_bytes(content)
                if empty_child:
                    (path / "empty").mkdir()
            (root / "extra-file" / "extra").write_bytes(b"x")
            groups = self._groups(root)
            self.assertEqual(len(groups), 1)
            self.assertEqual({entry.path.name for entry in groups[0].directories}, {"same-a", "same-b"})

    def test_independent_identical_subtrees_are_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for parent, marker in (("left", b"left"), ("right", b"right")):
                (root / parent / "shared").mkdir(parents=True)
                (root / parent / "shared" / "item").write_bytes(b"same")
                (root / parent / "marker").write_bytes(marker)
            groups = self._groups(root)
            self.assertEqual(len(groups), 1)
            self.assertEqual({entry.path.name for entry in groups[0].directories}, {"shared"})

    def test_full_hashes_from_duplicate_pipeline_are_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for parent in ("one", "two"):
                (root / parent).mkdir()
                (root / parent / "item").write_bytes(b"same")
            records, directories, hashes = self._inventory(root)
            with patch("dupefind.directory_analysis.full_sha256", wraps=full_sha256) as full_hash:
                groups = analyze_directory_duplicates(records, directories, hashes)
            self.assertEqual(len(groups), 1)
            full_hash.assert_not_called()
